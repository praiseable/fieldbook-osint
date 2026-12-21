"""Reviewed form adapters. All destinations are constants, never imported fragments."""
from urllib.parse import quote

# Public catalogs and topic search pages. One user click per destination.
TOPICS={
 "Search":{14:"baresearch.org/?q="},
 "Communities":{
  26:"archive.4plebs.org/_/search/text/{q}/order/asc/",
  38:"www.meetup.com/find/?source=EVENTS&keywords=",
  55:"disboard.org/search?keyword=",56:"discord.me/servers?search=",
  57:"discordservers.com/search/",58:"discordbee.com/servers?q=",
  62:"app.parler.com/hashtag/",64:"gab.com/groups/",65:"gab.com/search/statuses?q=",
  66:"gab.com/search/statuses?q=%23",76:"www.telegram-group.com/en?s=",
  77:"telegramchannels.me/search?type=all&search=",78:"telemetr.io/en/channels?channel="},
 "Images":{13:"x.com/search?f=media&q=",14:"www.facebook.com/search/photos/?q="},
 "Business":{2:"search.uscourts.gov/search?affiliate=uscourts_pacer&locale=en&query=",
   5:"www.judyrecords.com/getSearchResults/?search=",8:"trellis.law/rulings/",
   10:"www.aihitdata.com/search/companies?t=",24:"www.aihitdata.com/search/companies?c="},
 "Documents":{24:"www.powershow.com/search/presentations/ppt/"},
 "Address":{3:"www.zillow.com/homes/{q}_rb/",5:"www.google.com/search?q="},
 "Facebook":{36:"www.facebook.com/search/top/?q=",37:"www.facebook.com/search/posts/?q=",
    39:"www.facebook.com/search/photos/?q=",40:"www.facebook.com/search/videos/?q=",
    41:"www.facebook.com/marketplace/search/?query=",42:"www.facebook.com/search/pages/?q=",
    43:"www.facebook.com/search/places/?q=",44:"www.facebook.com/search/groups/?q=",46:"www.facebook.com/search/events/?q="},
 "LinkedIn":{7:"www.linkedin.com/search/results/groups/?keywords="},
 "Instagram":{17:"www.instagram.com/explore/search/keyword/?q="},
 "Domain":{57:"www.similarweb.com/website/{q}/",74:"www.mywot.com/scorecard/"}
}
for _a,_b in [(16,2),(19,5),(22,8)]:TOPICS["Business"][_a]=TOPICS["Business"][_b]
SITES={
 "Business":{4:"unicourt.com",18:"unicourt.com"},
 "Documents":{12:"docs.google.com",13:"drive.google.com",22:"prezi.com",25:"slidebean.com"},
 "Communities":{23:"news.ycombinator.com",27:"4chan.org",33:"tiktok.com",39:"meetup.com/discussions",
                40:"meetup.com",53:"pinterest.com",59:"discord.com"},
 "Images":{15:"instagram.com",16:"linkedin.com"},
}
FORMATS=("pdf","doc docx","xls xlsx csv","ppt pptx key","txt rtf xml","odt ods odp","zip rar 7z",
         "jpg jpeg png","mpg mpeg mp4","mp3 wav flac")
IMAGES=("Google Images","Google Lens","Bing","TinEye","Yandex")
SHARED={"Telephone":"phone","Email":"email","IP":"ip","Domain":"domain","Name":"name",
        "Username":"username","Address":"address","Location":"maps","Currencies":"btc"}

