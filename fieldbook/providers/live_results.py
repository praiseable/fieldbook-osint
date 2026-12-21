"""Single-request live results. No URL or host supplied by a user is fetched."""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from html import unescape
from ipaddress import ip_address, ip_network
from threading import Lock
import json
import os
import re
import time
from fieldbook.providers import mail_policy
from fieldbook.providers import publication_reader
from fieldbook.cases.references import bitcoin_address
from fieldbook.cases.review_reports import domain

WALLET="https://www.walletexplorer.com/api/1/address"
DISCORD="https://discord.com/api/v10/invites/"
FEC="https://api.open.fec.gov/v1/"
REGISTRY="https://registry.opendata.aws/"
CERT="https://hole.cert.pl/domains/v2/domains.txt"
DROP="https://www.spamhaus.org/drop/drop_v{}.json"
DIRECT={("Currencies",13):"WalletExplorer",("Currencies",15):"WalletExplorer",("Communities",54):"PublicInvite"}
ALTERNATIVES={("Business",27):"FCCAdvertiser",("Telephone",24):"FCCAdvertiser",("IP",24):"DropCheck",("Domain",66):"DomainWarnings",
              ("Domain",69):"DomainWarnings",("Domain",73):"DomainWarnings",
              ("Business",13):"Committee",("Documents",16):"AWSData"}
CARDS={
 "WalletExplorer":("WalletExplorer","Bitcoin address","1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
     "Send one public Bitcoin address to WalletExplorer for totals and recent activity. No wallet attribution."),
 "PublicInvite":("Discord","Public community invite URL","https://discord.gg/discord-developers",
     "Preview a published Discord community invite. No joining, member lookup or private invites."),
 "Committee":("OpenFEC","Federal committee ID or committee name","C00000935",
     "Look up registered US committees. Use a committee ID for receipts and spending by filing cycle. No individual donor records."),
 "AWSData":("AWS Open Data","Dataset keywords","earth observation",
     "Search the public dataset registry on this laptop. Only catalog metadata is used."),
 "DomainWarnings":("CERT Polska","Domain from a suspicious message","example.org",
     "Compare locally with CERT Polska’s active warning list. No contact with the domain."),
 "DropCheck":("Spamhaus DROP","One IP address from a security log","192.0.2.10",
     "Check one address locally against the public IP block advisory. No connection to the supplied address.")
}
LOCAL_MATCH={"AWSData","DropCheck","DomainWarnings"}
ERRORS={"invite":"Use a complete, published Discord community invite URL.",
        "visibility":"No public, discoverable community preview available.",
        "committee":"Use a committee name or a C followed by eight digits.",
        "public_ip":"Enter one IPv4 or IPv6 address without a port or scope.",
        "warning_domain":"Use a domain name only, without a URL path or email.",
        "catalog":"The public catalog could not be validated. No result is available.",
        "keyword":"Type at least two letters of a dataset title, description or tag.",
        "wallet_response":"WalletExplorer returned an incomplete or incompatible address record."}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def integer(v):
    if type(v) is not int or v<0:raise ValueError("catalog")
    return v


def money(v):
    if type(v) not in (int,float):raise ValueError("wallet_response")
    d=Decimal(str(v))
    if not d.is_finite() or d<0 or d>21000000:raise ValueError("wallet_response")
    return d


def address_stats(query):
    from fieldbook.providers.sources import fetch,row
    bitcoin_address(query)
    data=fetch(WALLET,{"address":query,"from":0,"count":10},timeout=16)
    if data.get("found") is False:return
    if data.get("found") is not True or data.get("address")!=query or not isinstance(data.get("txs"),list):
        raise ValueError("wallet_response")
    count=integer(data["txs_count"])
    records=data["txs"][:10]
    if not records and count:raise ValueError("wallet_response")
    history=[]
    for record in records:
        when=datetime.fromtimestamp(integer(record["time"]),timezone.utc).isoformat(timespec="seconds")
        amount=money(record["amount_received"])-money(record["amount_sent"])
        history.append({"date":when,"net_btc":format(amount,".8f"),"block":integer(record["block_height"])})
    balance=format(money(records[0]["balance"]),".8f") if records else "0.00000000"
    meta={"Transactions":count,"Reported BTC balance":balance,"Most recent entries":len(history)}
    if data.get("updated_to_block") is not None:meta["Indexed to block"]=integer(data["updated_to_block"])
    yield dict(row("WalletExplorer · address activity","https://www.walletexplorer.com/address/"+query,
                   f"{count:,} transactions",balance+" BTC","Latest activity "+history[0]["date"] if history else ""),
               metadata=meta,activity=history,provider_note="Provider index may lag the chain. Amounts are signed changes in BTC for the address only.")


