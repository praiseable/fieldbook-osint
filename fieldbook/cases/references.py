"""Checksums and bounded public reference parsers."""
from hashlib import sha256
from urllib.parse import urlsplit,parse_qs
import re


def bitcoin_address(s):
    if not 14<=len(s)<=90: raise ValueError("btc")
    if s.lower().startswith("bc1"):
        if s.lower()!=s and s.upper()!=s: raise ValueError("btc")
        try:
            data=["qpzry9x8gf2tvdw0s3jn54khce6mua7l".index(x) for x in s.lower()[3:]]
        except ValueError:
            raise ValueError("btc")
        chk=1
        for n in [3,3,0,2,3]+data:
            top=chk>>25
            chk=((chk & 0x1ffffff)<<5)^n
            for i,g in enumerate((0x3b6a57b2,0x26508e6d,0x1ea119fa,0x3d4233dd,0x2a1462b3)):
                if (top>>i)&1:chk^=g
        if data[0]>16 or chk!=(1 if data[0]==0 else 0x2bc830a3):raise ValueError("btc")
        size,bits=divmod(5*(len(data)-7),8)
        if bits>=5 or data[-7]&((1<<bits)-1) or not 2<=size<=40 or (data[0]==0 and size not in (20,32)):
            raise ValueError("btc")
        return "Bech32" if data[0]==0 else "Bech32m"
    if not re.fullmatch("[13][1-9A-HJ-NP-Za-km-z]{25,34}",s):raise ValueError("btc")
    n=0
    for ch in s:
        n=n*58+"123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz".index(ch)
    data=b"\0"*(len(s)-len(s.lstrip("1")))+n.to_bytes((n.bit_length()+7)//8,"big")
    if len(data)!=25 or data[0] not in (0,5) or sha256(sha256(data[:-4]).digest()).digest()[:4]!=data[-4:]:
        raise ValueError("btc")
    return "Base58Check"


def video_id(s):
    u=urlsplit(s)
    key=s
    if u.hostname=="youtu.be":
        key=u.path.strip("/")
    elif u.hostname in {"youtube.com","www.youtube.com","m.youtube.com"}:
        key=parse_qs(u.query).get("v",[""])[0] if u.path=="/watch" else u.path.split("/")[-1]
    if not re.fullmatch("[A-Za-z0-9_-]{11}",key):raise ValueError("video")
    return key
