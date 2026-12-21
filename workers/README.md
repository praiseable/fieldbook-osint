# Fieldbook Phase 2 • Offline workers

Run these commands in PowerShell from the OSINT project folder. The isolated Python 3.12 environment is installed under workers/.venv. No administrator privileges, server, API key or browser are required.

~~~powershell
$worker = '.\workers\.venv\Scripts\python.exe'
Get-Content phase1/request.json -Raw | & $worker -m workers entities
Get-Content workers/file-example.json -Raw | & $worker -m workers file
& $worker -m unittest workers.test_workers
~~~

## Input and output

Each command consumes one UTF-8 JSON object from standard input. For international characters on older PowerShell set $OutputEncoding to [System.Text.UTF8Encoding]::new($false). Commands return JSON on standard output. Check the JSON status and runs even on exit code zero. Bad envelopes return exit code 2. Unexpected command failures return 1. Keep output private.

* **entities** follows [Phase 1](../phase1/contract.json). Each request concerns one source. Supply 1–25 seeds. Use null region except for national phone numbers, which require a supported two-letter country. Plus-prefixed numbers take precedence. National digits and extensions are never guessed. Only simple ASCII dot-atom mailbox names and qualified IDNA domains are supported.
* **file** follows [the companion file contract](file-contract.json). Supply base64 bytes of one trusted file up to 10 MiB. Do not supply a path. SHA-256 is computed before parsing. The child process receives only bytes and emits JSON. Timeout is 12 seconds. It has separate process state and restricted inherited environment variables but no OS sandbox, network firewall or memory quota. Use trusted files on this laptop. No JavaScript runs and no links are fetched.
* **combine** takes an object with case_id and results (1–200 worker results within the 14,000,000-byte JSON input cap). This is an in-memory summary. Keep original result envelopes for job statuses and timestamps. Repeated observations retain the first timestamp per source. Equal file hashes group distinct sources. Use a new source ID for each capture. Cross-case inputs are rejected. IDs are deterministic and are not anonymization.

## Local plugin registry

The explicit registry in core.py is the only way to select functions. All requested modules receive canonical valid inputs. A malformed seed envelope rejects the request. An invalid semantic value is omitted and marks the applicable run incomplete. A failed module can still have partial output for valid seeds. The Phase 1 contract has no per-seed error field, so isolate the seed in a separate request if needed.

| Module | Output |
|---|---|
| normalize | Canonical values, IP version and Python ipaddress flags. A private flag alone does not establish RFC 1918 membership. |
| phone_metadata | Calling code, numbering region if available, line type, metadata library version and optional original carrier label. No ownership, live location or current operator claim. |
| email_domain | One local domain derivation and evidence edge. |
| evidence_match | Co-mentions among distinct submitted values in this source, capped at 200 edges. This indicates shared context only. |

Files support PDF metadata and text from up to eight pages, selected JPEG, PNG, GIF and WebP metadata, UTF-8 text, and saved HTML through the existing SavedPage parser. Text scanning is limited to 1.5 MB of input, 80,000 characters for links, 50 references and a 3,500-character excerpt. No OCR. Some binary formats yield only a digest. Files are never saved by these commands.

## Reproducibility

Restore with Python 3.12 using python -m venv workers/.venv and workers\.venv\Scripts\python.exe -m pip install -r workers/requirements.lock. Retain the parent saved_page.py and phase1/contract.json files. This release uses one worker environment separate from the existing desk. No provider integrations, database writes, live app changes or Phase 3 endpoints are included.
