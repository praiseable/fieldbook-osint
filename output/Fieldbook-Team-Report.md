# Fieldbook | Project status and development plan

21 December 2026  |  Developer handoff

## 1. Fieldbook is ready for team development

A single analyst can collect public references, connect evidence inside a case and export a briefing. The next release should make that workflow reproducible on a second Windows machine.

- 746 forms audited
- 311 in-app routes
- 28 / 64 forms configured
- 118 tests passed

### What works today

The Research desk, Research Library and Case monitor share one local case database. The application supports manual source review, public searches, file analysis, relationship graphs, exports and scheduled feed checks. The existing desk and monitor layouts remain intact.

Three provider accounts were tested with public queries on 18 December. The saved evidence contains six SerpApi results, ten YouTube videos and fifteen CourtListener dockets. These checks cover one search path per provider.

### What still stands between the team and a release

| Area | Current constraint | Decision for the team |
|---|---|---|
| Portability | The original collection requires private files and historical inventories. | Use independent sample data for shared development. Keep the supplied archive local. |
| Coverage | 266 forms are unavailable. An additional 135 entries open websites. | Keep exclusions explicit. Prioritize useful requests with supported APIs. |
| Operations | Windows account protection, local SQLite and in-memory jobs. | Keep the service on loopback. Plan a separate security review before shared hosting. |
| Analysis | Matches and sentiment rules require human review. | Measure accuracy with labeled examples before using scores to inform decisions. |

**Recommended first milestone**  
Prove an offline installation from a clean checkout, then validate read-only MuckRock access if a suitable account is available. Preserve analyst review and source citations throughout.

This report covers the working installation and saved evidence. A developer checkout has no personal API keys or licensed collection. Counts from this laptop will differ from a new installation.

## 2. How Fieldbook processes evidence

A user selects a case, chooses a source and reviews the result. Saving a record is an explicit action. The monitor inbox and saved evidence have separate retention rules.

### Runtime architecture

- **Browser**  Research desk, Research Library and Case monitor. JavaScript, intl-tel-input and HLS playback.
- **Local service**  FastAPI and Uvicorn on 127.0.0.1:8765. Windows pairing, session controls, case APIs and job management.
- **Processing**  Two async worker slots launch isolated Python processes. Provider requests use separate adapters and a thread pool.
- **Local storage**  SQLite holds cases, evidence and monitor records. Windows DPAPI protects supported saved credentials and backup snapshots.
- **Review and export**  Inspect citations and relationships before saving. Export case JSON, PDF briefs or coverage CSV for the intended audience.

### Where data crosses a boundary

| Input | Operation | Distribution |
|---|---|---|
| Phone and entities | Normalize phone, email, IP and domain data. Match values already in the case. | Offline by default. Optional external requests require an appropriate account. |
| Public topic | The selected source receives the query. Results carry a source link and retrieval time. | External providers have independent permissions, quotas and retention terms. |
| Documents | Parse supported text, HTML, PDF, images and office files with input and processing limits. | Local parsing. Only trusted files should be opened. No OCR or OS-level isolation. |
| Feeds | Scheduled checks add deduplicated items to the case inbox. | Schedules require the laptop and local service to be running. |

**Boundary for deployment**  
This is a Windows workstation application. Repository access for developers does not grant access to the operator database, backed-up evidence or provider subscriptions.

## 3. What the 746 forms actually do

The labels below come from the current catalog after applying this laptop’s saved provider settings. Each form appears once in the table.

| Catalog label | Total | In app | Meaning |
|---|---|---|---|
| Provider | 107 | 107 | 79 pre-existing routes plus 28 enabled by saved settings. Individual availability varies. |
| Offline alternative | 154 | 154 | A local operation covers part of the use case. |
| Public alternative | 37 | 35 | A different public source or action. Two lead outside the workspace. |
| Requires credentials | 8 | 8 | An internal route is present. Access can still be blocked. |
| Local | 7 | 7 | Local processing with no external provider. |
| External | 135 | 0 | 99 browser-only links plus 36 pending account forms. |
| Shared input | 18 | 0 | Form controls that populate other inputs. |
| Directory | 14 | 0 | Navigation or source directories. |
| Unavailable | 266 | 0 | No active route. See the breakdown below. |
| Total | 746 | 311 | 480 have an action, including 169 outside the in-app count. |

### Why the backlog is still large

The audit classifies 255 unavailable forms as excluded. Examples include reverse identity searches, credential or breach retrieval, account tracing and infrastructure probing. Keep this group separate from engineering defects.

The other 11 are five provider-access restrictions, two connection failures, two missing keys, one receiver-access limitation and one unsupported service. Recheck with a dated evidence record before changing their status.

