# Fieldbook

Fieldbook is a single-user Windows research desk for collecting public sources, reviewing evidence, finding shared identifiers within a case and monitoring public topics. It runs on the local machine. A repository checkout contains no account credentials or case history.

[Project report (PDF)](output/pdf/Fieldbook-Team-Report.pdf) · [Editable report](output/Fieldbook-Team-Report.md) · [Verification register](docs/verification/README.md) · [Team backlog](docs/ROADMAP.md)

## Run on Windows

Use 64-bit Python 3.12 with tkinter, Node.js with npm, and a current browser. Edge is needed for the optional browser smoke test. From the repository root in PowerShell, run the following.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
py -3.12 -m venv workers\.venv
.\workers\.venv\Scripts\python.exe -m pip install -r workers\requirements.lock
npm.cmd ci --ignore-scripts
.\Start-Fieldbook.cmd
~~~

Use [Start-Research-Library.cmd](Start-Research-Library.cmd) for the library or [Start-Monitor.cmd](Start-Monitor.cmd) for the monitor. Both use the same local case database. The server listens at http://127.0.0.1:8765. Use the launchers to pair the browser. Do not share one-time codes or pairing URLs. To stop the service use Stop-Fieldbook.cmd from this checkout.

If another Fieldbook installation is running, stop it before launching this copy on the same port. A launcher can otherwise pair to the existing installation. To test on a different port without touching the operator service, use the smoke test below.

## What ships

The standalone library builds **49 rows** from independently implemented provider adapters. Configured accounts can add up to **64 more rows**. Provider availability and results depend on service access. No raw third-party archive HTML, media directories, operator credentials or case exports ship with this repository. The 746-form audit in the report describes the separate licensed installation.

For an offline walkthrough, create a training case, review the synthetic examples in [docs/examples](docs/examples), and try local entity normalization with [phase1/request.json](phase1/request.json). Read [the worker guide](workers/README.md) to run it at the command line. Use only trusted files and data you have permission to process.

## Test before making changes

~~~powershell
.\Verify-Team.ps1
node team-smoke.cjs
~~~

The first command uses a temporary database. The second uses Edge, an isolated profile and port 8893. It exercises the Research Library, the worker health probe and the monitor without submitting a search. The reference archive suites, historical screenshots and live provider checks have separate prerequisites. See [verification notes](docs/verification/README.md).

## Code map

~~~mermaid
flowchart LR
  A[Research desk and library] --> C[FastAPI on loopback]
  B[Case monitor] --> C
  C --> D[SQLite cases and evidence]
  C --> E[Python worker processes]
  C --> F[Provider adapters]
  F --> G[Approved public sources]
  C --> H[JSON and PDF exports]
  I[Windows account protection] --> J[Local credentials and snapshots]
~~~

- `web/` contains the current layout and interactions. Keep the two existing views and case handoff stable. Older root HTML prototypes are historical.
- `server.py`, `access.py` and `pipeline.py` serve the desk, session and bounded jobs.
- `collection.py`, `portable_catalog.py`, `zip_access.py` and `sources.py` route provider requests.
- `monitor.py`, `social.py`, `pulse.py` and `briefing.py` implement monitoring, source distinctions and reporting.
- [Operator guide](OPERATOR.md) and [API setup](API-SETUP.md) describe the reference installation. Use a separate approved account per developer. Never paste account secrets into a case, issue or pull request.

## Additional reference material

[Historical social API guide](output/Fieldbook-API-guide.html) includes an interactive cost estimate. Verify current provider terms and prices before budgeting. Read the [source review](phase1/Sources.md), [schema](phase1/contract.json) and [original design](phase1/Blueprint.md) as development context.

## Release scope

Private collaboration only. See [security and data handling](SECURITY.md), [rights and exclusions](NOTICE.md) and [contribution workflow](CONTRIBUTING.md). Public release requires a licensing decision. Historical design proposals and integration reviews describe options and former counts. The current tests and this guide define the standalone release.