def expand(page,i,label,route):
    if page=="Domain" and i==58:
        return route("Requires credentials","search","Moz","Request page and domain authority metrics for a publication from the Moz Links API.")
    if page=="Domain" and i==70:
        return route("Offline alternative","signals","privacy","Inspect a saved page for third-party embeds and possible tracking pixels. No scripts are run.")
    if page=="Domain" and i==60:
        return route("Requires credentials","search","SharedCount","Request public URL engagement totals from SharedCount with a configured key.")
    if page=="Domain" and i==59:
        return route("Requires credentials","search","SpyFu","Request US search marketing estimates from SpyFu with a configured key.")
    if page=="Domain" and i==23:
        return route("Public alternative","search","Timeline","Compare dated captures and content changes for a single published page in Arquivo.pt.")
    if page=="Domain" and i==30:
        return route("Public alternative","search","Publisher","Search archived public articles by publisher and topic in Arquivo.pt.")
    if page=="Domain" and i in (49,62):
        return route("Offline alternative","evidence","citations","Find references to a publication in this case and see which records cite it. No web-wide backlink index.")
    if page=="Breaches" and i in (1,8,11,12,13,14) or page=="Domain" and i in (76,77,78):
        return route("Public alternative","search","Incidents","Search public service incident disclosures from Have I Been Pwned. This cannot check individual accounts.")
    if page=="Videos" and i in (30,31):
        return route("Public alternative","search","ChannelSummary" if i==30 else "Channel","Review a known public YouTube channel by UC ID. No username discovery.")
    if page=="Vehicle" and i in (1,2,3,4):
        return route("Offline alternative","signals","plate","Match plate and state together in your vehicle inventory. Return vehicle details only.")
    if page=="Telephone" and i in (3,6,23):
        return route("Public alternative","phone","FCC","Review aggregate US caller ID reports from the FCC after confirmation. Local file checks remain available.")
    if page=="Telephone" and i==31:
        return route("Offline alternative","evidence","phone","Find a number in case evidence across international, national and spelled digit formats.")
    if page=="Communities" and i in (4,34,35,36,45):
        task={4:"posts",34:"activity",35:"engagement",36:"media",45:"feedback"}[i]
        return route("Offline alternative","signals",task,"Summarize "+task+" in your own activity export, without collecting profiles.")
    if label in {"Populate","Populate All","Submit All"}:
        if page=="Images" and i==8:
            return route("Shared input","reverse","all","Prepare image links for five services. Select each destination yourself.")
        return route("Shared input","bundle",SHARED.get(page,"topic"),
                     "Reuse one input with the available tools on this page. Review each destination before sending.")
    if page=="Location" and 3<=i<=32:
        return route("External","maps",str(i),"Prepare a coordinate link for "+label+". Imagery and headings depend on coverage.")
    if page=="Domain" and i in (2,9,11,15,16,17,18,19,20,21) or page=="API" and i in (17,18):
        return route("Offline alternative","signals","registration","Extract dates for this name from a saved RDAP response. No live registry or registrant search.")
    if page=="Domain" and i==63:
        return route("Offline alternative","utility","compare","Compare two passages or saved excerpts locally. No web-wide plagiarism search.")
    if page=="Domain" and i==65:
        return route("Offline alternative","signals","verdict","Review detection totals from your saved VirusTotal domain report.")
    if page=="Domain" and i in (80,81,82):
        return route("Offline alternative","signals","redirect","Find destination hosts in a saved redirect log. Neither URL is opened.")
    if page=="IP" and i==5:
        return route("Offline alternative","signals","network","Read registration dates for a supplied IP from your RDAP report.")
    if page=="IP" and i in (3,8,10,15):
        return route("Offline alternative","signals","country","Compare one IP with your local country dataset. No precise location.")
    if page=="IP" and i in (12,13):
        return route("Offline alternative","signals","blocklist","Check one IP against a local blocklist by address or network.")
    if page=="Address" and i==2:
        return route("External","topic","","Find a place or address on Google Maps.","https://www.google.com/maps/search/?api=1&query=")
    if page=="Documents" and 2<=i<=11:
        types=FORMATS[i-2]
        return route("External","format",types,"Search published material by file type · "+types.upper())
    if page=="Documents" and i==15:return route("Provider","search","Learn","Search Microsoft Learn documentation.")
    if page=="Domain" and i==24:
        return route("Public alternative","search","Arquivo","Review archived versions of the supplied page only.")
    if page=="Search" and i==19 or page=="Domain" and i==22:
        return route("Provider","search","Wayback","Find a capture of one public page by URL and optional date.")
    if page=="Domain" and i==28:
        return route("Provider","search","Arquivo","Search available snapshots of one published page and open archived screenshots.")
    if page=="Domain" and 31<=i<=37:
        return route("Public alternative","search","Arquivo","Historical screenshots from Arquivo.pt where available. No live screenshot submission.")
    if page=="Domain" and i in {25,27}:
        return route("External","history",str(i),"Look up an existing archive entry for a public page URL.")
    if page=="Domain" and i in {26,29}:
        return route("Public alternative","search","Wayback","Nearest available capture. This does not establish the original publication date.")
    if page=="Domain" and i==61 or page=="Communities" and i in {13,14}:
        return route("External","topic","","Reddit posts linking to a publication domain.",
                     "https://www.reddit.com/search/?q="+("url" if i==14 else "site")+"%3A")
    if page=="Images" and i in (1,2,3,4,5,7) or page=="Communities" and i==17:
        name=("Reddit" if page=="Communities" else "Repost Sleuth" if i==7 else IMAGES[i-1])
        return route("External","reverse",name,"Look up a public image URL using "+name+". Remote services may ask for an upload.")
    if page=="Videos":
        if i in (7,8,9,10,27,29):
            name={7:"Google Lens",8:"Bing",9:"Yandex",10:"TinEye",27:"all",29:"all"}[i]
            return route("External","reverse",name,"Search a public "+("image URL" if i==29 else "YouTube thumbnail")+" on "+("multiple services" if name=="all" else name)+".")
        if i==15:return route("Provider","search","VideoArchive","Nearest archived YouTube page for a video ID or URL.")
        if i==23:return route("External","topic","","View public videos for a hashtag.","https://www.tiktok.com/tag/")
        if i in (24,25):return route("External","topic","","Search this film collection.","https://archive.org/details/"+("movies" if i==24 else "opensource_movies")+"?tab=collection&query=")
        if i==32:return route("Provider","search","Channel","Recent public videos from the channel feed by channel ID.")
        if i==28:return route("External","reverse","Vimeo","Use a public image to find visually related material on Vimeo.")
        if i in (11,12,33):
            return route("Requires credentials","search","Comments" if i==33 else "Regions",
                         "YouTube Data API · "+("search public video comments" if i==33 else "review regional availability")+". Requires YOUTUBE_API_KEY.")
    if page=="Telephone" and i==33:
        return route("Offline alternative","signals","calls","Analyze your own call history by date, direction and duration.")
    if page=="Documents" and i==27:return route("Public alternative","search","Books","Search the Open Library catalog by title. No file hosting.")
    if page=="Communities" and i in (24,25):
        return route("Public alternative","topic","","Search a public discussion archive over HTTPS.","https://archive.4plebs.org/_/search/text/{q}/order/asc/")
    if page=="Communities" and i in (9,10,11,12):
        name=["OldComments","NewComments","OldPosts","NewPosts"][i-9]
        return route("Provider","search",name,"PullPush · public "+("comments" if i<11 else "posts")+" by topic, "+("oldest" if i%2 else "newest")+" first. Availability varies.")
    if page=="Vehicle" and i in (9,11):
        return route("Public alternative","search","Vehicle","NHTSA VIN specifications only. No owner or history report.")
    if page=="Currencies":
        if i==8:return route("Provider","search","FirstSeen","First recorded Bitcoin activity. Wallet creation date is unknown.")
        if i in (9,10,11,12,13,26):
            ledger={9:"www.blockchain.com/explorer/addresses/btc/",10:"www.chainabuse.com/address/",
                    11:"bitcoinwhoswho.com/address/",12:"oxt.me/address/",13:"www.walletexplorer.com/address/",
                    26:"scamsearch.io/search_report?searchoption=all&search="}[i]
            return route("External","ledger","","Review the public address page at "+ledger.split("/")[0]+". Third-party reports are unverified.","https://"+ledger)
    site=SITES.get(page,{}).get(i)
    if site:
        base="https://www.google.com/search?"+("tbm=isch&" if page=="Images" else "")+"q="
        return route("External","topic","","Search published "+("images" if page=="Images" else "material")+" on "+site+".",base+quote("site:"+site+" "))
    path=TOPICS.get(page,{}).get(i)
    if path:
        domain=path.split("/")[0]
        return route("External","topic","","Open "+domain+" · "+("public business or case search" if page=="Business" else "public lookup")+". Availability varies.","https://"+path)
    return None