**How to read the numbers**  
The 64-form credential project is a subset of the catalog. Its 36 remaining rows already appear under External. Keep them separate from the 266 unavailable rows.

An earlier audit examined 465 controls and recorded 26 live results and 10 live maps. These historical checks overlap the current catalog. They do not add 36 more forms.

## 4. Fourteen access paths cover 64 forms

Access is attached to each operator’s provider account. This status snapshot records whether the installed application can read the required settings. A new developer starts with no credentials.

| Provider | Forms | State | Evidence or next action |
|---|---|---|---|
| SerpApi | 25 | Configured | Google search returned 6 results. Validate other engines individually. |
| YouTube Data v3 | 1 | Configured | 10 video IDs confirmed public and processed. |
| CourtListener | 2 | Configured | RECAP returned 15 dockets. Both controls use one adapter. |
| MuckRock | 2 | Next | Check v2 read access and bearer token expiry. Do not submit records requests. |
| CORE | 1 | Pending | Confirm research eligibility and retry the earlier timeout. |
| OpenCorporates | 1 | Conditional | Check data licensing separately from the software license. |
| Reddit | 7 | Approval | Request access for the actual research purpose. |
| TikTok Research | 4 | Approval | Confirm institutional and geographic eligibility. Document index delays. |
| Instagram tags | 1 | Approval | Confirm professional account and permitted Meta scopes. |
| eBay Browse | 1 | Approval | Check production access and token renewal. |
| Google Custom Search | 10 | Legacy | Closed to new customers. Existing access ends 1 January 2027. Retire or explicitly re-scope these forms. |
| Brave Search | 1 | Deferred | Billing setup is outside the free-first path. |
| Blockchair | 6 | Deferred | An earlier anonymous request returned HTTP 430. Confirm an appropriate allocation. |
| X | 2 | Deferred | Budget and usage authorization are pending. |

**28 configured, 36 still pending**  
The remaining 36 comprise 17 account or approval cases, 10 legacy Google controls and 9 deferred controls. No assumption of free access is built into the roadmap.

See the Google Custom Search JSON API, service notice. Recheck all third-party permissions and quotas before use.

https://developers.google.com/custom-search/v1/overview
## 5. What the product can support

The original phone and multi-source concept has become a case-based research workspace. Developers should preserve the difference between a fact from a source, a local transformation and an analyst inference.

| Area | Working implementation | Limit to communicate |
|---|---|---|
| Phone | Country picker and client formatting with intl-tel-input. Python phonenumbers supplies validation, plan metadata and E.164 formatting. | Carrier metadata can be historical. A valid format does not prove identity, ownership or physical presence. |
| Correlation | Four worker modules normalize inputs, derive email domains, enrich phone metadata and match saved evidence. Graph edges retain the supporting records. | Review ambiguous matches manually. Shared identifiers alone cannot resolve an identity. |
| Evidence | Cited web entries, text and file analysis, notes, history, recovery, local graph and exports. | Source reliability and authority require review. Parsing limits apply. No general OCR pipeline. |
| Monitoring | 12 feed options, case filters, schedules, comparison views, import, review and reports. | Bounded recent samples. A running local process is required. There is no guarantee of complete historical coverage. |
| Sentiment | English title keywords assign themes, emotions and polarity. Map labels use country mentions. | No measured accuracy or multilingual support. Negation, irony, context and ambiguous names can change results. |

### Direct social data remains unverified

None of the seven direct social configurations was present in this audit. The five platforms are X, Facebook, Instagram, Reddit and TikTok. Two additional paths cover Instagram hashtags and TikTok Research.

The monitor can display indexed coverage and Hacker News links to Reddit. These do not verify a direct feed, platform-wide search, authorship or engagement. Facebook Page access and general account access are separate from the 64-form list.

**Upstream integration record**  
Phunter, SearchPhone and X-osint informed the design. Fieldbook uses its own bounded modules. It does not bundle their complete CLIs. The iOS, Swift and PHP libraries were references. GitHub topics informed discovery only.

## 6. What the team can reproduce

The December 21 review reran local tests. Live examples were collected on December 18. Provider content and permissions can change between runs.

### Evidence register

