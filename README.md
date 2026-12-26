# Fieldbook

A Windows research desk for collecting public information, connecting evidence and sharing case reports.

[One-page project update](docs/Fieldbook-Status.pdf) · [Sharing and credits](docs/NOTICE.txt)

## Start here

On a configured laptop, open [Start-Fieldbook.cmd](Start-Fieldbook.cmd). The [Windows shortcuts](tools/windows) open the Library, Monitor and account settings directly. Use [Stop-Fieldbook.cmd](Stop-Fieldbook.cmd) to close the service.

<details>
<summary>First setup on Windows</summary>

Install Python 3.12 with Tk, Node.js and npm. From the project folder in PowerShell, run the following commands.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
py -3.12 -m venv workers\.venv
.\workers\.venv\Scripts\python.exe -m pip install -r workers\requirements.lock
npm.cmd ci --ignore-scripts
.\tests\Verify-Team.ps1
.\Start-Fieldbook.cmd
~~~

A fresh installation starts with 50 tools. The original collection, saved keys and case records stay on the owner’s laptop. Run the optional Edge check with `node tests/browser/team-smoke.cjs` on a fresh installation.

</details>

## What works

The Research Desk, Library and Monitor share the same cases. You can save sources, see connections, follow public news and export reports.

On 18 December 2026, one live search per service returned 6 SerpApi results, 10 YouTube videos and 15 CourtListener records.

| Original laptop · 26 December 2026 | Forms | Coverage |
| --- | ---: | --- |
| In the app | 312 | Some offer a substitute for the original search. |
| Other actions | 169 | 135 open websites. The rest share controls or list sources. |
| Unavailable | 265 | 255 are excluded. The remaining 10 have the blockers below. |
| **Total** | **746** | |

### Radio and remaining forms

Open Research Library, choose Radio, then select form 6. Choose AREG 2, enter 10000 kHz and select **Tune AM**. The receiver confirmed 10,000.00 kHz in AM mode on 26 December. Reception varies. **Stop** releases the connection. A tuning note records the request only.

The [AREG public receivers](https://www.areg.org.au/remote-hf-rx) use unencrypted HTTP. The receiver sees your IP and selected frequency. Leave personal details out of the player.

| Remaining forms | Why they are unavailable |
| --- | --- |
| 255 excluded | Privacy, access restrictions, credential retrieval, probing and similar operations |
| 5 provider restrictions | eBay, Spam.org, Linktree, X and Reddit need a supported provider connection |
| 2 Telegram forms | The public channel and message preview timed out on this laptop |
| 2 sender checks | [EmailRep](https://docs.sublime.security/reference/emailrep-introduction) requires an existing key. [CleanTalk](https://cleantalk.org/help/api-spam-check) requires an API key. |
| 1 download service | The third-party video downloader has no verified supported interface |

Use [Configure Sender Keys](tools/windows/Configure-Sender-Keys.cmd) if you already have authorized keys. In the Library, retry each Telegram or sender form individually. After a successful check, Fieldbook remembers the provider and time for 24 hours. A failed provider check clears its status. No search terms or results go into that status record.

## What comes next

- Test the full workflow on a second Windows laptop.
- Check the 28 forms with accounts set up and resolve access for the remaining 36, already counted under other actions.
- Obtain access and test direct monitoring on X, Facebook, Instagram, Reddit and TikTok.
- Measure how reliably Fieldbook matches records and rates the tone of headlines.

## Where to work

| Folder | What it contains |
| --- | --- |
| [fieldbook](fieldbook) | [Cases](fieldbook/cases), [library](fieldbook/library), [providers](fieldbook/providers), [monitoring](fieldbook/monitoring) and [accounts](fieldbook/accounts) |
| [web](web) | Pages, styles, maps and browser controls |
| [workers](workers) | File review and data processing |
| [tools](tools) | Windows shortcuts, library audits and report utilities |
| [tests](tests) | Application and browser checks |
| [docs](docs) | Project update and credits |