def community_invite(query):
    from fieldbook.providers.sources import fetch,row
    match=re.fullmatch(r"https://(?:discord\.gg/|discord\.com/invite/)([a-zA-Z0-9_-]{3,64})/?",query)
    if not match:raise ValueError("invite")
    code=match[1]
    data=fetch(DISCORD+code,{"with_counts":"true"},timeout=12)
    guild=data.get("guild") or {}
    if (data.get("type")!=0 or "DISCOVERABLE" not in guild.get("features",[]) or
        str(guild.get("vanity_url_code") or "").lower()!=code.lower() or not guild.get("name")):
        raise ValueError("visibility")
    info={"Community":guild["name"][:120],"Published invite":"Yes"}
    count=data.get("approximate_member_count")
    if count is not None:info["Approximate members"]=integer(count)
    if data.get("expires_at"):info["Expires"]=str(data["expires_at"])[:40]
    yield dict(row(info["Community"],"https://discord.gg/"+code,(guild.get("description") or "")[:500],
                   f"{count:,} members (estimate)" if count is not None else "Public community"),
               metadata=info,provider_note="Public invite preview only. No membership changes.")


def committee(query):
    from fieldbook.providers.sources import fetch,row
    token=os.getenv("FEC_API_KEY","").strip() or "DEMO_KEY"
    cid=query.upper()
    if not re.fullmatch("C[0-9]{8}",cid):
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9 &.,'-]{2,95}",query):raise ValueError("committee")
        found=fetch(FEC+"committees/",dict(api_key=token,q=query,per_page=8),timeout=16)
        for c in found["results"][:8]:
            ident=c["committee_id"]
            if not re.fullmatch(r"C\d{8}",ident):continue
            yield dict(row(c["name"],"https://www.fec.gov/data/committee/"+ident+"/",ident,
                           c.get("committee_type_full"),c.get("state")),committee_id=ident,drilldown=ident)
        return
    data=fetch(FEC+"committee/"+cid+"/totals/",dict(api_key=token,per_page=3,sort="-cycle"),timeout=16)
    for c in data["results"][:3]:
        if c.get("committee_id")!=cid:raise ValueError("catalog")
        cycle=integer(c["cycle"])
        meta={}
        for label,field in [("Receipts","receipts"),("Disbursements","disbursements"),("Cash on hand","last_cash_on_hand_end_period")]:
            v=c.get(field)
            if type(v) in (int,float) and Decimal(str(v)).is_finite():meta[label]="$"+format(v,",.2f")
        if not meta:continue
        end=str(c.get("coverage_end_date") or "")[:10]
        yield dict(row(str(c["committee_name"])+" · "+str(cycle),"https://www.fec.gov/data/committee/"+cid+"/?cycle="+str(cycle),
                       *[k+" "+v for k,v in meta.items()],"Through "+end if end else ""),committee_id=cid,
                   cycle=cycle,metadata=meta,provider_note="OpenFEC · amounts in USD, as filed for the indicated period.")

def plain(text):
    return " ".join(unescape(re.sub("<[^>]*>"," ",text)).split())


def parse_registry(raw):
    text=raw.decode("utf-8")
    cards=[]
    for part in text.split('class="dataset">')[1:]:
        block=part.split("</div>",1)[0]
        title=re.search(r'<h3>\s*<a href="(/[a-zA-Z0-9_.-]+/)">([^<]+)</a>',block)
        if not title:continue
        tags=[plain(tag) for tag in re.findall(r'<span class="[^"]*link-tag[^"]*">([^<]+)</span>',block)]
        paras=[plain(p) for p in re.findall("<p[^>]*>(.*?)</p>",block,re.S) if "link-tag" not in p and len(plain(p))>35]
        cards.append((plain(title[2])[:220],REGISTRY+title[1][1:],", ".join(tags)[:260],next(iter(paras),"")[:550]))
    if len(cards)<100:raise ValueError("catalog")
    return cards


def parse_domains(raw):
    names=set()
    for name in raw.decode("utf8").splitlines():
        item=name.lower().rstrip(".")
        if "." in item and re.fullmatch(r"[a-z0-9._-]{3,253}",item):names.add(item)
    if len(names)<1000:raise ValueError("catalog")
    return frozenset(names)


def parse_drop(raw,version):
    records=[json.loads(line) for line in raw.splitlines() if line.strip()]
    if len(records)<2:raise ValueError("catalog")
    meta=records.pop()
    if meta.get("type")!="metadata" or meta["records"]!=len(records):raise ValueError("catalog")
    networks=tuple(ip_network(record["cidr"]) for record in records)
    if any(n.version!=version or n.prefixlen==0 for n in networks):raise ValueError("catalog")
    timestamp=datetime.fromtimestamp(integer(meta["timestamp"]),timezone.utc).isoformat(timespec="seconds")
    return networks,timestamp,str(meta.get("copyright","The Spamhaus Project"))[:100]


