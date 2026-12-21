# Phase 1 | Fieldbook integration blueprint

**Decision pending.** Keep the existing local application intact. Build a versioned analysis API alongside it only after approval. Scope is local analysis of submitted data and evidence. No live provider calls in this design.

## 1. Evidence and coverage

Full inventory and script index (private reference only) · [Upstream files, Git blob IDs and manifests](Sources.md)

The private extraction has 119 entries including three folders, 28 main HTML pages, 79 media pages, five JavaScript helpers, one PNG, one text license and two Finder metadata files. No package manifest or dependency lock exists in the ZIP. The 79 media wrappers comprise 69 Video.js players, nine iframe pages and one JW Player page. Dependencies include remote Video.js 8.16.1, JW Player, embedded media, Google custom search, browser DOM and FileReader. Availability was not tested.

There are 818 literal script starts. Two commented blocks in Address.html and one in API.html reduce this to 815 parsed tags, including 76 src imports and 739 inline blocks. The 746 parsed forms and 808 literal window.open calls are different metrics. Some handlers open multiple destinations. These counts do not measure distinct working integrations.

The archive license text allows private modifications and says no commercial use or redistribution. Keep phase1/private out of version control, web roots, images and release bundles. Treat imported markup as data. Do not mount HTML or evaluate handlers. The inventory is the link to the legacy collection. Reimplement local functions separately. The prior Fieldbook desk, case database and archive view already exist and have not been migrated.

| Input area | Replacement or disposition |
|---|---|
| Telephone, API, APILinks | Replace doPopAll and fixed 3-3-4 splitting with one international control. Phunter and SearchPhone repeat parsing. Produce a single plan-level result. |
| Email, IP, Domain, Vehicle, Location | X-osint covers related subjects. Parse supplied strings locally. Consider VIN syntax and coordinate conversion as future independent contracts. |
| Breaches and Files | Retain SHA-256 for evidence. calc.js controls text and file reading, crypto.js converts formats and three pajhome files implement digests and HMACs. Avoid shared helper globals. External breach queries excluded. |
| Documents, Images, Videos, media | Existing desk can inspect supplied PDFs, images and saved HTML. Archive pages mostly launch external services. Keep media embeds inactive. |
| Search and community pages | Preserve supplied citations and co-mentions. Do not infer ownership from a matching string. |

## 2. Dependency decisions

Manifest comparison found no mutually exclusive explicit version bounds. Runtime compatibility remains untested. Neither upstream installations nor a combined lock were attempted.

| Source | Observed constraints | Isolation |
|---|---|---|
| Phunter | Python 3.10+ advertised. phunter.py invokes asyncio.run. CLI imports directory code eagerly. lib/annuaire.py asks for a browser and uses Selenium with Chrome driver management or Firefox. asyncio and argparse are standard library on Python 3.12. bs4 is a shim. | Keep entry point and browser dependencies out of the API. No Selenium or browser container required for local metadata. Replace interactive inputs with validated fields. |
| SearchPhone | search_phone.py uses blocking requests, a thread pool, dotenv, terminal colors and FPDF imports. requirements sets minimum versions only. Default national region pe differs from the current PK picker. | Reuse the normalization contract. Keep report rendering independent. If later packaging PDF output, isolate fpdf2 from legacy fpdf since both expose the fpdf namespace. |
| X-osint | xosint imports readline, tkinter, ImageTk, Flask, subprocess and platform-specific packages. spaCy loads en_core_web_sm separately. Its manifest also includes unrelated dependencies such as Stripe. | Do not import xosint in FastAPI. Separate local parsers and metadata readers from GUI, shell and networking. No Termux, Tk, raw sockets, Flask server or NLP model needed. |
| ZIP and browser | Repeated doSearch and doPopAll globals, third-party embeds, inline handlers | Static inventory only. Use installed intl-tel-input 25.15.1 with local assets. Keep Swift, Objective-C and PHP outside Python. |

**Laptop layout.** Retain Python 3.12, existing FastAPI and SQLite. Start with an asyncio dispatcher and separate locked virtual environments for parsing and document processing. Use a subprocess per bounded file task with a JSON-only interface. Virtual environments separate packages only. For untrusted files use a non-root Linux container with no network, read-only filesystem, ephemeral scratch, memory and CPU limits, no host secrets and no database mount. API alone owns SQLite. Keep browser assets local. Pin each worker lock independently and test on the actual deployment OS. No Redis or Celery until jobs need multiple hosts. Persist job state first and mark unfinished work interrupted after restart.

## 3. Proposed architecture

~~~mermaid
flowchart TD
 UI[Web UI and intl-tel-input] --> API[FastAPI on loopback]
 Catalog[Private inventory] --> UI
 API --> DB[(Cases and job ledger)]
 API --> Q[Bounded asyncio dispatcher]
 Q --> A[Local phone and entity parser]
 Q --> B[Isolated evidence reader]
 A --> V[Validate observations and references]
 B --> V
 V --> DB
 DB --> Read[Case views and reports]
 Read --> UI
 V -->|Allowed local derivation only| Q
