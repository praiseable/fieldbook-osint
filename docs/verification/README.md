# Verification register

Two different environments were checked. Counts describe each environment separately.

| Environment | Observation | Limits |
|---|---|---|
| Operator installation, 21 December 2026 | 102 application and 16 worker tests passed, plus HTML, PNG and PDF checks | Includes the private collection and local configuration. |
| Clean Windows development copy, 21 December 2026 | 96 application tests and 16 worker tests passed. Ten historical archive checks skipped. File smoke checks passed. | No private bundle, personal settings or real API requests. |
| Standalone Edge, 21 December 2026 | 49 rows rendered. Pairing, worker health, selected provider, monitor round trip and mobile width passed. | The test uses a disposable database. It does not measure provider availability. |
| Public sample queries, 18 December 2026 | 31 results from three queries across SerpApi, YouTube and CourtListener | One representative query per account. No claim that every mapped engine is available. |

### Source of the counts

- [Coverage](coverage.csv) and [unavailable reasons](pending.csv) summarize the operator catalog. They contain no archive markup.
- [Account map](access.csv) lists all 14 access paths and the names of settings. The reference machine's configuration is separate from yours.
- [Live query checks](live-checks.csv) records provider names, test topics, UTC timestamps and counts. Raw returns, named case records and screenshots are kept locally.
- [Example report](../examples/case.pdf) and [monitor briefing](../examples/monitor.pdf) are synthetic. Rebuild with `.\.venv\Scripts\python.exe example_reports.py`.

### Reproduction

Run `Verify-Team.ps1` and `node team-smoke.cjs` on Windows with the dependencies in the root guide. The smoke test requires a clean standalone checkout and a free port 8893. The ten archive-dependent tests require the reference installation and its original baselines. Legacy browser scripts may assume a particular number of enabled providers. Do not run bulk live tests with accounts configured.

For live testing use one authorized source, a public non-personal topic and a separate approved account. Check provider consent, the source URL, the retrieval timestamp, Review and export. Record empty, rejected and timed-out responses separately. No public results should be committed until the provider terms and privacy review permit redistribution.
