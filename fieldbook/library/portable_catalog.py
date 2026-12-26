"""Build the standalone library from Fieldbook's own adapters, with no archive content."""
from collections import Counter

from fieldbook.providers import live_results
from fieldbook.providers import original_sources
from fieldbook.providers import zip_providers


def public_routes():
    return {**original_sources.COLLECTIONS, **original_sources.VERIFIED,
            **live_results.DIRECT, **zip_providers.FORM_SOURCES, **zip_providers.RESTORED}


def build(available, verified=None):
    from fieldbook.library.collection import ROUTES
    from fieldbook.providers import zip_access
    cards = {**original_sources.CARDS, **live_results.CARDS, **zip_providers.CARDS, **zip_access.CARDS}
    routes = public_routes()
    if verified:
        from fieldbook.library.verification import CONDITIONAL
        routes.update((pair, key) for pair, key in CONDITIONAL.items() if key in verified)
    routes.update((pair, key) for pair, key in zip_access.FORMS.items() if key in available)
    forms = []
    for (page, number), key in sorted(routes.items()):
        title, hint, _, description = cards[key]
        gated = key in zip_access.PROVIDERS
        forms.append(dict(page=page, number=number, label=title, controls=hint, inputs=1,
                          description=description, inside=True, status="Provider", mode="search",
                          option=key, live="", line=0, handler=key, original="Fieldbook adapter",
                          needed_key=zip_access.requirements(key) if gated else "",
                          url="", fallback="", opens=0, original_action="", original_task="",
                          excluded_before=False, related="", alternative="", original_note="",
                          last_review="", review="", baseline="", previous="", outcome=""))
    forms.append(dict(page="Radio", number=6, label="AM receiver", controls="Receiver / Frequency in kHz", inputs=2,
                      description=original_sources.EMBED_DESCRIPTION["KiwiSDR"], inside=True, status="Provider",
                      mode="media", option="KiwiSDR", live="KiwiSDR", line=0, handler="KiwiSDR", original="Fieldbook adapter",
                      needed_key="", url="", fallback="", opens=0, original_action="KiwiSDR", original_task="AM tuning",
                      excluded_before=False, related="", alternative="", original_note="", last_review="", review="",
                      baseline="", previous="", outcome="Live"))
    counts = Counter(f["page"] for f in forms)
    pages = [dict(name=name, mode=target, option=option, detail=detail, forms=counts[name])
             for name, (target, option, detail) in ROUTES.items()
             if target and (target != "media" or name == "Radio") and name != "index"]
    return dict(pages=pages, media=[], forms=forms, portable=True)

