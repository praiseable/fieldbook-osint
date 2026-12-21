# Fieldbook | Windows operator guide

> This guide includes operator-only workflows. Read the [standalone setup](README.md) first. The developer checkout ships without the original archive or any account secrets.

## Open the workspace

Double-click [Start-Fieldbook.cmd](Start-Fieldbook.cmd). It starts or reuses the local server and opens the **Research desk**. [Start-Research-Library.cmd](Start-Research-Library.cmd) opens **Research Library** on that desk at **Search Engines**. The old Start-Tools shortcut still works. [Start-Monitor.cmd](Start-Monitor.cmd) opens **Case monitor**. All three launchers share one case database. To use a different tab, double-click [Unlock-Code.cmd](Unlock-Code.cmd) and enter the displayed code at http://127.0.0.1:8765/. Each code works once for three minutes. The pairing helper uses the same Windows user as the service. The desktop browser session lasts 12 hours or until restart or logout. Lock signs out that browser. Close the window when leaving the computer. Do not share the codes, pairing URLs or Windows account. The app continues to run only on loopback.

## API setup for the Research Library

Run [Configure-Free-APIs.cmd](Configure-Free-APIs.cmd). See the [step-by-step guide and all 64 mappings](API-SETUP.md). Local settings reload on refresh. A configured provider still requires a live test.

## Social monitoring

