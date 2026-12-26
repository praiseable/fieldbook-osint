"""Conditional original-provider searches. Links stay available until approved credentials exist."""
from functools import partial
from fieldbook.accounts import provider_keys
import re
from urllib.parse import urlsplit

from fieldbook.providers.zip_providers import words, public_link
from fieldbook.providers.publication_reader import excerpt
from fieldbook.cases.references import bitcoin_address

FORMS = {}
CARDS = {}
REQUESTS = {}
NEEDS = {}
SOCIAL = {}
ERRORS = {
    "zip_access":"This provider needs credentials. Restore the connection and reload the directory.",
    "zip_quota":"Provider access, quota or response could not be verified. No credentials were saved with this result."
}


def register(forms, key, service, credential, handler, hint="Public topic", sample="climate"):
    for pair in forms:
        if pair in FORMS:
            raise RuntimeError("Duplicate authorized form")
        FORMS[pair] = key
    REQUESTS[key] = handler
    if credential.startswith("social:"):
        SOCIAL[key]=credential.split(":")[1]
    else:
        NEEDS[key]=credential
    CARDS[key]=(service,hint,sample,"Use "+service+" for this form. Approved API access and quota are required.")


def ready():
    from fieldbook.monitoring import social
    values={k:v for group in provider_keys.GROUPS for k,v in provider_keys.read_group(group).items()}
    enabled={k for k,v in NEEDS.items() if all(values[field] for field in v.split(", "))}
    for network in set(SOCIAL.values()):
        if all(social.credentials(network).values()):
            enabled.update(k for k,n in SOCIAL.items() if n==network)
    return enabled


def requirements(key):
    if key in NEEDS:
        return NEEDS[key]
    from fieldbook.monitoring import social
    return ", ".join(social.CONNECTIONS[SOCIAL[key]][3])


def catalog(base, verified=None):
    enabled=ready()
    if not base["forms"] and not base["pages"]:
        from fieldbook.library.portable_catalog import build
        return build(enabled, verified)
    forms=[]
    for item in base["forms"]:
        k=FORMS.get((item["page"],item["number"]))
        if k in enabled and item["status"]=="External":
            item=dict(item,mode="search",option=k,inside=True,status="Provider",
                      description=CARDS[k][3]+" Credentials present. Confirm a search to test access.",needed_key=requirements(k),url="")
        elif k and item["status"]=="External":
            item=dict(item,needed_key=requirements(k),
                      description=item["description"]+" In-app access via "+CARDS[k][0]+
                      ". Run tools/windows/Configure-Free-APIs.cmd to review access and set "+requirements(k)+".")
        forms.append(item)
    return dict(base,forms=forms)


def run(key,query):
    if key in SOCIAL:
        from fieldbook.monitoring import social
        cfg=social.credentials(SOCIAL[key])
        if not all(cfg.values()):
            raise ValueError("zip_access")
    else:
        fields=NEEDS[key].split(", ")
        record=provider_keys.read_group(provider_keys.OWNER[fields[0]])
        values=[record[field] for field in fields]
        cfg=values[0] if len(values)==1 else values
        if not all(values):
            raise ValueError("zip_access")
    try:
        results=REQUESTS[key](query,cfg)
        for index,record in enumerate(results):
            if index>=15:
                break
            if public_link(record.get("url")) and record.get("title"):
                yield record
    except ValueError as e:
        if str(e) in {"zip_topic","zip_coords","btc","zip_response"}:
            raise
        raise ValueError("zip_quota") from None
    except (KeyError,TypeError,AttributeError):
        raise ValueError("zip_quota") from None


