# EasyArb

AI-mediated dispute resolution MVP. See `SPEC.md` and `docs/superpowers/specs/2026-04-23-easyarb-design.md` for architecture.

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate     # Git Bash / MINGW
# or: .venv\Scripts\activate      # Windows cmd / PowerShell
pip install -e ".[dev]"
cp .env.example .env               # then edit .env to add your key
```

## Run tests

```bash
pytest
```

## Run demo

```bash
python main.py --scenario sme_payment --mode scripted
```

`--mode persona` runs the full LLM persona elicitation (costs tokens, variable output).
