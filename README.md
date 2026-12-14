# StreetSense

A low-cost roadside air-quality station for one street in Hanoi. An ESP32-S3 box measures PM1.0 / PM2.5 / PM10, temperature and humidity every 30 s and sends it to a server that raises alerts and shows a web dashboard.

> Scope change (14 Dec 2026): the vehicle counter and the queue simulator from the RSD were dropped. See `ROADMAP.md`.

VinUniversity CECS, Intro to ECS, Challenge 17, Team 2.

- Requirements: [`docs/StreetSense_RSD_v4_0.pdf`](docs/StreetSense_RSD_v4_0.pdf)
- **New team member? Start with [`guides/START_HERE.md`](guides/START_HERE.md)**, then your own guide (`DOANH.md`, `TRAM.md`, `HIEN.md`)
- Build plan (one step per chat): [`ROADMAP.md`](ROADMAP.md)
- Team to-do list (who does what, status): [`StreetSense_ToDo.xlsx`](StreetSense_ToDo.xlsx)
- Mock receiver to test a unit alone: `python tools/mock_server.py`
- Data contract between all parts: [`common/records.md`](common/records.md)
- Test results for the report: [`report/TEST_LOG.md`](report/TEST_LOG.md)

## Folder layout

| Folder | What is in it |
|---|---|
| `common/` | Record definitions (JSON Schemas + examples) shared by every part |
| `server/` | Data service (FastAPI + SQLite), alert engine, dashboard (`server/static/`) |
| `analysis/` | Data analysis of the collected air data (Python, pandas) |
| `firmware/` | Environmental Sensing Unit (ESP32, PlatformIO) |
| `tools/` | Fake units, synthetic alert injector, audit scripts |
| `tests/` | Automated tests (pytest) |
| `report/` | Report draft, `TEST_LOG.md`, `evidence/` (screenshots, CSVs, logs) |

## Setup on a new Windows laptop (NFR-MNT-02: under 60 minutes)

### 1. Install the tools

| Tool | Version | Where to get it |
|---|---|---|
| Python | 3.11 (3.12 also works) | <https://www.python.org/downloads/>. Tick **"Add python.exe to PATH"** |
| Git | any recent | <https://git-scm.com/download/win> |
| VS Code | any recent | <https://code.visualstudio.com/> |
| VS Code extensions | Python, **PlatformIO IDE** | In VS Code, open Extensions (Ctrl+Shift+X) and search for each name |

Check them in PowerShell:

```powershell
py -3.11 --version
git --version
code --version
```

### 2. Get the code

```powershell
git clone <repo-url> StreetSense
cd StreetSense
```

### 3. Python environment (from Chat 2 onwards)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks the activate script, run this once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### 4. Check the record schemas

```powershell
pip install jsonschema
python tools/validate_examples.py
```

All example records should print `OK`.

### 5. Secrets

Secrets never go into the repo (NFR-SEC-07). Copy `.env.example` to `.env` and fill in your values. `.env` is ignored by git.

_Later steps add how to run the server and the firmware here. See `server/README.md` for the server._

To put the server online with a fixed https address (Render + Neon, free), follow [docs/HOSTING.md](docs/HOSTING.md).
