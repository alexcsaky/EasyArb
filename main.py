"""Demo entrypoint for EasyArb MVP."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

# Auto-load .env if present — so ANTHROPIC_API_KEY in .env works without
# exporting in the shell. Silent no-op if the file is missing.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from src.runner import run_scripted_session


def _real_mediator_anthropic_factory():
    from anthropic import Anthropic
    import os
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit(
            "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key, "
            "or export it in your shell, or pass --offline to use a canned rationale."
        )
    return Anthropic(api_key=key)


def _offline_mediator_factory():
    """Return a mock Anthropic client whose rationale reply is a pre-written template.

    Lets you see the full demo flow without an API key. The rationale is generic
    ('both parties agree…') — for richer output, use a real key.
    """
    canned = (
        '{'
        '"settlement_summary": "The parties agree on a settlement within both parties\' '
        'acceptable ranges; payment is delivered promptly with mutual release and a '
        'neutral interest treatment.",'
        '"why_this": "Selected for greatest mutual benefit over each party\'s '
        'alternatives. Both parties prefer this settlement to their respective '
        'escalation options.",'
        '"issue_rationales": ['
        '{"issue_name": "payment_amount", "rationale": "Sits within both parties\' acceptable ranges."},'
        '{"issue_name": "payment_timeline", "rationale": "Early payment was valued by one party; the agreed window balances both."},'
        '{"issue_name": "interest", "rationale": "A neutral treatment both parties accepted."},'
        '{"issue_name": "written_release", "rationale": "Included because both parties valued certainty."}'
        ']'
        '}'
    )
    m = MagicMock()
    m.messages.create.return_value = MagicMock(content=[MagicMock(text=canned)])
    return m


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EasyArb MVP demo runner")
    parser.add_argument("--scenario", default="sme_payment", help="Scenario module name (under scenarios/)")
    parser.add_argument("--mode", choices=["scripted", "persona"], default="scripted")
    parser.add_argument("--session-id", default=None, help="Session ID (default: random)")
    parser.add_argument("--base-dir", type=Path, default=Path("./sessions"))
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use a canned mediator rationale instead of calling Anthropic (no API key required).",
    )
    args = parser.parse_args(argv)

    session_id = args.session_id or f"demo-{uuid4().hex[:8]}"

    factory = _offline_mediator_factory if args.offline else _real_mediator_anthropic_factory

    if args.mode == "scripted":
        settlement_md = run_scripted_session(
            scenario_module_name=f"scenarios.{args.scenario}",
            session_id=session_id,
            base_dir=args.base_dir,
            mediator_anthropic_factory=factory,
        )
    else:
        print("Persona mode not yet exercised end-to-end in MVP.", file=sys.stderr)
        return 2

    print(settlement_md)
    print(f"\n---\nSession directory: {args.base_dir / session_id}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