| Check | Observed outcome | Scope |
|---|---|---|
| Application | 102 automated tests passed. | Local installation with the licensed collection. The missing-key test was isolated from the saved YouTube credential. |
| Worker processes | 16 automated tests passed. | Schemas, normalization, file handling and matching in the separate worker environment. |
| File smoke check | HTML, PNG and PDF passed. | Basic parser behavior. This does not certify hostile input handling. |
| Browser audit | 746 forms rendered in the recorded browser pass. | Navigation, filters, mobile width and case handoff were checked. Rendering does not mean a working provider. |
| SerpApi | 6 results for NASA climate change. | A query through the paired local service. Other engines and site filters remain to be checked. |
| YouTube | 10 public, processed video IDs returned for NASA Artemis II. | The browser displayed the returned titles and links. The first item opened in Review. |
| CourtListener | 15 distinct docket URLs for Environmental Protection Agency. | The browser displayed the results and opened Review. The second form shares the same adapter. |

### Acceptance rule for new integrations

Start with a documented, permitted public topic. Check missing, invalid and expired credentials, cancellation, empty responses, timeouts and rate limits. Require an original source URL and retrieval time for each successful row.

Confirm that Review works, an explicit save retains source attribution and exports preserve it. Use a temporary case. Check that logs and exported files contain no provider secrets.

**Evidence that can travel with the code**  
Share test definitions, synthetic inputs, route counts and anonymized verification summaries. Keep original case material, licensed markup, raw provider responses and personal configuration on the operator machine.

## 7. Priorities for the expanded team

Sequence work by dependency. The first two tracks can run in parallel. The later tracks require evidence from the earlier ones. These are proposed milestones, without staffing or delivery commitments.

| Priority / owner | Work package | Exit condition |
|---|---|---|
| P0   Release lead | Create a private repository, separate local data, document Windows installation and add offline tests. Decide the future of ten legacy Google controls immediately. | A second developer can clone, install, run and test without private files or shared credentials. Each legacy control has a recorded disposition. |
| P0   QA and privacy | Record source permissions, collection rights, evidence retention and redaction rules. Test clean exports and recovery. | Reviewers can trace a result, restore a test backup and confirm the release has no case data or secrets. |
| P1   Integrations | Try MuckRock read-only access for Business 7 and 21. Recheck CORE connectivity. Review OpenCorporates terms and the 11 technical blockers. | Each path has a verified result or a dated failure reason. Capture cost assumptions, expiry and throttling. |
| P1   Platform owners | Apply for permitted social capabilities. Keep indexed sources clearly labeled. Add per-connector health and consent tests. | An approved account returns a bounded public topic result. Missing scopes and stale data are visible to the analyst. |
| P2   Research and UX | Build a labeled evaluation set for correlation and sentiment. Preserve the current UI and require human review for ambiguous links. | Measure false matches, precision and recall by source and language. Document uncertainty and reviewer corrections. |
| P3   Operations | Design multi-user isolation only after requirements are agreed. Evaluate identity, access control, audit, encryption, queues, backups and incident response. | A threat model, restore drill, load test and deployment review pass before a network rollout. |

**Open decisions for the project owner**  
Choose a release license for original code after a rights review. Set a provider spending cap and a retention period. Assign maintainers before granting team access. No paid provider is needed to run the offline tests.

## 8. What to hand to a new developer

The repository should contain reusable engineering assets. The live analyst environment stays on the workstation. Sharing source code and hosting an investigation service are separate decisions.

### Read the code in this order

| Area | Files and responsibilities |
|---|---|
| Startup and access | Start-Fieldbook.cmd, server.py, access.py and snapshots.py control startup, browser pairing, persistence and backup. |
| User experience | web/studio.html, web/research.js, web/tools.js and web/monitor.js are the current interfaces. Root-level prototypes are historical. |
| Connectors | sources.py, zip_access.py, zip_providers.py, social.py and provider_keys.py handle catalogs, routing and credentials. |
| Analysis | pipeline.py, workers/, phase1/contract.json, signals.py and case_review.py cover entity processing and review. |
| Monitoring and reports | monitor.py, pulse.py, reports.py and briefing.py manage collection, summaries and exports. |
| Evidence and validation | Read the operator and API guides, worker examples, test modules, browser checks, map notices and the status tables. |

### Release boundaries

The supplied Michael Bazzell archive carries non-distribution and non-commercial terms. Keep its HTML, extracted assets, generated inventories and detailed private audits out of shared Git history. The original forms remain a local feature.

Keep SQLite files, private exports, downloads, session material, encrypted provider files, backups, personal contact data, virtual environments and installed packages outside Git. Each developer should configure their own authorized account.

### What the estimates do not cover

The workstation has no dedicated cloud infrastructure requirement. There is no verified monthly spending total. Paid API plans, hosting, staffing, monitoring and backup costs require current quotes and expected workload.

**Basis for this assessment**  
Code and test inspection, the runtime catalog and provider status, the earlier verification register and three dated CSV checks. Treat historical plans as design context. Recalculate access and coverage after each provider change.

