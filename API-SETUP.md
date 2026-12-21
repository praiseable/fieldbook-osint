# Research Library | Free API setup on Windows

> This guide includes operator-only workflows. Read the [standalone setup](README.md) first. The developer checkout ships without the original archive or any account secrets.

The [Research Library](Start-Research-Library.cmd) opens in the Research desk and shares its active case. The [monitor](Start-Monitor.cmd) keeps its own layout. The original Start-Tools shortcut and old links still work. Opening index.html directly from disk shows a historical offline inventory.

## Direct paste windows

Use [SerpApi](Save-SerpApi-Key.cmd), [YouTube](Save-YouTube-Key.cmd) or [CourtListener](Save-CourtListener-Token.cmd) for a masked entry window. Copy the current credential for the named service, click **Paste**, then **Verify and save**. SerpApi checks free quota. For YouTube and CourtListener the button runs one search for climate before saving. A successful save replaces the local credential for that provider only. The numbered setup below remains available.

## First three accounts

1. Run [Configure-Free-APIs.cmd](Configure-Free-APIs.cmd) in your OSINT folder. Choose a provider number. Its menu opens registration with **1**, the credential page or instructions with **2**, and hidden entry with **3**. Only paste a credential at a **hidden** prompt. Use Enter on a blank field to cancel.
2. Choose provider **1** for [SerpApi signup](https://serpapi.com/users/sign_up). Complete verification and select the [$0 Free plan](https://serpapi.com/pricing), currently 250 searches per month and 50 per hour. Copy your [private API key](https://serpapi.com/manage-api-key). Select **3** and paste it into `SERPAPI_KEY`. Press Enter. Choose **y** to verify the [account plan and quota](https://serpapi.com/account-api) and run one public search for climate. If the free plan cannot be confirmed, the wizard skips the search.
3. Press Enter at the provider menu to return to the list. Choose provider **2**. In [Google Cloud](https://console.cloud.google.com/apis/library/youtube.googleapis.com) select or create a project and enable YouTube Data API v3. Go to [Credentials](https://console.cloud.google.com/apis/credentials), choose **Create credentials → API key**. Restrict the key to YouTube Data API v3 and save. Enter `YOUTUBE_API_KEY` in menu **3**. [Google's default quota](https://developers.google.com/youtube/v3/determine_quota_cost) includes 100 search.list calls a day. Use a separate restricted key for this laptop. Skip billing prompts.
4. Choose provider **3**. Create or sign into a [CourtListener account](https://www.courtlistener.com/), open [My API token](https://www.courtlistener.com/profile/api-token/), check RECAP access and enter `COURTLISTENER_TOKEN`. The [standard authenticated limits](https://www.courtlistener.com/help/api/rest/) include 5 requests per minute, 50 per hour and 125 per day. Access can depend on membership.
5. After a save, reload the desk. Open **Research Library → In-app providers**. Select **Search Engines** for Search 2, **Videos** for Videos 19, or **Business** for Business 3. Choose **Provider → Fill public example → Search selected sources**. Confirm only if you want to spend quota on another request. Review the source link and retrieval time before saving to a case.

A configured key activates matching forms. A successful test covers one form and one sample. It does not establish that every engine on the account works. The wizard never writes sample results to case evidence. Confirmations in the desk can use paid quota if a provider account is upgraded. Check provider limits before testing.

## Account map for all 64 forms

| Menu | Provider | Forms | Availability and next step |
|---|---|---:|---|
| 1 | SerpApi | 25 | Use the free plan above. Individual engine coverage varies. |
| 2 | YouTube Data API v3 | 1 | Public video search with the default allocation. |
| 3 | CourtListener | 2 | Check standard account RECAP access. |
| 4 | [MuckRock](https://help.muckrock.com/API-19ef8892696381e88627c50e4ee90ed4) | 2 | [Sign in](https://accounts.muckrock.com/) and follow the API v2 authentication guide. Enter a current bearer access token under `MUCKROCK_API_KEY`. Never enter a password or refresh token. No filing requests are made. |
| 5 | [CORE](https://core.ac.uk/services/api/register) | 1 | Request access for the actual use case. Verify no-cost eligibility before entering `CORE_API_KEY`. The laptop could not reach the endpoint during the check. |
| 6 | [OpenCorporates](https://api.opencorporates.com/documentation/API-Reference) | 1 | The open-data license terms apply to the resulting data. Open-source code alone does not establish eligibility. Only enter `OPENCORPORATES_API_TOKEN` for an authorized project. Keep cases private. |
| 7 | [Reddit](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy) | 7 | Request approval for the actual use. If approved, use the developer username, client ID and secret. Exclude identity matching and profiling from this source. |
| 8 | [TikTok Research](https://developers.tiktok.com/products/research-api/) | 4 | Verify institutional and geographic eligibility, then apply. Use the approved research client key and secret. Results can be delayed. |
| 9 | [Instagram hashtag search](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/hashtag-search) | 1 | Use an eligible professional account, approved app permissions, numeric IG user ID and hashtag token. General Instagram and Facebook monitoring have separate settings. |
| 10 | [eBay Browse](https://developer.ebay.com/api-docs/buy/static/buy-requirements.html) | 1 | Check production terms and approval. Use a production application access token, renewing it when it expires. |
| 11 | [Google Custom Search](https://developers.google.com/custom-search/v1/overview) | 10 | Existing customers only until January 1, 2027. Use the eligible key and search engine ID. Separate file extensions can each consume quota. |
| 12 | [Brave Search](https://api-dashboard.search.brave.com/documentation/resources/help-feedback) | 1 | $5 in monthly credits requires card setup. Deferred. |
| 13 | [Blockchair](https://blockchair.com/api) | 6 | Anonymous test returned HTTP 430. A suitable plan or approved allocation is unverified. Deferred. |
| 14 | [X](https://docs.x.com/x-api/getting-started/pricing) | 2 | Pay per use. Deferred. |

## Checking and removing settings

- In the provider menu choose **4** to retry one public sample or **5** to forget saved settings. The monitor shares its social credentials with the library. Removal affects both.
- The wizard uses Windows user protection (DPAPI) in local `.fieldbook-*.dpapi` files. A process running as the same Windows user can read them. Keep the Windows account private. Existing environment values take priority and may require a service restart after changes.
- **401** usually means missing or expired access. **403** can mean missing permission or a plan restriction. **429** means wait for the provider's limit to reset. A timeout, empty response, or a saved credential alone never counts as a verified live result.
- The private audit (operator-only file) maps each form to its provider and setting names. To see current status without contacting providers, run the following from this folder.

```powershell
.\.venv\Scripts\python.exe provider_setup.py --status
.\.venv\Scripts\python.exe provider_setup.py --audit
```

## Sharing code and interpreting results

Keep the supplied archive and its contents private. The supplied license (operator-only file) specifies non-distribution and non-commercial use. Exclude generated inventories, local configuration, accounts, screenshots, backups, exports and case databases when preparing a public release. Review the rights to every included asset separately. This setup does not publish anything.

Preserve citations and retrieval times. Shared names and handles can suggest a research lead but cannot establish that two people are the same person. The monitor's existing English headline sentiment rules can miss negation, sarcasm and other languages. Treat those labels as signals for review.
