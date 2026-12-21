**Historical notes.** See the [current Windows operator guide](OPERATOR.md) for access, integration coverage, backups and limitations.

# Fieldbook Phase 3 | Local dashboard

Open http://127.0.0.1:8765/ and refresh any older Fieldbook tabs. Start-Fieldbook.cmd launches the server after reboot. To stop a foreground instance use Ctrl+C. Stop-Fieldbook.cmd checks the process and project path before stopping the background instance. Finish or cancel active jobs first.

## Try a case

1. Select New case. In Entities paste the example below. Each line is a separate observation from one source.
2. Choose Analyze, inspect the preview, enter a source description and choose Save to case.
3. In Case relationships select the email. Follow the domain link or open the originating record. The drawing displays up to eight adjacent connections. The list exposes all neighbors. Use the table to navigate by keyboard.
4. Phone supports country selection and international formatting. The browser previews the E.164 value, and Python validates it independently. A carrier label may represent the original assignment. Neither number activity nor ownership can be determined.
5. Text extracts references. File accepts up to 10 MiB for metadata, SHA-256 and excerpts. Use trusted files. A partial status can indicate a parser limit or unsupported content. Check View findings for module errors.
6. Export JSON for structured data or Export PDF for a readable report. Both cover the entire selected case regardless of display filters. The report includes source notes, timestamps and relationships. Keep original files separately. PDF font coverage depends on the laptop. Use JSON for exact text.

~~~text
email editor@example.org
domain example.org
ip 192.0.2.1
phone +12025550123
~~~

## Scope and persistence

Single-user Windows installation. Keep the service on loopback. No account authentication or database encryption. All local users with access to the service or database could view saved evidence. Only Public search submits a query to Crossref. DOI links open external sites. No third-party phone lookups, account discovery or live network reconnaissance.

Saved records use the original cases.sqlite3 tables. Back up this file while stopped. Save before switching cases. Job previews live in server memory for up to 30 minutes or until eviction or restart. A maximum of 128 recent jobs is held. File contents are processed transiently. The worker interpreter is separate from the web app and file readers have a timeout. These processes have no OS sandbox.

## Local interfaces

POST requests require X-Fieldbook set to 1. Case identifiers in URL paths are numeric. For entity requests use the Phase 1 envelope with case_id set to the same number as a string. Use a fresh request_id per submission and a unique source_id for the current capture. Existing saved evidence has its own record ID. File jobs use application/octet-stream. Queue capacity is eight including two running jobs. A 429 response means retry later. Completed workers return structured module outcomes. Do not retry blocked public sources automatically.

| Method | Route | Purpose |
|---|---|---|
| GET | /api/v1/modules | Check worker imports and queue status. Probe cached for 60 seconds |
| POST | /api/v1/cases/{id}/jobs | Submit a local entity or file preview |
| GET | /api/v1/jobs/{job} | Check status |
| GET | /api/v1/jobs/{job}/result | Retrieve result |
| POST | /api/v1/jobs/{job}/cancel | Cancel pending or running work |
| GET | /api/v1/cases/{id}/graph | Read saved relationships |
| POST | /api/v1/cases/{id}/reports?format=pdf | Download PDF. Use format=json for JSON |

Run workers\.venv\Scripts\python.exe -m unittest workers.test_workers for worker tests. Run node studio-test.cjs with Playwright on NODE_PATH and Edge installed for the local integration suite on port 8877. The suite uses a disposable case database. Restore Python dependencies with the main requirements.txt and the separate workers/requirements.lock. Restore the browser dependency with npm ci --ignore-scripts.
