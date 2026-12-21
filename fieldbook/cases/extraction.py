"""Offline extraction from bounded case material."""
import re
import ipaddress
from urllib.parse import urlsplit
import phonenumbers as pn
import idna


def extract(s):
    def find(pattern):
        return list(dict.fromkeys(x.rstrip('.,;)') for x in re.findall(pattern,s,re.I)))[:50]
    phones=[]
    for m in pn.PhoneNumberMatcher(s,"PK",max_tries=100):
        phones.append(pn.format_number(m.number,pn.PhoneNumberFormat.E164))
        if len(phones)>=50: break
    urls=find(r'https?://[^\s<>"\x27]{1,500}')
    emails=find(r'(?<![\w.+-])[\w.+-]{1,64}@[\w.-]{1,190}\.[a-z]{2,24}\b')
    hosts=[x.split("@")[-1] for x in emails]
    addresses=[]
    for candidate in find(r'(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])'):
        try:addresses.append(str(ipaddress.ip_address(candidate)))
        except ValueError:continue
    for url in urls:
        try:
            host=urlsplit(url).hostname
            if host:hosts.append(host)
        except ValueError:continue
    domains=[]
    for h in hosts:
        try:
            addresses.append(str(ipaddress.ip_address(h)))
        except ValueError:
            try:
                if "." in h: domains.append(idna.encode(h,uts46=True,std3_rules=True).decode().rstrip("."))
            except ValueError:continue
    return {"phones":list(dict.fromkeys(phones)),"excerpt":s[:3500],"URLs":urls,
            "dates":find(r'\b\d{4}-\d\d-\d\d\b'),"DOIs":find(r'\b10\.\d{4,9}/[^\s"<>]{1,180}'),
            "emails":emails,"domains":list(dict.fromkeys(domains))[:50],
            "addresses":list(dict.fromkeys(addresses))[:50]}
