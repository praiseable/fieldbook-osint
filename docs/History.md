**Historical notes.** See the [current Windows operator guide](../OPERATOR.md) for access, integration coverage, backups and limitations.

# Fieldbook implementation guide

Use [Start-Fieldbook.cmd](../Start-Fieldbook.cmd) for the current desk, [Start-Research-Library.cmd](../Start-Research-Library.cmd) for the Research Library on that same desk, or [Start-Monitor.cmd](../Start-Monitor.cmd) for monitoring. Opening index.html from disk shows only the historical static inventory. The installed library and assets live under node_modules. Restore with `npm ci --ignore-scripts` if necessary. Open architecture.html for the standalone diagrams.

See [Free API setup](../API-SETUP.md) to configure the Research Library. Keep the licensed archive (operator-only file), inventories, credentials and all local case material private.

## Decision

Keep a single browser application with two separate data paths. A read-only build imports archive metadata. A browser component processes numbers in memory. A backend, database and queue add little value for these operations. A literal source merge would combine incompatible runtimes and expose unrelated pages to global functions and shared DOM identifiers. In Telephone.html, doPopAll assumes three fields and doSearch functions construct external URLs. Preserve that page as a private reference. Do not split international numbers into those fields.

## Review and disposition

The repository review covers the linked READMEs, not a full source or dependency audit.

| Source | Role | Decision |
|---|---|---|
| tools.zip | 28 main pages, 79 stream pages, 9 supporting files including two .DS_Store entries | Inventory only. The 3 directory entries hold no code. The archive license permits private modification, prohibits distribution and commercial use including commercial training. Keep original content out of releases. |
| [intl-tel-input](https://github.com/jackocnr/intl-tel-input) | Country picker and bundled numbering rules | Installed 25.15.1 via npm. Pakistan is the editable initial selection. No IP inference. |
| [libphonenumber-for-php](https://github.com/giggsey/libphonenumber-for-php) | PHP validator | Optional if a PHP application later accepts submissions. Revalidate on that server using the contract below. |
| [libPhoneNumber-iOS](https://github.com/iziz/libPhoneNumber-iOS) | Native iOS | Option for an existing Objective-C client. |
| [PhoneNumberKit](https://github.com/marmelroy/PhoneNumberKit) | Swift | Original repo points to [new core](https://github.com/PhoneNumberKit/PhoneNumberKit). Choose one native parser per client. |
| [Phunter](https://github.com/N0rz3/Phunter) | Python phone research CLI | Reference only. Account discovery is outside local validation. |
| [SearchPhone](https://github.com/HackUnderway/SearchPhone) | Python API client | Reference only. External requests disclose inputs to providers. |
| [X-osint](https://github.com/TermuxHackz/X-osint) | Python and shell toolkit | Reference only. No shell execution from the UI. |
| [OSINT tools](https://github.com/topics/osint-tools) and [phone number](https://github.com/topics/phone-number) | Topic lists | Discovery only. No installable combined package. |

## Proposed cross-platform contract

Input is a raw string and ISO two-letter region. An explicit international calling code takes precedence. Reject extensions and alphabetic input. Return either a valid canonical string and display text or an error without a number. Never use a numeric database type for telephone numbers.

```json
{"raw":"+1 202 555 0123","region":"PK"}
{"valid":true,"e164":"+12025550123","display":"+1 202-555-0123"}
{"valid":false,"error":"INVALID_NUMBER"}
```

The browser currently renders these values directly. No HTTP endpoint exists. Compare canonical values across clients, allow punctuation differences in display text and record library versions when investigating disagreements. Numbering plans change. Retest after metadata updates.

## Migration order

1. Rebuild the manifest with `python inventory.py "path/to/tools.zip"`. Compare archive and file hashes to flag changes. The inventory counts parsed form tags, script tags with src, iframe tags and literal window.open calls. It cannot establish which destinations work.
2. For private migration, classify individual functions as local transformations, documentation, embeds or network requests. Prioritize standalone local formatting and calculation utilities. Give each a unique module ID, typed inputs, deterministic output and fixture tests. Keep original scripts out of the shared DOM.
3. Keep external embeds and outbound search forms disabled. For a distributable edition, use independently authored modules and remove archive-derived data unless redistribution rights have been obtained.
4. Add a native or PHP implementation only when that deployment exists. Test national inputs, international prefixes, leading zeroes, short numbers and invalid input against the same synthetic fixtures.

## Verification

Run `node test.cjs` with Playwright available on Node's module path and Edge installed. The smoke test checks row count, filename filtering, diagrams, US and UK examples, invalid inputs, reset, page errors and HTTP(S) requests. It does not test the original archive scripts or external services.
