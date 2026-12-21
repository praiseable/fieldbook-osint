**Historical notes.** See the [current Windows operator guide](OPERATOR.md) for access, integration coverage, backups and limitations.

See the [Phase 3 dashboard guide](PHASE3.md) for the current worker, graph and export workflows. The notes below describe the earlier desk.

# Fieldbook OSINT desk

Double-click Start-Fieldbook.cmd. Open http://127.0.0.1:8765/ if the browser does not open. Keep the terminal open and use Ctrl+C there to stop the server. Use one instance at a time.

## First investigation

1. Choose New case and give the research question a short name.
2. Choose Public search for Crossref publication metadata. Your search terms are sent to Crossref. Review a citation and check the original source before drawing conclusions. A DOI link opens an external site.
3. For general web research, save a public page as HTML in the browser and choose File. Fieldbook reads up to 1.5 MB of markup without fetching linked content. Verify any suggested canonical URL against the address you visited. Dynamic or scanned content may be absent.
4. Paste another excerpt or import a text file, photo or PDF. Add attribution, publication date and your assessment. Record collection time separately if different from the automatic UTC save time.
5. Shared URLs, DOIs and file hashes appear above the log. A shared reference can indicate two articles depend on the same source. Check independence before treating them as corroboration.
6. Export JSON or choose Print / PDF for the full case. Keep originals separately. A hash identifies matching bytes and cannot prove authenticity.

## Limits and storage

The database cases.sqlite3 is local and unencrypted. Anyone with access to the Windows files or local service can read cases. Use a private laptop, keep this on loopback and close it after use. Back up the database with the server stopped. JSON exports contain all saved findings and notes. There is no automatic cloud backup. Deleting a record removes it from the current log, not existing exports.

Files are limited to 10 MiB. Use trusted copies. Parsing runs in the app process. Text findings are limited to 50 entries per category, 3,500 excerpt characters, up to 80,000 text characters or bytes and the first eight PDF pages. Image metadata covers selected camera, date and credit fields. Phone validation uses local numbering rules. The archive remains a separate read-only catalog. No account enumeration or external target scans are included.

## Maintenance

Python 3.12 virtual environment and npm dependencies are already installed. Restore with python -m venv .venv, then .venv\Scripts\python.exe -m pip install -r requirements.txt and npm ci --ignore-scripts. Run .venv\Scripts\python.exe test_files.py for file tests. With the server stopped, node desk-test.cjs uses Edge and Playwright on NODE_PATH and submits a generic Crossref query.

---