def reason(page,i,label):
    if page=="Breaches" or label in {"Dehashed","Dehashed Emails","Spycloud","Cybernews","CyberNews","HudsonRock","PSBDMP","IntelX","IntelligenceX","Breach Directory"}:
        if page=="Breaches" and 25<=i<=29:return "Hash reversal is excluded. Use Utilities to compute integrity digests locally."
        if page=="Breaches" and 30<=i<=33:return "Direct access to external Elasticsearch indices is excluded."
        return "No retrieval of breach records, credentials or leaked personal data."
    if page in ("IP","Domain","API"):
        if label in {"Bit.ly","Tiny.cc","Any"}:return "Arbitrary link expansion could contact untrusted destinations. Only static URL inspection is supported."
        if page=="API" and i<=11:return "Third-party identity enrichment is excluded. Archive credentials are never reused."
        if page=="Domain" and 31<=i<=37:return "No remote screenshot submission. Review a saved page through File."
        if page=="IP" and i in (3,8,10,15):return "No live IP geolocation provider. Entities classifies supplied addresses locally."
        if page=="Domain" and i in (58,59,60,62,63):return "No verified analytics or content-comparison integration for this service."
        return "No live infrastructure reconnaissance or target correlation. Use Entities for local validation."
    if page in ("Name","Address","Telephone","Vehicle","Business"):
        return "No reverse identity, private records or owner search. Use an authorized export for local matching."
    if page=="Documents":return "No exposed storage, leak index or private document search."
    if page=="Search":return "No hidden-service, exposed index or FTP discovery."
    if page=="Images" and i==6:return "No biometric identification. Use a public image to research its publication history."
    if page=="Videos" and i in (1,14):return "No restriction bypass or third-party download service."
    if page=="Currencies":return "No verified wallet attribution or third-party fraud reporting connector."
    if page=="Communities" and i in (73,74):return "The public Telegram preview timed out from this laptop. No live result verified."
    if page=="Communities" and i==54:return "Only a published, public community invite can be previewed."
    return "No account discovery or profile tracking. Review an authorized export locally."