[Open Social](http://127.0.0.1:8765/monitor?view=social) from a paired browser. If you need to pair, run [Start-Monitor.cmd](Start-Monitor.cmd), then choose **Social**.

1. Open **Social** for the latest available indexed coverage. Leave the public topic blank for a general sample, or enter a subject such as **climate** and click **Search**. Select **Off** for platforms you want to exclude.
2. Select a platform tile to focus the list. Choose **Review** to inspect the excerpt, the source, date and any supplied engagement counts. Choose an existing case and **Save evidence** to save a copy and a private note.
3. To keep watching the topic, select **Monitor this topic**, name the case, check its sources, choose a schedule and select **Create & run**. You can also add social sources to an existing case in **Settings → Social monitoring**. The public topic is separate from the local title filter. Leave the latter blank unless you want an additional filter on returned titles.
4. Open **Cases** to see new entry counts. The new entries filter shows arrivals since you last marked the entire inbox reviewed. Marking the inbox reviewed applies to all collected entries, including ones hidden by filters. Use a platform filter for separate PDF and JSON reports.
5. Click the source count for retrieval times, failures, cached checks and matching counts. A blocked source stays visible. A failed direct request never switches silently to indexed content.

### What a social result means

**Indexed** requests up to 100 Google News search entries per selected platform with a seven-day window, using the US English edition. Fieldbook checks that the source is the main X, Facebook, Instagram or TikTok domain. Only the indexed title, date and link are available. These entries can be abbreviated, delayed or unrepresentative of the platform. The source link goes through Google News.

**HN shares** uses the [Hacker News search API](https://hn.algolia.com/api) to find recent links to Reddit discussion pages. The visible headline, date and submitting discussion come from Hacker News. The listed community comes from the Reddit link. Direct Reddit content and vote counts require the Reddit API connection.

The public view checks again every five minutes while visible and unchanged. Direct API searches require a manual search or a case schedule. Responses may be cached for up to five minutes. Each run reads a bounded recent sample. It does not backfill every post between runs. Refreshing an existing source item updates the inbox entry. Saved evidence remains a separate snapshot.

### Direct connections

Open **Social → Connections → Configure**. Use developer credentials for authorized projects and accounts. Never enter browser cookies or account passwords. Windows DPAPI protects saved settings in files next to the app. Environment variables of the same names take precedence. Existing secrets are never returned to the browser or included in case exports. Setting a credential does not confirm it works. Select the desired mode, click **Search**, then inspect **Source status**. Replace expired user tokens here. Removing a local setting does not revoke a provider-issued token.

| Mode | Required settings | Coverage |
|---|---|---|
| [X recent search](https://docs.x.com/x-api/posts/search/introduction) | X_BEARER_TOKEN | Recent public posts matching a topic. A search retrieves up to 25 results and may consume paid API credits. |
| [Facebook Page](https://developers.facebook.com/docs/graph-api/reference/page/published_posts/) | FACEBOOK_PAGE_ID, FACEBOOK_PAGE_TOKEN | Up to 50 posts published by an authorized Page. Use a Page token with the required read permissions. |
| [Instagram Login](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started) | INSTAGRAM_USER_ID, INSTAGRAM_ACCESS_TOKEN | Up to 50 media entries for the authorized professional account. |
| [Instagram hashtag](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-hashtag/recent-media/) | IG_HASHTAG_USER_ID, IG_HASHTAG_ACCESS_TOKEN | Separate Facebook Login authorization and approved public hashtag access. Enter a single hashtag. Meta limits distinct hashtags and the recent media window. |
| [Reddit Data API](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki) | REDDIT_USERNAME, REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET | Approved app with client-credentials access. The developer username is used for the required user agent. Up to 50 public submissions from search or recent popular community posts. |
| [TikTok Display](https://developers.tiktok.com/doc/tiktok-api-v2-video-list/) | TIKTOK_ACCESS_TOKEN | Up to 20 public videos of an authorized account with video.list access. |
| [TikTok Research](https://developers.tiktok.com/doc/research-api-specs-query-videos/) | TIKTOK_RESEARCH_CLIENT_KEY, TIKTOK_RESEARCH_CLIENT_SECRET | Approved research project with research.data.basic. Search a keyword or hashtag across seven UTC dates. Up to 50 archived records with reporting delays. |

Only send topics suitable for public disclosure. Topic searches disclose the topic to selected indexes or topic APIs. The authorized Facebook Page, Instagram account and TikTok Display modes retrieve account content and filter the topic locally. Service approval, regional availability, credits and rate limits vary. Direct access to private messages and private profiles is outside these connectors. Use the provider's retention and sharing requirements when managing saved content.

## Monitor public coverage

[Open the monitor](http://127.0.0.1:8765/monitor) after starting the local service. **Top trends** reads the current public feeds. **Research desk** opens the existing tools, evidence, graph, files and reports. Use **Case monitor** in the desk header to return to the same case.

1. Choose **New case** or open an existing case under **Cases** and choose **Set up feeds**.
2. Select the sources. To follow a topic, enter comma-separated phrases such as `energy, oil, electricity`. A match anywhere in a title is enough. Leave the field blank for all entries. The laptop matches titles locally. Standard feed requests contain no case names, private title filters or notes. Social searches send the separate public topic to selected search providers.
3. Choose **Create & run**. Collection continues in the background. Click the feed count for timestamps, matched totals and errors. **Refresh** reloads the current view. **Run now** checks selected feeds again. Successful responses can be reused for five minutes and failures for one minute.
4. Select a day, platform, publisher, theme, country, term or sentiment to see the matching entries. Search within the current view. **Clear all** restores the inbox. The timeline covers the seven UTC dates ending with the latest visible entry. Other charts summarize the entire filtered view. The feed times and schedule use your browser's time zone.
5. Choose **Review** to read an entry, visit its source or add a review note. **Save evidence** adds it to the same case in the research desk. In the other direction, **Link title to monitor** makes a saved record with a web link and title available for analysis. The private note stays in the desk. **Unlink title** keeps the original evidence. Moving a linked record to trash hides its title in the monitor.
6. Use **PDF briefing** or **JSON** for all entries matching the current filters, including entries on other pages. The PDF has a summary, collection status, method notes and a linked register. The monitor export omits analyst notes. Review titles and URLs before sharing. Use the desk's report for the case evidence and notes.
7. Open **Portfolio** to compare two populated inboxes. **Schedules** lists plans, shift and owner labels. These are local handoff labels. Everyone using this Windows account has the same access.

### Sources and interpretation

The monitor reads public headlines from Dawn, ARY News, Geo News, Google News Pakistan, BBC World, TechCrunch, UN News and NASA. It also reads Hacker News submissions, Google Trends Pakistan and the public YouTube feeds of BBC News and Al Jazeera English. No API key is needed for these feeds. All public feed requests disclose the laptop's network address to the provider. A source failure leaves the other sources available. Coverage depends on the entries the providers currently publish. Google Trends traffic is an approximate figure supplied by Google. Headline counts measure entries, including possible coverage of the same event across feeds.

**Import** accepts authorized UTF-8 CSV or JSON arrays of up to 500 rows and 760 KB before conversion. Use the CSV header offered by the import dialog. Include `title` and optionally `url`, `publisher`, `platform` and `published`. Use ISO dates or timestamps with an offset. Dates without an offset use UTC. Imported links are only opened when clicked. Imports are local snapshots. They do not sign in to or poll a social network.

Sentiment, themes and emotions are English title keyword rules, with neutral covering both no signal and ties. They can miss sarcasm, negation and other languages. The map counts explicit country references. Names can be ambiguous. A country mention does not establish a source's location. The map uses local [Natural Earth](https://www.naturalearthdata.com/) geography. Rebuild `web/world.json` using `node build-world.cjs` with the development dependencies installed. See [third-party notices](MAP-NOTICES.txt).

### Collection and retention

Checks default to manual. In **Settings** choose 30 minutes, hourly, every six hours or daily. The service checks due plans every 20 seconds while running. Overdue plans run once at startup. Closing a tab or locking the browser leaves scheduled checks running. Choose **Manual only** and **Save settings** to stop them. The laptop does not collect while off or asleep. No messages are sent to assignees.

Each case retains its most recent 2,000 distinct inbox additions and displays up to 500 linked desk records. A revised title or another provider can create another entry. Changes to a feed plan apply to future runs and preserve previous entries. Saving to the desk protects evidence from inbox rotation. Trashing a saved evidence copy leaves the original public feed entry in the inbox. The monitor uses the same local SQLite database, session and backup procedure as the research desk. The working database and downloaded PDF and JSON files are readable by the Windows account.

## Using the newly integrated ZIP searches

Open **Research Library → In-app providers**. Select the original page, choose **Provider** beside the row, then choose **Fill public example → Search selected sources**. For a map, wait for the map itself to display. **Review** shows the citation. **Save** stores it in the active case.

- Try Search 8 for Google Patents, 9 for Bing and 10 for Bing News. Documents 30 reads Google Books. Videos 26 searches Internet Archive TV News metadata.
- Try Communities 48 for the Pinterest publisher feed. The separate Telegram Group and TelegramChannels.me directories show public listings only. They do not retrieve channel messages.
- Maps 3–11 and 22 display embedded views. Loading a view sends coordinates to the selected map service. The map may use the nearest available panorama. Check the location visually. The export stores the requested coordinates and source link. The map itself stays with the provider. Maps 24 displays the original Esri Wayback tile and stores its digest. Maps 26 returns nearby KartaView photo records.
- The 465-form review (operator-only file) lists each source line, handler, active behavior and limitation. The live checks (operator-only file) record sample counts and UTC timestamps. An embedded map counts as one view. A publisher card can contain several entries. These counts do not measure unique findings.
- The 64 conditional forms (operator-only file) keep their working web destinations until credentials are configured. Their request and result handling was tested with fixtures. Provider permission, plan eligibility, costs and real responses still need verification.
- For social connections use the existing **Case monitor → Social** connection settings, then reload the desk. The [setup wizard](Configure-Free-APIs.cmd) stores eligible provider settings under this Windows account. The service also reads the named environment variables. Restart the service after changing environment variables. Keys stay on the server. Confirm provider usage only if the quota and cost are acceptable. Do not paste credentials into a search, a case, a report or chat.
- Google document-format searches use an existing authorized Programmable Search Engine and a separate request for each extension. [Google's service notice](https://developers.google.com/custom-search/v1/overview) states that new customers cannot enroll and existing access ends January 1, 2027. The document controls remain external without this entitlement.

## What is available

Use [Research Library](http://127.0.0.1:8765/?library=Search) or open **Research Library → Original forms**. Select a page on the left. Enter a term beside a form and press Enter to prepare that action. **Populate All** fills matching fields displayed on the page. It sends no searches. Choose the provider and review the prepared request in the workspace. Use **Back to** to return to the same fields. Switching pages or changing filters clears the fields.

[In-app providers](http://127.0.0.1:8765/?library=providers) lists provider forms. [Unavailable now](http://127.0.0.1:8765/?library=pending) shows the current reasons. Select a reason or page to narrow the list. The pending CSV (operator-only file) includes original source lines, limits and key names. Historical snapshots preserve their original membership even if actions later become available.

Search by page, label or operation, or filter by status. Every parsed original form has an entry and its original line number. Categories are general shortcuts. A category does not imply implementation of every form on that page.

| Status | Count | Meaning |
|---|---:|---|
| Provider | 79 | Provider requests, conversions or public viewers inside Fieldbook |
| Local | 7 | Local converters and validators |
| Directory | 14 | Groups of media references |
| External | 163 | Prepare a link to a provider, then review results on its site |
| Public alternative | 37 | A different public source or a narrower search |
| Offline alternative | 154 | Check a supplied file, compare passages or search an export |
| Requires credentials | 8 | Carrier, enterprise, YouTube and licensed marketing APIs |
| Shared input | 18 | Reuse a value to prepare related actions. Each destination opens separately |
| Unavailable | 266 | Original actions without verified live coverage, including two sender checks awaiting keys and two Telegram connections |
| Total | 746 | Multiple forms can use one provider |

**Find live results.** Open **Live results** above the workspace. Choose the source, enter a value or select **Fill public example**, then **Search selected sources**. Review a result before saving to the active case. The source, retrieval timestamp and available catalog timestamps accompany the results. The panel separates original providers from alternatives.

**Use the original inputs.** In **Research Library → Original forms**, select **Clear filters**, then set **Review outcome** to **Live**. This shows the fifteen restored controls from the 281-form baseline. Select **Provider**, enter the requested value and use the search or load button. Review the result before saving it. A name is sent to one service only. Tumblr, Medium and YouTube show the page title, up to ten published entries, dates and source links. The two TikTok forms share the same public creator card. They do not reproduce private content, paywalled articles or the provider’s interactive website.

| Form | Test input | Output |
|---|---|---|
| Communities 19 · Hacker News | pg | Published byline, creation date and karma |
| Communities 71 · Mastodon | mastodon | Public matches opted into the directory |
| Communities 48 · Pinterest | nasa | Publisher feed and recent pins |
| Communities 67 · GETTR | gettr | Canonical public card title |
| Images 22 · Flickr | 44494372@N05 | Public NASA Commons feed by NSID. This is a subset of getInfo. |
| Username 16 · Gravatar | wordpress | Published display name and card link |
| Username 24 · Snapchat | nasa | Published page title and link |
| Username 19 · Facebook | NASA | Public Page and timeline in the official viewer |
| Username 20 · Instagram | nasa | Public publication card and post grid |
| Email 19 · Proton | security@proton.me | Public OpenPGP key, signed user ID check and download |
| Communities 28 and Username 21 · TikTok | tiktoknewsroom | Public creator title and optional embedded publication preview |
| Username 23 · Tumblr | staff | Blog title and posts from Tumblr RSS |
| Username 25 · Medium | Medium | [Author feed](https://help.medium.com/hc/en-us/articles/214874118-Using-RSS-feeds-of-profiles-publications-and-topics) keyed by the published handle |
| Username 26 · YouTube | YouTube | Channel title, description and releases. A published @handle is also supported. |

**Three former link-only forms.** In **In-app providers**, choose Communities 72 for the Mastodon hashtag timeline or Videos 24 and 25 for Internet Archive Movies and Community Video. Use **climate**, **news** and **climate** respectively. These are outside the historical 281. The hashtag reader skips sensitive or hidden posts. The directory reader shows a filtered sample. Each request goes only to the chosen provider.

**Review the 266.** Open **Research Library → Original forms → Historical snapshots**, check **Earlier 266 excluded**, then choose **Live** under **Review outcome** to see the ten recovered controls from this group. All 266 decisions (operator-only file) identify the exact source and verification scope. The historical group stays at 266. The current Excluded count covers 255 controls. One more has a provider access issue.

**Read a public page.** Choose Username 19 or 20 and enter the known published name. The [Facebook Page plugin](https://developers.facebook.com/docs/plugins/page-plugin/) supports public Pages. Instagram controls whether it will show a publication. Loading either viewer connects your browser directly to the selected publisher, which can use its own cookies subject to your browser settings. Fieldbook does not scrape the page. Confirm visible content to create a citation, add a note and save. If the viewer is empty or asks for sign-in, choose **Page unavailable**. JSON and PDF contain your citation, observation time and notes. The publisher’s media and page text stay in the viewer.

**Check a public key.** Email 19 calls [Proton’s public key service](https://proton.me/support/download-public-private-key) for a known contact. The built-in sample comes from [Proton’s published contact](https://proton.me/.well-known/security.txt). Its fingerprint was recorded on first use. This alone does not establish identity. Fieldbook checks the pinned fingerprint, primary key and signed primary address locally with OpenPGP.js and Node.js. Only a matching public key is available for download. Save the .asc file separately if needed. The case stores the address, key details and file digest.

For another known contact, edit the UTF-8 file named `.fieldbook-pgp-contacts.json` beside server.py. Use a JSON object with a lowercase recipient email as each property name and the independently confirmed 40- or 64-digit hexadecimal fingerprint as its value. No passwords, private keys or API secrets belong there. The address is sent only after a matching contact entry is found. The file is local and excluded from version control. A changed or unverified key produces no download.

**View a public creator card.** Choose either TikTok control and provide one published handle. Fieldbook reads the [TikTok creator oEmbed](https://developers.tiktok.com/doc/embed-creator-profiles/) and validates the returned creator URL. Choose **Load TikTok preview** to connect your browser to the provider in a separate, sandboxed frame. This can use the browser’s TikTok cookies depending on your settings. Choose **Close TikTok preview** to disconnect the frame. Reports include the card title, citation, query, form reference and retrieval time. No videos, embedded scripts or profile history are saved. The separate people search is excluded.

**Check the original rows.** The 281-form audit (operator-only file) records every original input and its disposition. Verification (operator-only file) records live sample results. Run audit_281.py with the ZIP path to recheck the archived pages without executing their scripts. The historical filter stays at 281. The current Unavailable status covers 266 of these rows. The other live-check filter lists 15 separate checks and does not count them as restored originals.

**Configure sender checks privately.** For Email 13 use a CleanTalk API key with [spam_check access](https://cleantalk.org/help/api-spam-check). For Email 5 use only an existing [EmailRep key](https://docs.sublime.security/reference/emailrep-introduction). The provider says new keys are no longer issued. A Sublime platform key cannot substitute. Both integrations have been tested with simulated provider responses. Their live access still needs verification.

Double-click [Configure-Sender-Keys.cmd](Configure-Sender-Keys.cmd) in the project folder. The console hides input. Leave any unavailable field blank. Windows protects each stored key using the current user’s DPAPI credentials. To remove a stored key type REMOVE in its field. Process settings EMAILREP_API_KEY and CLEANTALK_API_KEY take priority. Refresh the browser after saving. The helper never sends a test request.

Go to **Unavailable now → Key required**, choose the sender provider and confirm a request only for an authorized message. CleanTalk receives a digest of the normalized sender address. EmailRep receives the address. A saved record contains the query. Check the case before sharing exported data. A configured key does not guarantee valid access or available quota. The audit status is the result at release time. A successful sender or Telegram retry marks that form live in the current tab and adds the verification timestamp to its coverage CSV. A failed retry or page refresh restores the release status. The case records are separate from this temporary display.

**Retry public broadcasts.** Select **Connection failed** and choose **Retry original service**. Communities 73 and 74 request the public channel page and message preview respectively. The first installed check (operator-only file) received a channel title. Further checks timed out, and the message preview could not be verified. A transport timeout triggers one retry on the canonical [Telegram link](https://core.telegram.org/api/links). Access refusals and rate limits stop immediately. No Telegram key is required by those original public web forms. No private group or account lookup is included.

**Read published material.** From **Live results**, choose YouTube, Tumblr or Medium for recent publications. For Flickr, X, Hacker News and Mastodon supply a single public photo, status, story or post link. Use the example to see the accepted URL format. Alternatively paste a supported URL in **Web source** and choose **Prepare live read**. Confirm the service and click **Search selected sources**. The link goes only to the selected service. Uploaded files, quotes and case notes stay local. Results contain a title or excerpt, a citation and the available dates or other metadata. The reader runs no embedded scripts and does not retrieve a person’s account details. A private, missing, blocked or malformed response may prevent verification.

**Check your mail domain.** Choose **Google Public DNS** and enter a domain you administer. Fieldbook requests the SPF and DMARC TXT declarations via [Google Public DNS](https://developers.google.com/speed/public-dns/docs/doh/json). It displays a summary for each. “Unavailable” means the request failed. “No direct declaration” means no matching record was observed at that exact name. The summaries omit addresses, other TXT values and reporting destinations. They cannot verify delivery, authentication or inherited policy.

**Review the 283.** Choose **Research Library → Original forms → Historical snapshots → Earlier 283**. The form-by-form audit (operator-only file) covers the original 283. WalletExplorer and Discord now return live in-app results. Eight other controls have separate live options with different coverage and remain unavailable under their original providers. Of all 746 controls, 283 have in-app workflows including local processing, public alternatives and eight credentialed controls. Counts include shared providers and offline actions.

- WalletExplorer accepts a public Bitcoin address. The displayed balance and transaction sample are as indexed by the provider. It may lag the chain.
- Discord accepts published invitation URLs for publicly discoverable communities using vanity codes. Only a preview is returned. The app cannot join a server.
- OpenFEC accepts either a federal committee ID or a committee name. Use **View totals by cycle** on a matching committee. FEC_API_KEY is optional. The public demo key has a lower quota.
- AWS Open Data, CERT Polska and Spamhaus DROP use public catalogs fetched on demand. Searches against these three sources stay on this laptop. The app caches downloaded lists in memory for 60, 30 and 60 minutes respectively. Result metadata distinguishes download time from lookup time. No match is inconclusive. An unsuccessful refresh shows an error. Check [Spamhaus terms](https://www.spamhaus.org/drop/terms/) before use.
- **Phone → Analyze** offers two separate US FCC checks. **Check FCC reports** compares the number shown on caller ID. **Check advertised number** compares the number the advertiser supplied during the call. Each request needs confirmation. Keep the counts separate because the reports can overlap. The FCC returns grouped statistics only.

**Inspect coverage.** Summary (operator-only file), 312-form audit (operator-only file), in-app inventory (operator-only file), and earlier review (operator-only file). The directory also lists 108 unavailable actions with separate local search and file buttons. Running form_report.py in the project environment regenerates these reports.

## In-app workflows

- **Search case** searches saved notes, references, metadata and excerpts from the selected case. Use Phone to recognize spelled-out digits in English. Select Publication links to find citations within saved material. Results show normalized context, the matched field and an original-record button. Review and save each page of citations separately. Trash, saved case reviews and other cases are excluded.
- **Public search → Have I Been Pwned** filters the [public incident list](https://haveibeenpwned.com/API/v3) locally using a service name or domain. The list is cached in memory for one hour. There is no personal breach lookup. The source is [Have I Been Pwned](https://haveibeenpwned.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Keep attribution when sharing a summary.
- **Public search → Arquivo.pt** offers a dated timeline for one URL and article lookup by publisher plus keywords. Timeline changes compare archived content digests. Capture timestamps do not prove publication dates.
- **Public search → YouTube channel summary** accepts a known public channel URL ending in /channel/UC… or the channel ID. The feed covers up to 15 recent items.
- **Record checks → Community** takes a CSV or JSON export. Use all, a year, or a month in YYYY-MM format. Activity needs a date, engagement needs numeric counts, and feedback takes a category or a 1–5 rating.
- **Record checks → Vehicle inventory** matches a license plate and optional two-letter state against a local export. **Saved HTML** counts third-party elements and potential tracking pixels statically in a UTF-8 page of up to 2 MiB. Scripts never run.

Private form-by-form coverage (operator-only file) is also downloadable from the directory. Private archive material remains subject to the original license (operator-only file). No commercial use or redistribution of the archive is authorized by the enclosed terms.

## Investigate a source

1. Select a case or create a separate one for each research question. Open Public search, review the provider list and search a public topic. Changing the selection changes where your query goes. Dedicated VIN, crypto, book, video and radio searches work best with only one matching provider selected.
2. Click Review to check the title, publisher and original link. Save a relevant result with attribution and your assessment. Direct Save keeps the provider result without notes. Edit notes allows later corrections. For external searches, record the actual source and passage under Web source. A search URL is not proof of a finding.
3. Select File to inspect a trusted saved page, image, office document or PDF. Only the record, metadata, hashes, extracted references and an excerpt are stored. Keep the original separately. SHA-256 is the main integrity reference. MD5 and SHA-1 are for comparison with legacy records only.
4. Select Search export to examine a UTF-8 CSV with unique headers, or JSON with record arrays. Optional field terms and search terms must occur in the same record. An offline alternative is not a live lookup. Only the reviewed excerpt is saved, along with the export hash and row or JSON path. Check that the excerpt contains only material appropriate for the case.
5. Use the relationship table and graph to follow repeated phones, emails, domains, IPs, URLs and other evidence. Shared context alone cannot establish identity. Review source records before concluding anything. Export JSON for structured evidence or PDF for a readable report. Both cover the entire active case, excluding trash.
6. Broadcasts supports references from the original private archive. Select Play to connect to eligible HLS streams or a YouTube embed. The broadcaster may deny access. Directory links open externally. These entries are not monitored for uptime. Stop closes the player.

## New workflows

- Select **Public search → Wayback** to check a specific published page or choose **Arquivo.pt** for multiple archived versions and screenshot links. Public page searches reject credentials, custom ports, fragments and query strings. A capture date describes the archived copy. Record the publisher's own date separately.
- Search **Microsoft Learn** by topic, or choose **YouTube** for public video metadata, a channel feed, or an archived video page. Use a public video ID or URL for individual videos and the full channel ID for feeds. Some Google services require an API key. The archived page may lack playable video.
- In **Original forms**, choose **Images → Submit All** for a public image URL or **Videos → YouTube Reverse** for thumbnails. Choose each service separately. Opening the service sends it the URL. Map links, property listings and public document searches depend on the destination's current support.
- Select **Utilities → Compare two passages** to compare pasted text or excerpts saved in this case. It calculates the proportion of distinct five-word phrases shared across both inputs and stores sample matches and input hashes. This comparison cannot establish authorship.
- Select **Record checks** to compare an exact value against a UTF-8 file, up to 8 MiB. Use a CSV with unique headings or JSON records for contacts, vehicles and phone files. Header hints appear after selecting a type. For registration dates, import an RDAP JSON response for the supplied entity. For detection totals, use a saved domain verdict with the same domain ID. For IP lists use a CSV with an ip or network column. For saved redirects use short_url and destination columns. Only the destination hostnames are shown.
- Public catalog searches use external providers. Results, transcripts and screenshots can be incomplete or unavailable. PullPush topic requests have a 20-second network timeout. When a request fails, the results panel offers manual Reddit search. Historical index entries must be verified at the original source.

## Telephone workflow



Use Phone to see plan metadata and matches in the current case. For authorized US numbers, click **Check FCC reports** and confirm. Fieldbook sends the number to the [FCC unwanted calls dataset](https://opendata.fcc.gov/Consumer/Consumer-Complaints-Data-Unwanted-Calls/vakf-fz8e) and returns aggregate complaint counts by type and date range. Review the preview and save it to include the response in the case. A report can involve spoofing. A missing report is inconclusive. Carrier allocation may be historical. The result cannot verify the active subscriber, exact location or an account on a third-party site. For an offline comparison, choose Match in my CSV or JSON, then supply your authorized export. International prefixes are preferred. National numbers in pasted material and exports default to Pakistan. Save your original phone findings before switching tools if you need to preserve them. Investigator assessments are manual.

**Check complaints** compares one number to the supplied data, including [FTC complaint files](https://www.ftc.gov/policy-notices/open-government/data-sets/do-not-call-data). The optional [FTC API](https://www.ftc.gov/developer/api/v0/endpoints/do-not-call-dnc-reported-calls-data-api) check fetches a sample of up to 50 recent reports across all numbers. The number stays local in both workflows. An absent match is inconclusive, and a report can involve spoofed caller ID.

**Analyze call history** accepts a phone or number field, date, direction and duration in seconds or HH:MM:SS. Set the two-letter region for national numbers. Use **Search contacts** for exact phone matching in a directory export. Before saving, review the displayed metadata and JSON, which may include contact labels and matching row positions. The dated activity view covers at most the last 90 distinct dates. The original file is not stored in the case.

## Optional providers

Optional credentials are read from the server process environment only. Restart after changing credentials. Keep them outside the working tree. Never enter an API token into an evidence field.

- TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN enable [Twilio line type intelligence](https://www.twilio.com/docs/lookup/v2-api/line-type-intelligence).
- TELNYX_ENTERPRISE_ID and TELNYX_API_KEY enable [Telnyx number reputation](https://developers.telnyx.com/docs/branded-calling/number-reputation/phone-numbers) for a US local number already enrolled in the approved enterprise. The adapter does not enroll numbers. An uncached lookup may be billable.

- MOZ_ACCESS_ID and MOZ_SECRET_KEY enable single-page [Moz URL metrics](https://moz.com/help/links-api/making-calls/url-metrics).
- SPYFU_API_KEY enables [SpyFu domain performance estimates](https://developer.spyfu.com/reference/domainstatsapi_getlatestdomainstats_get). SHAREDCOUNT_KEY enables [SharedCount engagement metrics](https://www.sharedcount.com/api-docs/getting-started). Confirm the request before these provider quotas are used. Live credentials and entitlements have not been verified.
- FTC_API_KEY enables the limited FTC sample. Confirm before making the request.
- YOUTUBE_API_KEY enables [public comment search](https://developers.google.com/youtube/v3/docs/commentThreads/list) and [region metadata](https://developers.google.com/youtube/v3/docs/videos). Selecting these sources uses your API quota.

The [example environment file](phase1/.env.example) is documentation. Legacy keys in its first section do not activate integrations. The server reads its process environment at runtime. Credentialed services were tested with simulated responses only. No credential or breach lookups, account enumeration, automated reverse-person scraping, bypasses or offensive reconnaissance are included. Phunter, SearchPhone and X-osint are still reference projects. This is not a full merger of their source code.

## Backups and recovery

Case history lists the latest 100 events for the current case and lets you restore trashed records. Trash is retained in the database and snapshots. This is a local operation history, not a tamper-proof record. Back up all cases creates a verified snapshot inside .fieldbook-backups. For the standard database the first launch of a UTC day also takes a snapshot before opening an existing database. There is no scheduled backup while the app stays running. Check disk usage and manage retention.

Backups use Windows DPAPI and normally require the original user and machine. See [Microsoft's DPAPI notes](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata). The live SQLite database, JSON, PDF and CSV files are not encrypted by Fieldbook. Protect the project folder, Windows account and exports. Test recovery before relying on backups. The restore command below creates a new plain SQLite file and refuses to overwrite anything.

~~~powershell
$backup = Get-ChildItem .fieldbook-backups -Filter '*.dpapi' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe snapshots.py $backup.FullName recovered.sqlite3
~~~

To inspect a recovered copy, start a separate instance in a separate terminal with FIELDBOOK_DB set to recovered.sqlite3 and FIELDBOOK_PORT set to an unused port. Run the access helper with that port. Keep the original database intact. To stop the standard server use Stop-Fieldbook.cmd after saving previews and waiting for jobs to finish.

## Deployment limits and checks

Single-user Windows only. Do not publish this service or expose it through a tunnel. The Windows account is the trust boundary. Pairing protects the web API but does not protect against processes running under the same account. The worker subprocess has parsing and time limits, not an OS sandbox. Only open trusted files. Upload limit 10 MiB. Export search accepts 4 MiB and up to 25,000 rows. File text analysis scans bounded extracts of up to 80,000 characters and eight PDF pages. There is no OCR. Case views load the active case into memory. There is no enterprise identity provider, multi-user access model, encrypted live datastore, automatic off-machine backup or production load certification.

The current server uses web/studio.html, web/studio.js, web/research.js and web/tools.js. Older root studio and desk files are not the active UI. Current verification commands from the workspace follow. The Edge suite needs Playwright on NODE_PATH, a free port 8877 and internet for the sample Crossref request. The public provider smoke check uses example queries. Neither test submits paid requests.

~~~powershell
.\.venv\Scripts\python.exe -m unittest test_integration
.\workers\.venv\Scripts\python.exe -m unittest workers.test_workers
node studio-test.cjs
node zip-test.cjs --live
node verify-465.cjs
.\.venv\Scripts\python.exe review_465.py
.\.venv\Scripts\python.exe test_public.py
~~~