def download(url,maximum):
    from fieldbook.providers.sources import NoRedirect,Request,build_opener
    req=Request(url,headers={"User-Agent":"FieldbookLocal/1.0 (personal research catalog)","Accept-Encoding":"identity"})
    with build_opener(NoRedirect).open(req,timeout=18) as response:
        raw=response.read(maximum+1)
        expected=response.headers.get("Content-Length")
        if not raw or len(raw)>maximum or (expected and int(expected)!=len(raw)):raise ValueError("catalog")
        return raw


_config={
 "AWS":(REGISTRY,8_000_000,3600,parse_registry),
 "CERT":(CERT,12_000_000,1800,parse_domains),
 "IPv4":(DROP.format(4),2_000_000,3600,lambda b:parse_drop(b,4)),
 "IPv6":(DROP.format(6),2_000_000,3600,lambda b:parse_drop(b,6))}
_locks={k:Lock() for k in _config}
_cache={}


def snapshot(source):
    url,size,ttl,parser=_config[source]
    with _locks[source]:
        cached=_cache.get(source)
        if cached and time.monotonic()<cached[0]:
            return cached[1],dict(cached[2],reused=True)
        # No negative or expired result when a refresh fails.
        raw=download(url,size)
        data=parser(raw)
        info={"downloaded":now(),"sha256":sha256(raw).hexdigest(),"max_age_seconds":ttl,"reused":False}
        _cache[source]=(time.monotonic()+ttl,data,info)
        return data,info


def aws_data(query):
    from fieldbook.providers.sources import row
    words=query.casefold().split()
    if not words or len(words)>12 or not re.search(r"[^\W\d_]{2}",query):raise ValueError("keyword")
    cards,info=snapshot("AWS")
    ranked=[]
    for title,ref,tags,summary in cards:
        body=" ".join([title,tags,summary]).casefold()
        if not all(s in body for s in words):continue
        score=sum(5*(s in title.casefold())+2*(s in tags.casefold()) for s in words)
        ranked.append((-score,title,ref,tags,summary))
    for _,title,ref,tags,summary in sorted(ranked)[:12]:
        yield dict(row(title,ref,summary or tags),catalog=info,metadata={"Topics":tags,"Catalog entries":len(cards)},
                   provider_note="AWS Registry of Open Data · "+str(len(ranked))+" catalog matches. Only published metadata was queried.")


def warnings(query):
    from fieldbook.providers.sources import row
    try:host=domain(query)
    except ValueError:raise ValueError("warning_domain") from None
    names,info=snapshot("CERT")
    match=host in names
    yield dict(row("CERT Polska · domain advisory","https://cert.pl/lista-ostrzezen/",host,
                   "Exact match in the active warning list" if match else "No exact match in this list"),
               listed=match,domains=[host],catalog=info,
               metadata={"Compared":"Exact domain only","List downloaded":info["downloaded"]},
               provider_note="An absent match does not establish safety. This list covers reported domains only.")


def drop(query):
    from fieldbook.providers.sources import row
    try:
        if "%" in query:raise ValueError()
        ip=ip_address(query)
    except ValueError:raise ValueError("public_ip") from None
    (networks,version,copyright),info=snapshot("IPv"+str(ip.version))
    found=any(ip in n for n in networks)
    yield dict(row("Spamhaus DROP · IP advisory","https://www.spamhaus.org/blocklists/do-not-route-or-peer/",str(ip),
                   "Listed in this advisory" if found else "No match in this advisory"),
               listed=found,addresses=[str(ip)],catalog=info,
               metadata={"List updated":version,"List downloaded":info["downloaded"],"Attribution":copyright},
               provider_note="Defensive review only. A missing match cannot establish safety.")


PROVIDERS={"WalletExplorer":address_stats,"PublicInvite":community_invite,"Committee":committee,
           "AWSData":aws_data,"DomainWarnings":warnings,"DropCheck":drop}

RELATED = {**publication_reader.ATTACH, **mail_policy.ATTACH}
CARDS.update(publication_reader.CARDS)
CARDS["MailPolicy"] = mail_policy.CARD
PROVIDERS.update(publication_reader.PROVIDERS)
PROVIDERS["MailPolicy"] = mail_policy.check
ERRORS.update(publication_reader.ERRORS)
ERRORS["mail_response"] = "Mail policy could not be verified with the public resolver. Try again later."
