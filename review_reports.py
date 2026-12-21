"""Offline summaries of user-provided registration and defensive verdict files.

Only the specified entity and an allowlist of dates, totals and status fields
can reach a case. This module does not resolve hosts or contact any service.
"""
from datetime import datetime, timezone
from ipaddress import ip_address, ip_network
from fastapi import HTTPException
import csv
import io
import hashlib
import json
import re

MODES={"registration","network","verdict","country","blocklist","redirect"}


def domain(value):
    host=value.strip().lower().rstrip(".").encode("idna").decode()
    if len(host)>253 or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",host):
        raise ValueError()
    return host


def date(value):
    if type(value) is int:
        d=datetime.fromtimestamp(value,timezone.utc)
    else:d=datetime.fromisoformat(value)
    return d.date().isoformat()


def review(raw,mode,query):
    if not 0<len(raw)<=8388608:raise HTTPException(413,"Select a file up to 8 MiB.")
    try:
        text=raw.decode("utf-8-sig")
        output={"kind":"Offline report","SHA-256":hashlib.sha256(raw).hexdigest(),"report_type":mode,
                "retrieved":datetime.now(timezone.utc).isoformat(timespec="seconds")}
        meta={}
        if mode=="redirect":
            from urllib.parse import urlsplit
            link=urlsplit(query)
            if link.scheme!="https" or not link.hostname or link.username or link.password or link.query or link.fragment:
                raise ValueError()
            source=domain(link.hostname)
            rows=csv.DictReader(io.StringIO(text,newline=""),strict=True)
            if not {"short_url","destination"}<=set(rows.fieldnames or []):raise ValueError()
            values=set()
            for n,r in enumerate(rows,1):
                if n>50000:raise ValueError()
                if r["short_url"]!=query:continue
                url=urlsplit(r["destination"])
                if url.scheme not in ("http","https") or not url.hostname:raise ValueError()
                values.add(domain(url.hostname))
            output.update(title=source,domains=[source],kind="Saved link history")
            meta["Distinct destinations"]=len(values)
            meta["Destination hosts"]=", ".join(sorted(values)[:10]) or "No matching saved redirect"
            meta["Network activity"]="None. Link paths and parameters omitted."
        elif mode in {"country","blocklist"}:
            target=ip_address(query)
            rows=csv.DictReader(io.StringIO(text,newline=""),strict=True)
            columns=set(rows.fieldnames or [])
            if not columns.intersection({"network","ip"}) or mode=="country" and "country" not in columns:
                raise ValueError()
            best=-1
            count=0
            for n,r in enumerate(rows,1):
                if n>100000:raise ValueError()
                prefix=ip_network(r.get("network") or r["ip"],strict=False)
                if target not in prefix:continue
                count+=1
                if prefix.prefixlen<=best:continue
                best=prefix.prefixlen
                if mode=="country":meta["Dataset country"]=r["country"].strip()[:80]
                else:
                    meta["List label"]=(r.get("label") or "Listed")[:100]
                    if r.get("date"):meta["Report date"]=date(r["date"])
            meta["Matching entries"]=count
            meta["Scope"]="Only this file. No match is not a security verdict or proof of location."
            output.update(title=str(target),addresses=[str(target)],kind="Local address classification")
        else:
            report=json.loads(text)
            if not isinstance(report,dict):raise ValueError()
            if mode=="verdict":
                host=domain(query)
                data=report["data"]
                if data["type"]!="domain" or domain(data["id"])!=host:raise ValueError()
                attrs=data["attributes"]
                stats=attrs["last_analysis_stats"]
                for k in ("harmless","suspicious","malicious","undetected","timeout"):
                    if k in stats and type(stats[k]) is int and 0<=stats[k]<=100000:meta[k]=stats[k]
                if not meta:raise ValueError()
                if attrs.get("last_analysis_date"):meta["Reported on"]=date(attrs["last_analysis_date"])
                output.update(kind="Saved domain verdict",domains=[host],title=host)
            else:
                if mode=="registration":
                    host=domain(query)
                    if report["objectClassName"]!="domain" or domain(report["ldhName"])!=host:raise ValueError()
                    output.update(kind="Registration dates",domains=[host],title=host)
                elif mode=="network":
                    target=ip_address(query)
                    if report["objectClassName"]!="ip network" or not ip_address(report["startAddress"])<=target<=ip_address(report["endAddress"]):
                        raise ValueError()
                    output.update(kind="Network registration dates",addresses=[str(target)],title=str(target))
                    if re.fullmatch("[A-Z]{2}",str(report.get("country",""))):meta["Registration country"]=report["country"]
                else:raise ValueError()
                for event in report.get("events",[]):
                    action=event["eventAction"]
                    if action in ("registration","expiration","last changed","transfer","last update of RDAP database"):
                        meta[action]=date(event["eventDate"])
                if not meta:raise ValueError()
        output.update(metadata=meta,summary="Reviewed locally against the supplied file. No remote lookups.")
        return output
    except (ValueError,TypeError,OverflowError,KeyError,AttributeError,OSError,RecursionError,csv.Error):
        raise HTTPException(422,"Check the selected report format and the exact entity in the file.") from None