def serp(engine,site,q,secret):
    from fieldbook.providers.sources import fetch,row
    term=words(q)
    field={"yahoo":"p","yandex":"text","yandex_images":"text"}.get(engine,"q")
    params={"engine":engine,field:("site:"+site+" " if site else "")+term,"api_key":secret}
    if engine=="google_date":
        params.update(engine="google",tbs="cdr:1,cd_min:1/1/0,sbd:1")
    if engine in ("google","google_images","google_videos"):
        params["safe"]="active"
    data=fetch("https://serpapi.com/search.json",params,timeout=20)
    if data.get("error"):
        raise ValueError("zip_quota")
    result_key={"google_images":"images_results","yandex_images":"images_results","google_videos":"video_results"}.get(engine,"organic_results")
    if result_key not in data and data.get("search_information",{}).get("total_results")!=0:
        raise ValueError("zip_response")
    for item in data.get(result_key,[])[:12]:
        url=public_link(item.get("link")) or public_link(item.get("original"))
        if not url or not item.get("title"):
            continue
        if site:
            host,_,path=site.partition("/")
            parsed=urlsplit(url)
            if parsed.hostname!=host and not parsed.hostname.endswith("."+host):
                continue
            if path and "/"+path not in parsed.path:
                continue
        yield row(excerpt(item["title"]),url,excerpt(item.get("snippet")),item.get("date"),"via SerpApi")


for _page,_n,_name,_engine in [
    ("Search",2,"Google","google"),("Search",3,"GoogleDate","google_date"),
    ("Search",7,"GoogleScholar","google_scholar"),("Search",11,"Yahoo","yahoo"),
    ("Search",12,"Yandex","yandex"),("Search",13,"Baidu","baidu"),
    ("Search",15,"DuckDuckGo","duckduckgo"),("Images",10,"GoogleImages","google_images"),
    ("Images",12,"YandexImages","yandex_images"),("Videos",16,"GoogleVideos","google_videos")]:
    register([(_page,_n)],"Via"+_name,_name+" via SerpApi","SERPAPI_KEY",partial(serp,_engine,""))

# Only explicit public publishers from the HTML. No arbitrary site targeting or exposed-storage searches.
for _page,_n,_site in [
    ("Communities",23,"news.ycombinator.com"),("Communities",27,"4chan.org"),
    ("Communities",33,"tiktok.com"),("Communities",39,"meetup.com/discussions"),
    ("Communities",40,"meetup.com"),("Communities",53,"pinterest.com"),
    ("Communities",59,"discord.com"),("Business",4,"unicourt.com"),("Business",18,"unicourt.com"),
    ("Documents",21,"slideshare.net"),("Documents",22,"prezi.com"),("Documents",25,"slidebean.com"),
    ("Images",15,"instagram.com"),("Images",16,"linkedin.com"),("Instagram",17,"instagram.com")]:
    register([(_page,_n)],"Public"+_page+str(_n),"Google · "+_site+" via SerpApi","SERPAPI_KEY",
             partial(serp,"google_images" if _page=="Images" else "google",_site))


def youtube(query,token):
    from fieldbook.providers.sources import row,fetch
    response=fetch("https://www.googleapis.com/youtube/v3/search",
                   dict(part="snippet",q=words(query),type="video",safeSearch="strict",maxResults=10),
                   api_header=("X-Goog-Api-Key",token),timeout=15)
    for item in response["items"]:
        vid=item["id"]["videoId"]
        snip=item["snippet"]
        if re.fullmatch(r"[\w-]{11}",vid):
            yield row(excerpt(snip["title"]),"https://www.youtube.com/watch?v="+vid,
                      snip.get("channelTitle"),snip.get("publishedAt"),excerpt(snip.get("description")))


def brave(query,token):
    from fieldbook.providers.sources import row,fetch
    response=fetch("https://api.search.brave.com/res/v1/web/search",{"q":words(query),"count":10,"safesearch":"strict"},
                   api_header=("X-Subscription-Token",token),timeout=15)
    for entry in response["web"]["results"]:
        yield row(excerpt(entry["title"]),entry["url"],excerpt(entry.get("description")))


def corporate(query,token):
    from fieldbook.providers.sources import row,fetch
    obj=fetch("https://api.opencorporates.com/v0.4/companies/search",
              {"q":words(query),"per_page":10,"api_token":token},timeout=15)
    for entry in obj["results"]["companies"]:
        firm=entry["company"]
        yield row(firm["name"],firm["opencorporates_url"],firm.get("jurisdiction_code"),
                  firm.get("company_number"),firm.get("current_status"))


