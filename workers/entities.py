"""Parse submitted values only. No network or database dependencies."""
import ipaddress
import re
from itertools import combinations

import idna
import phonenumbers as pn
from phonenumbers import carrier, geocoder, timezone


def domain(raw):
    name = idna.encode(raw, uts46=True, std3_rules=True).decode("ascii").removesuffix(".")
    if "." not in name or name.rsplit(".", 1)[1].isdigit():
        raise ValueError("Expected a qualified domain")
    return name


def canonical(seed):
    kind, s, region = seed["kind"], seed["value"].strip(), seed["region"]
    if not s or (region is not None and (kind != "phone" or region not in pn.SUPPORTED_REGIONS)):
        raise ValueError("Invalid region or empty value")
    if kind == "domain":
        return domain(s)
    if kind == "ip":
        if "%" in s:
            raise ValueError("IP zone not supported")
        return str(ipaddress.ip_address(s))
    if kind == "email":
        local, host = s.split("@")
        if (not re.fullmatch(r"[a-zA-Z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}", local)
                or local.startswith(".") or local.endswith(".") or ".." in local or host.endswith(".")):
            raise ValueError("Invalid mailbox")
        address = local + "@" + domain(host)
        if len(address) > 254:
            raise ValueError("Mailbox too long")
        return address
    if kind != "phone" or not re.fullmatch(r"\+?[0-9 ().-]{3,40}", s):
        raise ValueError("Unsupported number syntax")
    try:
        number = pn.parse(s, None if s.startswith("+") else region)
    except pn.NumberParseException as error:
        raise ValueError("Invalid phone") from error
    value = pn.format_number(number, pn.PhoneNumberFormat.E164)
    if not pn.is_valid_number(number) or not re.fullmatch(r"\+[1-9][0-9]{1,14}", value):
        raise ValueError("Invalid numbering plan")
    return value


def normalize(ctx):
    for node in ctx.submitted:
        ctx.observe(node, "canonical", node["canonical"], "parsed")
        if node["kind"] == "ip":
            addr = ipaddress.ip_address(node["canonical"])
            ctx.observe(node, "version", f"IPv{addr.version}", "parsed")
            labels = [name for name in ("loopback", "link_local", "multicast", "unspecified",
                      "reserved", "global", "private") if getattr(addr, "is_" + name)]
            ctx.observe(node, "ipaddress_flags", ", ".join(labels) or "other", "derived")


def phone_metadata(ctx):
    for node in ctx.of_kind("phone"):
        n = pn.parse(node["canonical"], None)
        for key, value in (
            ("numbering_region", pn.region_code_for_number(n)),
            ("country_calling_code", "+" + str(n.country_code)),
            ("line_type", pn.PhoneNumberType.to_string(pn.number_type(n))),
            ("original_carrier_label", carrier.name_for_number(n, "en")),
            ("numbering_plan_area", geocoder.description_for_number(n, "en")),
            ("possible_time_zones", ", ".join(timezone.time_zones_for_number(n))[:600]),
            ("phonenumbers_version", pn.__version__),
        ):
            if value:
                ctx.observe(node, key, value, "metadata")


def email_domain(ctx):
    for email in ctx.of_kind("email"):
        host = ctx.entity("domain", email["canonical"].split("@")[1])
        ctx.observe(host, "canonical", host["canonical"], "derived")
        ctx.link(email, host, "email_domain")


def evidence_match(ctx):
    # Only submitted values from the same source qualify as co-mentions.
    for left, right in combinations(ctx.submitted, 2):
        ctx.link(left, right, "co_mentioned")
