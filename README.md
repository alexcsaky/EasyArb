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

## Run the pilot demo (browser-based wizard)

The pilot demo is a local web app that walks an SME design partner through
a full commercial-payment dispute resolution in ~15-20 minutes (or ~2
minutes via autofill).

### One-time setup

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
Copy-Item .env.example .env        # then edit .env to paste your ANTHROPIC_API_KEY
```

If you don't have an API key or are demoing without reliable internet, set
`OFFLINE_MODE=1` and the system will use a canned mediator rationale instead.

### Run the server

```powershell
.venv\Scripts\python.exe -m uvicorn web.app:app --port 8000
```

Open `http://localhost:8000/` in a browser.

### Walk a pilot SME through the wizard

1. Click **Start** on the welcome screen.
2. Enter the parties' names, a one-line dispute summary, and the disputed amount.
3. Either click **Autofill as Party A** (2-minute demo) or fill in Party A's preferences and BATNA over screens 4-6.
4. Review on screen 7; click **Looks right, continue**; click **Seal and continue to Party B** on screen 8.
5. Screen 9 shows the firewall transition — a clear moment where Party A's answers are sealed and will not appear in Party B's flow.
6. Either click **Autofill as Party B** or fill in Party B's side over screens 11-12.
7. Review Party B on screen 13 and click **Run mediation**. Expect a 30-60 second wait while the mediator's rationale is generated.
8. The settlement proposal will render on screen 14 with the rationale inline. Click **Download as Markdown** to save it.