~~~

~~~text
fieldbook/
  api/             routes, case permissions, jobs, reports
  contracts/v1/    contract.json, fixtures, plugin manifest
  core/            normalization, registry, limits, evidence matching
  workers/
    entities/      Python 3.12 lock, phonenumbers and standard library
    documents/     separate lock, Pillow and pypdf
  web/             local phone picker, evidence table, graph
  reports/         templates and versioned JSON export
  storage/         SQLite migrations and single writer
  tests/           contract, isolation, failure and UI fixtures
  deploy/          optional container definitions and secret names
~~~

## 4. Contract and local derivations

[JSON Schema 2020-12](contract.json) · [Request](request.json) · [Result](result.json)

A request binds 1–25 seeds to one existing case source. The server verifies source membership and permissions. The schema describes structure. Semantic checks below are additional requirements. Reject unexpected properties. Verify references, unique entity IDs and module names. Use UTC, immutable observations and opaque case-scoped IDs. Keep raw values in protected evidence, never in application logs or URLs.

| Kind | Canonicalization | Permitted automatic output |
|---|---|---|
| phone | An international + prefix wins. Require explicit ISO region for national input. Validate via Python phonenumbers, reject extensions in v1, store E.164 as a string. | Numbering region, line type and original carrier label if available. Record metadata version. Never imply current operator, live location or subscriber. |
| email | Validate one mailbox. Preserve local-part case, normalize domain with IDNA and lowercase. Reject unsupported syntax explicitly. | Derive domain node locally and add email_domain edge. |
| ip | Parse strict IPv4 or IPv6 with ipaddress. Reject zones and ambiguous forms. | Compressed address, family and local classification. No probes. |
| domain | Validate IDNA labels and length. Remove one final dot, lowercase and reject URL paths, ports and IP literals. | Match existing case evidence only. No DNS or subdomain enumeration. |

A new domain derived from an email may automatically match a submitted domain in the same case. Merge by case, kind and canonical value while preserving each source. Co-mention requires a common evidence reference and does not assert identity. Run only selected local modules. Deduplicate by job, module version, entity and source. Stop at one derived hop or 200 outputs per collection and report limit. Never follow external links automatically.

## 5. Proposed API and UI

| Route | Behavior |
|---|---|
| POST /api/v1/cases/{case_id}/jobs | Validate body and path match. Return 202 with job ID. Same request ID and body returns existing job. Changed body with same ID returns 409. |
| GET /api/v1/jobs/{id} | Return queued, running or terminal state with per-module progress. |
| GET /api/v1/jobs/{id}/result | Return terminal result contract. Before completion return 409. |
| POST /api/v1/jobs/{id}/cancel | Stop scheduling, terminate bounded workers and preserve completed evidence. |
| GET /api/v1/cases/{id}/graph | Return case-scoped nodes and edges derived from observations. |
| GET /api/v1/modules | List approved modules, versions, supported types and availability only. |
| POST /api/v1/cases/{id}/reports | Export selected findings with source IDs, warnings, generation time and module versions as JSON or PDF. |

The UI previews E.164 locally and reports any server disagreement. Show a sortable evidence table by default, with graph toggle, keyboard-accessible selection and a provenance panel. Display uncertain metadata separately from submitted facts. Filter graph and table together. Export the same selected scope. Restrict responses to the active case. Require authentication and case authorization before any shared deployment.

**Plugin policy.** Each reviewed manifest declares ID, version, contract version, accepted kinds, produced attributes, allowed local derivations, timeout, maximum results, network policy and required secret names. Resolve IDs using an explicit registry. Never import arbitrary uploaded code. Default deny network. Log only job ID, module, duration and reason. Use independent failure boundaries, two concurrent workers initially and per-job cancellation. Missing keys skip only the affected component. A future approved provider returning a challenge or 429 stops that operation with a warning. No bypass. Mark mixed outcomes partial and retain successful observations. Distinguish unavailable results from zero matches.

[Blank environment template](.env.example) documents seven requested names. SearchPhone reads NUMVERIFY_KEY, SERPAPI_KEY and GITHUB_TOKEN. The other four are reserved configuration names, not verified credential contracts. No keys are required by the proposed local modules. Never inject the entire file into a worker or serve it to the UI.

**Excluded from implementation scope** are automated account linkage, infostealer or breach checks, reverse-person scraping, target discovery across platforms, offensive reconnaissance and CAPTCHA evasion. No external enrichment plugins are enabled. Future integrations require separate review.

## 6. Approval gate

Phase 1 includes audit artifacts and proposed interfaces only. The two valid fixtures passed schema validation. A national number without a region and malformed canonical phone output were rejected. Runtime interoperability, actual worker isolation, report rendering and graph interaction remain future tests. Phase 2 would cover only approved local wrappers and fixture tests. Phase 3 needs separate approval for orchestration, UI and reporting.