def court(query,token):
    from fieldbook.providers.sources import row,fetch
    obj=fetch("https://www.courtlistener.com/api/rest/v4/search/",{"type":"r","q":words(query)},
              api_header=("Authorization","Token "+token),timeout=15)
    for entry in obj["results"]:
        path=entry.get("absolute_url","")
        if not re.fullmatch(r"/docket/[\w./-]+",path) and str(entry.get("docket_id","")).isdigit():
            path="/docket/"+str(entry["docket_id"])+"/"
        if re.fullmatch(r"/docket/[\w./-]+",path):
            yield row(entry.get("caseName"),"https://www.courtlistener.com"+path,
                      entry.get("docketNumber"),entry.get("court"),entry.get("dateFiled"))


def research(query,token):
    from fieldbook.providers.sources import row,fetch
    obj=fetch("https://api.core.ac.uk/v3/search/works",{"q":words(query),"limit":10},bearer=token,timeout=18)
    for item in obj["results"]:
        if str(item.get("id","")).isdigit():
            yield row(excerpt(item["title"]),"https://core.ac.uk/works/"+str(item["id"])+"/",
                      item.get("yearPublished"),excerpt(item.get("abstract")))


def muckrock(query,token):
    from fieldbook.providers.sources import row,fetch
    obj=fetch("https://www.muckrock.com/api_v2/requests/",{"search":words(query)},
              bearer=token,timeout=15)
    for item in obj["results"]:
        path=item.get("absolute_url") or item.get("canonical_url") or ""
        if path.startswith("/foi/"):
            path="https://www.muckrock.com"+path
        if not path and str(item.get("id","")).isdigit():
            path="https://www.muckrock.com/api_v2/requests/"+str(item["id"])+"/"
        if path.startswith("https://www.muckrock.com/"):
            yield row(excerpt(item["title"]),path,item.get("status"),item.get("date_submitted"))


def ebay(query,token):
    from fieldbook.providers.sources import row,fetch
    obj=fetch("https://api.ebay.com/buy/browse/v1/item_summary/search",{"q":words(query),"limit":10},
              bearer=token,timeout=15)
    for item in obj.get("itemSummaries",[]):
        yield row(excerpt(item["title"]),item["itemWebUrl"],item.get("condition"),
                  item["price"]["value"],item["price"]["currency"])


def blockchair(chain,query,token):
    from fieldbook.providers.sources import row,fetch
    if chain=="bitcoin":
        bitcoin_address(query)
    elif chain=="ethereum":
        if not re.fullmatch(r"0x[0-9a-fA-F]{40}",query):
            raise ValueError("zip_response")
    elif not re.fullmatch(r"[A-Za-z0-9]{25,90}",query):
        raise ValueError("zip_response")
    response=fetch("https://api.blockchair.com/"+chain+"/dashboards/address/"+query,
                   {"key":token,"limit":1},timeout=16)
    data=response["data"]
    address=next((v["address"] for k,v in data.items() if k==query or chain=="ethereum" and k.lower()==query.lower()),None)
    if address is None:
        raise ValueError("zip_response")
    n=int(address["transaction_count"])
    balance=int(address["balance"])
    if min(n,balance)<0:
        raise ValueError("zip_response")
    yield row("Blockchair · "+chain,"https://blockchair.com/"+chain+"/address/"+query,
              f"{n} transactions",f"{balance} smallest units")


register([("Search",18)],"BraveSearch","Brave Search","BRAVE_SEARCH_API_KEY",brave)
register([("Videos",19)],"YouTubeResults","YouTube Data API","YOUTUBE_API_KEY",youtube)
register([("Business",23)],"CompaniesOC","OpenCorporates","OPENCORPORATES_API_TOKEN",corporate,"Company","Microsoft")
register([("Business",3),("Business",17)],"RecapCases","CourtListener RECAP","COURTLISTENER_TOKEN",court,"Public case title")
register([("Business",7),("Business",21)],"MuckrockFOIA","MuckRock FOIA","MUCKROCK_API_KEY",muckrock)
register([("Documents",19)],"CoreWorks","CORE","CORE_API_KEY",research)
register([("Communities",41)],"EbayListings","eBay Browse","EBAY_ACCESS_TOKEN",ebay,"Product","telescope")
for _number,_chain in {14:"bitcoin",16:"ethereum",17:"bitcoin-cash",18:"litecoin",20:"dogecoin",21:"dash"}.items():
    register([("Currencies",_number)],"Blockchair"+str(_number),"Blockchair · "+_chain,"BLOCKCHAIR_KEY",
             partial(blockchair,_chain),"Public "+_chain+" address","")



