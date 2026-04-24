import json

import pytest

from src.session import Phase, Session, SessionCorrupt


def test_session_create_writes_initial_session_json(tmp_path):
    s = Session.create(session_id="test-001", scenario_name="sme_payment", base_dir=tmp_path)
    session_file = tmp_path / "test-001" / "session.json"
    assert session_file.exists()
    data = json.loads(session_file.read_text())
    assert data["phase"] == Phase.ELICITATION.value
    assert data["session_id"] == "test-001"


def test_session_role_files_written_before_session_json(tmp_path, monkeypatch):
    """Write-order invariant: role files are written before session.json on any transition."""
    s = Session.create(session_id="wo-test", scenario_name="sme_payment", base_dir=tmp_path)
    write_order: list[str] = []
    real_write = s._atomic_write_json

    def spy_write(path, data):
        write_order.append(path.name)
        real_write(path, data)

    # Replace at the instance level. The Session's internal calls go through
    # self._atomic_write_json which resolves to the instance attribute first.
    s._atomic_write_json = spy_write  # type: ignore[assignment]

    from src.delegate import DelegateSubmission
    from src.models import Party

    s.record_submission(DelegateSubmission(
        party=Party.A,
        utility_json={"issues": []},
        batna_pence=0,
    ))
    # delegate_a.json is written first, session.json last.
    assert write_order.index("delegate_a.json") < write_order.index("session.json")


def test_session_resume_detects_role_file_ahead_of_phase(tmp_path):
    s = Session.create(session_id="resume-test", scenario_name="sme_payment", base_dir=tmp_path)
    # Simulate a crash: delegate_a.json committed but session.json still at ELICITATION start.
    (tmp_path / "resume-test" / "delegate_a.json").write_text(json.dumps({
        "submission": {"status": "submitted", "utility_json": {"issues": []}, "batna_pence": 0}
    }))
    s2 = Session.load(session_id="resume-test", base_dir=tmp_path)
    assert s2.phase == Phase.ELICITATION


def test_session_corrupt_when_session_json_ahead_of_role_files(tmp_path):
    """If session.json says PHASE_1 but role files lack submissions → CorruptSessionState."""
    session_dir = tmp_path / "corrupt"
    session_dir.mkdir()
    (session_dir / "session.json").write_text(json.dumps({
        "session_id": "corrupt",
        "scenario_name": "sme_payment",
        "phase": Phase.PHASE_1.value,
        "phase2_rounds_used": 0,
        "rejections": {"A": 0, "B": 0},
    }))
    with pytest.raises(SessionCorrupt):
        Session.load(session_id="corrupt", base_dir=tmp_path)


def test_session_writes_log_events_for_material_transitions(tmp_path):
    """Logger is wired into Session: create + record_submission + set_phase all log."""
    from src.delegate import DelegateSubmission
    from src.models import Party

    s = Session.create(session_id="log-test", scenario_name="sme_payment", base_dir=tmp_path)
    s.record_submission(DelegateSubmission(
        party=Party.A, utility_json={"issues": []}, batna_pence=0,
    ))
    s.set_phase(Phase.PHASE_1)

    log_path = tmp_path / "log-test" / "log.jsonl"
    assert log_path.exists()
    lines = [json.loads(line) for line in log_path.read_text().splitlines() if line]
    events = [line["event"] for line in lines]
    assert "session_created" in events
    assert "submission_recorded" in events
    assert "phase_transition" in events
    # Privacy tags present on each.
    for line in lines:
        assert "_privacy" in line


# ---------------------------------------------------------------------------
# Stall handling
# ---------------------------------------------------------------------------
from datetime import datetime, timedelta

from src.models import Party


def test_session_issues_reminders_then_stalls(tmp_path):
    s = Session.create(session_id="stall-test", scenario_name="sme_payment", base_dir=tmp_path)
    start = datetime(2026, 4, 23, 9, 0, 0)
    s.mark_response_received(Party.A, start)
    s.mark_response_received(Party.B, start)

    now = start + timedelta(hours=24)
    s.tick(now, engaged_parties={Party.A})
    assert s.reminders_sent[Party.B] == 1
    assert s.phase is not Phase.STALLED

    now = start + timedelta(hours=48)
    s.tick(now, engaged_parties={Party.A})
    assert s.reminders_sent[Party.B] == 2

    now = start + timedelta(hours=72)
    s.tick(now, engaged_parties={Party.A})
    assert s.reminders_sent[Party.B] == 3
    assert s.phase is Phase.STALLED


def test_session_render_stall_artefact(tmp_path):
    s = Session.create(session_id="stall-artefact", scenario_name="sme_payment", base_dir=tmp_path)
    s.reminders_sent = {Party.A: 0, Party.B: 3}
    s.phase = Phase.STALLED
    artefact = s.render_stall_artefact(silent_party=Party.B, engaged_party=Party.A)
    assert "STALLED" in artefact.upper()
    assert "reminders" in artefact.lower()
    assert "Party B" in artefact


# ---------------------------------------------------------------------------
# phase_advanced_on_resume (D5)
# ---------------------------------------------------------------------------

def test_session_advances_phase_on_resume_when_role_files_ahead(tmp_path):
    """Both role files show submissions committed; session.json still ELICITATION → advance."""
    session_dir = tmp_path / "advance-test"
    session_dir.mkdir()
    (session_dir / "delegate_a.json").write_text(json.dumps({
        "submission": {"status": "submitted", "utility_json": {"issues": []}, "batna_pence": 0}
    }))
    (session_dir / "delegate_b.json").write_text(json.dumps({
        "submission": {"status": "submitted", "utility_json": {"issues": []}, "batna_pence": 0}
    }))
    (session_dir / "session.json").write_text(json.dumps({
        "session_id": "advance-test",
        "scenario_name": "sme_payment",
        "phase": Phase.ELICITATION.value,
        "phase2_rounds_used": 0,
        "rejections": {"A": 0, "B": 0},
    }))
    s = Session.load(session_id="advance-test", base_dir=tmp_path)
    assert s.phase is Phase.PHASE_1
