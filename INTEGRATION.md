**Historical notes.** See the [current Windows operator guide](OPERATOR.md) for access, integration coverage, backups and limitations.

# Fieldbook | Integrated research desk

Open http://127.0.0.1:8765/ or refresh the old /index.html bookmark. Start-Fieldbook.cmd launches it after a reboot. Stop-Fieldbook.cmd stops the local background instance. Use the original project folder so both Python environments and the private ZIP extraction stay available.

## First investigation

1. Select a case or create a new one. Public search defaults to four sources. Choose providers before submitting. Search sends your words to the providers displayed on screen. Keep personal numbers and private evidence out of those queries.
2. Search a public topic such as climate change. Each provider shows its own results or error. Open the original publication before relying on it. Save a result directly or choose Review for notes. Additional web searches open external tabs.
3. For a report you found elsewhere, select Web source. Paste the public URL, quoted passage, credited author and date. This is a manual citation. The server never visits that URL. File also accepts saved HTML, PDFs, office documents and images.
4. Case relationships connects records through shared search terms, citations, URLs, submitted names, coordinates, numbers, document hashes and other matching data. Co-occurrence does not prove identity. Review the source records. Both report buttons export the full case irrespective of filters.
5. The tool directory shows the closest available function for each original page. The inventory link inside it retains the archive audit.

## Phone workflow

Save a text source containing the synthetic example +1 202-555-0123. Then use Phone to check that number. The preview lists earlier matching records in this case. National numbers in pasted text assume PK. For international material include the calling prefix. The phone tab allows an explicit region. Compare metadata with independent evidence and record your own assessment. A spam label is a manual judgment, never an external reputation score.

Plan area, possible time zones and original carrier come from offline numbering metadata. They do not establish current device location, active service, account ownership or current network. No public topic searches are triggered by phone checks.

The optional authorized carrier check requires TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN in the environment of the process launching Fieldbook. The app does not read credentials from a browser form or from the Phase 1 template. Stop and restart after configuring the server environment. The button appears only if both variables are set. Each confirmed call sends one number to Twilio and may incur charges. Service and geographic coverage vary. No paid requests were made during verification.

## Original module coverage

These are functional replacements or limited alternatives, not one-to-one reproductions of 746 original forms. Original scripts are not executed. Availability of remote pages, broadcast playlists and provider data may change. The media view includes legacy directory links as well as direct stream references. HTTP-only items are citation-only. External links may require a compatible player or geographic access. Remote radio receiver controls are excluded.

| ZIP page | Original forms | Current behavior |
|---|---:|---|
| Address.html | 18 | Place names and map links. No property owner records. |
| API.html | 18 | Optional authorized Twilio line lookup only. |
| APILinks.html | 0 | Public catalog access. No legacy provider accounts imported. |
| Breaches.html | 34 | File integrity hashes only. No breach data or credential searches. |
| Business.html | 28 | Legal entity names, LEIs and registration status from GLEIF. |
| Communities.html | 78 | Public Hacker News discussions by topic. |
| Currencies.html | 26 | Coinbase spot price pairs. No wallet attribution. |
| Documents.html | 30 | Internet Archive texts and local PDF inspection. |
| Domain.html | 89 | Normalize a supplied name and compare saved case evidence. |
| Email.html | 25 | Parse a supplied address and derive its domain locally. |
| Facebook.html | 64 | Record a supplied post URL, quotation and date. |
| Images.html | 22 | Wikimedia image descriptions and manual reverse-image services. |
| index.html | 0 | Original book landing page replaced by the case desk. |
| Instagram.html | 19 | Record a supplied post URL, quotation and date. |
| IP.html | 27 | IPv4 and IPv6 classification only. |
| License.html | 0 | Michael Bazzell © 2024. Private use only. No commercial use or distribution. |
| LinkedIn.html | 14 | Record a supplied public post and citation. |
| Location.html | 32 | Convert coordinates and open a map. |
| Name.html | 28 | Document an author credited by a supplied source. |
| Pastes.html | 0 | Inspect supplied text locally. |
| Radio.html | 18 | Broadcast links and Radio Browser station catalog. No remote receiver control. |
| Search.html | 35 | News, encyclopedia, research and manual web searches. |
| Telephone.html | 33 | Plan metadata, case matches and optional authorized carrier request. |
| Twitter.html | 32 | Record a supplied post URL, quotation and date. |
| Username.html | 30 | Record a credited handle from a supplied source. No account discovery. |
| Vehicle.html | 12 | Decode a VIN using NHTSA vehicle specifications. |
| Video.html | 1 | Private video directory. Availability depends on the original broadcasters. |
| Videos.html | 33 | Internet Archive films and local YouTube link parsing. |

## Limits

No bulk personal-profile searches, account enumeration, breach-data retrieval, offensive reconnaissance or CAPTCHA evasion. The original Python tools are not run as third-party command-line applications. Social platforms support supplied citations only. Reverse-image search services require manual submission on the provider site. The new public providers substitute for selected legacy sources. The unencrypted case database stays on the laptop. Use a private session and back it up with the service stopped.

Use trusted files only. The worker is a subprocess, not a security sandbox. Maximum upload 10 MiB. Office imports read selected XML text and properties, not macros, spreadsheet formulas, numeric tables or embedded objects. No OCR. Excerpts are limited to 3,500 characters. Imported file phone matches use the excerpt. The submitted text tool scans up to 80,000 characters. Only saved findings persist. The document digest is computed over the full original file. Keep originals separately.

Tests use studio-test.cjs (Edge and a disposable database), test_public.py (live generic queries), test_integration.py (local contracts and simulated carrier responses), and workers.test_workers. Internet Archive provides a fallback when Wikimedia Commons fails. Public providers can throttle, block or return empty responses. The health indicator checks local worker imports only.