def network_search(network,field,query,cfg):
    from fieldbook.monitoring import social
    from fieldbook.providers.sources import row
    if not all(social._validate(k,v) for k,v in cfg.items()):
        raise ValueError("zip_access")
    if field in ("site","url"):
        if not re.fullmatch(r"(?i)(?:[a-z0-9][a-z0-9-]{0,61}\.)+[a-z]{2,32}",query):
            raise ValueError("zip_topic")
        text=query.lower()
    elif field=="tag":
        if not re.fullmatch(r"#?\w{2,60}",query):
            raise ValueError("zip_topic")
        text="#"+query.lstrip("#")
    else:
        text=words(query)
    if network=="reddit":
        listing=social._reddit(cfg,text,field=field)
    else:
        listing=social._direct(network,text,cfg,media_filter=field if network=="x" else "")
    for hit in listing:
        if hit:
            yield dict(row(hit["title"],hit["url"],hit.get("publisher"),hit.get("published")),
                       metadata=hit.get("metrics",{}),provider_note=hit["origin"])


for _pairs,_network,_field in [
    ([("Communities",1)],"reddit","terms"),([("Communities",2)],"reddit","title"),
    ([("Communities",13),("Domain",61)],"reddit","site"),([("Communities",14)],"reddit","url"),
    ([("Communities",15)],"reddit","communities"),([("Videos",22)],"reddit","video"),
    ([("Communities",30),("Videos",23)],"research_tiktok","tag"),
    ([("Communities",31),("Communities",32)],"research_tiktok","terms"),
    ([("Instagram",16)],"hashtag_instagram","tag"),([("Videos",20)],"x","video"),([("Images",13)],"x","image")]:
    _label={"x":"X · recent posts","research_tiktok":"TikTok Research · delayed video index",
            "hashtag_instagram":"Instagram · recent hashtags","reddit":"Reddit Data API"}[_network]
    _hint,_sample=("Publication domain","nasa.gov") if _field in ("url","site") else ("Hashtag" if _field=="tag" else "Public topic","climate")
    register(_pairs,"Zip"+_network+_field,_label,"social:"+_network,partial(network_search,_network,_field),_hint,_sample)


def publications(formats,query,config):
    """Limit publication queries to the configured Programmable Search Engine and fixed document types."""
    from fieldbook.providers.sources import row,fetch
    term=words(query)
    if "." in term or len(term)<3:
        raise ValueError("zip_topic")
    token,engine=config
    seen=set()
    for kind in formats:
        params=dict(cx=engine,q=term,fileType=kind,safe="active",num=5)
        if kind in {"png","jpg","jpeg"}:
            params["searchType"]="image"
        result=fetch("https://customsearch.googleapis.com/customsearch/v1",params,
                     api_header=("X-Goog-Api-Key",token),timeout=12)
        if "items" not in result and "searchInformation" not in result:
            raise ValueError("zip_response")
        for item in result.get("items",[]):
            link=public_link(item.get("link"))
            if not link or link in seen:
                continue
            seen.add(link)
            yield row(excerpt(item["title"]),link,kind.upper(),excerpt(item.get("snippet")))


for _n,_ext in enumerate(("pdf","doc docx","xls xlsx csv","ppt pptx key","txt rtf xml","odt ods odp",
                           "zip rar 7z","jpg jpeg png","mpg mp4","mp3 wav"),2):
    register([("Documents",_n)],"PublishedFormat"+str(_n),
             f"Google Programmable Search · {_ext} · up to {len(_ext.split())} API requests",
             "GOOGLE_SEARCH_KEY, GOOGLE_SEARCH_CX",partial(publications,_ext.split()),"Publication topic")


PROVIDERS={key:partial(run,key) for key in REQUESTS}

