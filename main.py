"""Demo entrypoint for EasyArb MVP."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from uuid import uuid4

from src.runner import run_scripted_session


def _real_mediator_anthropic_factory():
    from anthropic import Anthropic
    import os
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit(
            "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key, "
            "or export it in your shell."
        )
    return Anthropic(api_key=key)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EasyArb MVP demo runner")
    parser.add_argument("--scenario", default="sme_payment", help="Scenario module name (under scenarios/)")
    parser.add_argument("--mode", choices=["scripted", "persona"], default="scripted")
    parser.add_argument("--session-id", default=None, help="Session ID (default: random)")
    parser.add_argument("--base-dir", type=Path, default=Path("./sessions"))
    args = parser.parse_args(argv)

    session_id = args.session_id or f"demo-{uuid4().hex[:8]}"

    if args.mode == "scripted":
        settlement_md = run_scripted_session(
            scenario_module_name=f"scenarios.{args.scenario}",
            session_id=session_id,
            base_dir=args.base_dir,
            mediator_anthropic_factory=_real_mediator_anthropic_factory,
        )
    else:
        print("Persona mode not yet exercised end-to-end in MVP.", file=sys.stderr)
        return 2

    print(settlement_md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
