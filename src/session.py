"""Session orchestration (addendum D5, D7).

Per-role file layout under `{base_dir}/{session_id}/`:
    session.json         # shared metadata + phase (source of truth)
    delegate_a.json      # party A private state
    delegate_b.json      # party B private state
    mediator.json        # mediator-only decision records
    log.jsonl            # live privacy-tagged events (redacted at session-end)

Write-order invariant: role files written first (via temp + rename), then
session.json LAST. Resume-on-interrupt tolerates role files being ahead of
session.json (normal crash recovery) but raises SessionCorrupt if session.json
is ahead of role files.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any

from src.delegate import DelegateSubmission
from src.logger import PrivacyTag, append_event_to_file, make_event
from src.models import Party


class Phase(str, Enum):
    ELICITATION = "elicitation"
    PHASE_1 = "phase_1"
    PHASE_2 = "phase_2"
    PHASE_3 = "phase_3"
    COMPLETE = "complete"
    IMPASSE = "impasse"
    STALLED = "stalled"


class SessionCorrupt(Exception):
    """Session state on disk violates invariants."""


REMINDER_INTERVAL_HOURS = 24
STALL_THRESHOLD_REMINDERS = 3


class Session:
    def __init__(self, session_id: str, scenario_name: str, base_dir: Path, phase: Phase):
        self.session_id = session_id
        self.scenario_name = scenario_name
        self.base_dir = Path(base_dir)
        self.phase = phase
        self.phase2_rounds_used = 0
        self.rejections = {"A": 0, "B": 0}
        self.last_response_at: dict[Party, datetime] = {}
        self.reminders_sent: dict[Party, int] = {Party.A: 0, Party.B: 0}

    @property
    def dir(self) -> Path:
        return self.base_dir / self.session_id

    @property
    def log_path(self) -> Path:
        return self.dir / "log.jsonl"

    def log_event(
        self,
        event_type: str,
        payload: dict[str, Any],
        privacy_map: dict[str, PrivacyTag],
    ) -> None:
        """Append a privacy-tagged structured event to the session log."""
        entry = make_event(event_type, payload, privacy_map)
        append_event_to_file(self.log_path, entry)

    @classmethod
    def create(cls, session_id: str, scenario_name: str, base_dir: Path) -> "Session":
        base_dir = Path(base_dir)
        (base_dir / session_id).mkdir(parents=True, exist_ok=True)
        s = cls(session_id, scenario_name, base_dir, Phase.ELICITATION)
        s._persist_session_json()
        s.log_event(
            "session_created",
            {"session_id": session_id, "scenario_name": scenario_name},
            {"session_id": PrivacyTag.PUBLIC, "scenario_name": PrivacyTag.PUBLIC},
        )
        return s

    @classmethod
    def load(cls, session_id: str, base_dir: Path) -> "Session":
        base_dir = Path(base_dir)
        session_file = base_dir / session_id / "session.json"
        if not session_file.exists():
            raise SessionCorrupt(f"session.json missing for {session_id}")
        data = json.loads(session_file.read_text(encoding="utf-8"))
        s = cls(
            session_id=data["session_id"],
            scenario_name=data["scenario_name"],
            base_dir=base_dir,
            phase=Phase(data["phase"]),
        )
        s.phase2_rounds_used = data.get("phase2_rounds_used", 0)
        s.rejections = data.get("rejections", {"A": 0, "B": 0})
        s.reminders_sent = {
            Party(k): v for k, v in data.get("reminders_sent", {}).items()
        }
        for p in Party:
            s.reminders_sent.setdefault(p, 0)
        s.last_response_at = {
            Party(k): datetime.fromisoformat(v)
            for k, v in data.get("last_response_at", {}).items()
        }

        # D5 auto-advance: if both role files show submitted but session.json is still
        # ELICITATION, advance forward. This is the normal crash-recovery case.
        def _submitted(role_file: str) -> bool:
            p = s.dir / role_file
            if not p.exists():
                return False
            try:
                fdata = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return False
            return fdata.get("submission", {}).get("status") == "submitted"

        if s.phase is Phase.ELICITATION and _submitted("delegate_a.json") and _submitted("delegate_b.json"):
            s.phase = Phase.PHASE_1
            s._persist_session_json()

        # Verify role files are consistent with claimed phase.
        if s.phase in (Phase.PHASE_1, Phase.PHASE_2, Phase.PHASE_3):
            for role_file in ("delegate_a.json", "delegate_b.json"):
                path = s.dir / role_file
                if not path.exists():
                    raise SessionCorrupt(
                        f"phase={s.phase.value} requires {role_file} but it is missing"
                    )
        return s

    def record_submission(self, submission: DelegateSubmission) -> None:
        role_file = "delegate_a.json" if submission.party is Party.A else "delegate_b.json"
        payload = {"submission": {
            "status": "submitted",
            "utility_json": submission.utility_json,
            "batna_pence": submission.batna_pence,
        }}
        # Role file first, then session.json.
        self._atomic_write_json(self.dir / role_file, payload)
        self._persist_session_json()
        # Log the submission: party is public, utility + batna are party-private.
        priv_tag = PrivacyTag.PRIVATE_A if submission.party is Party.A else PrivacyTag.PRIVATE_B
        self.log_event(
            "submission_recorded",
            {
                "party": submission.party.value,
                "utility_json": submission.utility_json,
                "batna_pence": submission.batna_pence,
            },
            {
                "party": PrivacyTag.PUBLIC,
                "utility_json": priv_tag,
                "batna_pence": priv_tag,
            },
        )

    def _atomic_write_json(self, path: Path, data: dict) -> None:
        """Write then rename — avoids partial writes on interrupt."""
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)

    def _persist_session_json(self) -> None:
        payload = {
            "session_id": self.session_id,
            "scenario_name": self.scenario_name,
            "phase": self.phase.value,
            "phase2_rounds_used": self.phase2_rounds_used,
            "rejections": self.rejections,
            "reminders_sent": {p.value: v for p, v in self.reminders_sent.items()},
            "last_response_at": {
                p.value: when.isoformat() for p, when in self.last_response_at.items()
            },
        }
        self._atomic_write_json(self.dir / "session.json", payload)

    def set_phase(self, phase: Phase) -> None:
        prior = self.phase
        self.phase = phase
        self._persist_session_json()
        self.log_event(
            "phase_transition",
            {"from": prior.value, "to": phase.value},
            {"from": PrivacyTag.PUBLIC, "to": PrivacyTag.PUBLIC},
        )

    # -----------------------------------------------------------------------
    # Stall handling (SPEC §11.3)
    # -----------------------------------------------------------------------

    def mark_response_received(self, party: Party, when: datetime) -> None:
        self.last_response_at[party] = when
        self.reminders_sent[party] = 0

    def tick(self, now: datetime, engaged_parties: set[Party]) -> None:
        """Advance the stall clock. Parties in `engaged_parties` are considered live."""
        for party in (Party.A, Party.B):
            if party in engaged_parties:
                continue
            last = self.last_response_at.get(party)
            if last is None:
                continue
            elapsed = now - last
            expected_reminders = int(elapsed / timedelta(hours=REMINDER_INTERVAL_HOURS))
            if expected_reminders > self.reminders_sent[party]:
                self.reminders_sent[party] = expected_reminders
                if self.reminders_sent[party] >= STALL_THRESHOLD_REMINDERS:
                    self.phase = Phase.STALLED
        self._persist_session_json()

    def render_stall_artefact(self, silent_party: Party, engaged_party: Party) -> str:
        return f"""# SESSION STALLED

Party {silent_party.value} has not responded within the session's time bounds.
Reminders sent: {self.reminders_sent[silent_party]} (threshold: {STALL_THRESHOLD_REMINDERS}).

## What was completed
- Elicitation status: see `delegate_{engaged_party.value.lower()}.json`
- Current phase when stalled: {self.phase.value}

## Suggestions for Party {engaged_party.value}
- Wait: the other party may still respond.
- Nudge through your own channels: reach out directly.
- Treat as walk-away: proceed with your BATNA.

No pressure to retry — this is a state summary, not a recommendation.
"""
