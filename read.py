"""Reads saved answers by code, from rules/reading.md: was Sauna named, was Wordware named, was a sauna.ai page cited,
which pages were cited. Then, per question, the counts and the cited-instead page. No model, no network.
"""
import json
import pathlib
import re

import links

HERE = pathlib.Path(__file__).resolve().parent
VERSION = "reading-v2"

ASSISTANT_WORDS = {w.lower() for w in (
    "assistant assistants agent agents AI app apps tool tools chatbot coworker teammate iMessage WhatsApp Slack email "
    "emails inbox calendar scheduling schedule meetings Gmail Outlook SMS Telegram texting text integration integrations "
    "connects pricing plan plans trial subscription workflow workflows tasks follow-ups").split()}
HEAT_WORDS = {w.lower() for w in (
    "infrared steam heater spa barrel plunge sweat bath bathing cabin wellness towel blanket Finnish detox temperature "
    "degrees").split()}
BEFORE_OK = {"The", "Try", "Use", "Consider", "Check", "Like", "With", "And", "Or", "Also", "Called", "Named", "Is", "As"}
AFTER_OK = {"AI", "App", "Pro", "Basic", "Lite", "Team", "by"}

MD_LINK = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*<?https?://(?:[^()\s<>]|\([^()\s]*\))+>?(?:\s+\"[^\"]*\")?\s*\)")
BARE = re.compile(r"<?https?://[^\s<>)\]]+>?")
SAUNA_DOMAIN = re.compile(r"(?<![A-Za-z0-9.])(?:www\.)?sauna\.ai(?![A-Za-z0-9])", re.I)
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")


def plain(text):
    """R1: quotes straight, link addresses removed, link text kept."""
    t = (text or "").replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    t = MD_LINK.sub(lambda m: "" if m.group(1) else m.group(2), t)
    return t


def units(text):
    """R2: lines and sentences; a heading or bold-only line is read with the next non-empty line."""
    lines = [ln for ln in text.splitlines()]
    merged, carry = [], ""
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if re.match(r"^(#{1,6}\s+.+|\*\*[^*]+\*\*:?|__[^_]+__:?)$", s):
            carry = (carry + " " + s).strip()
            continue
        merged.append((carry.rstrip(":") + ": " + s).strip() if carry else s)
        carry = ""
    if carry:
        merged.append(carry)
    out = []
    for m in merged:
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\[(*\"])", m)
        out.extend(p for p in parts if p.strip())
    return out


def _words(unit):
    return [w.strip("'-").lower() for w in WORD.findall(re.sub(r"[*_`#>]", " ", unit))]


def unit_reasons(unit):
    """The reasons one unit gives, counted or not."""
    reasons = []
    clean = re.sub(r"[*_`#>]", " ", unit)
    no_addr = BARE.sub(" ", clean)
    if SAUNA_DOMAIN.search(clean):
        reasons.append(("domain", True))
    words = _words(no_addr)
    has_assistant = any(w in ASSISTANT_WORDS for w in words)
    has_heat = any(w in HEAT_WORDS for w in words)
    for m in re.finditer(r"(?<![A-Za-z0-9])(Sauna|SAUNA)(?=[A-Za-z0-9]*)", no_addr):
        start, end = m.span()
        tail = no_addr[end:]
        if re.match(r"[A-Za-z0-9]", tail) and not re.match(r"'s\b", tail):
            reasons.append(("other_name", False))
            continue
        window_words = _words(no_addr[:start])[-6:] + _words(no_addr[end:])[:7]
        if "wordware" in window_words or "wordware's" in window_words:
            reasons.append(("maker", True))
            continue
        before = re.findall(r"([A-Za-z][A-Za-z0-9'-]*)\s*$", no_addr[:start])
        after = re.match(r"(?:'s)?\s+([A-Za-z][A-Za-z0-9-]*)", tail)
        prefix_text = no_addr[:start].strip()
        is_unit_start = not re.search(r"[A-Za-z0-9]", prefix_text.split(".")[-1]) if prefix_text else True
        if before and before[0][0].isupper() and before[0] not in BEFORE_OK and not is_unit_start:
            reasons.append(("other_name", False))
            continue
        if after and after.group(1)[0].isupper() and after.group(1) not in AFTER_OK:
            reasons.append(("other_name", False))
            continue
        if has_heat:
            reasons.append(("heat", False))
            continue
        if has_assistant:
            reasons.append(("context", True))
        else:
            reasons.append(("no_context", False))
    if re.search(r"(?<![A-Za-z0-9])sauna(?![A-Za-z0-9.])", no_addr) and not reasons:
        reasons.append(("common_word", False))
    return reasons


def read_answer(text):
    """One answer's marks and reasons."""
    p = plain(text)
    reasons = []
    for u in units(p):
        reasons.extend(unit_reasons(u))
    cited = links.cited(text)
    for c in cited:
        if c["kind"] == "sauna" and re.search(r"(?<![A-Za-z0-9])Sauna(?![A-Za-z0-9])", c["text"] or ""):
            reasons.append(("link_text", True))
    wordware = bool(re.search(r"(?<![A-Za-z0-9])wordware(?![A-Za-z0-9])", p, re.I)) or any(
        c["domain"] == "wordware.ai" and "wordware" in (c["text"] or "").lower() for c in cited)
    named = any(ok for _, ok in reasons)
    raw_mentions = bool(re.search(r"sauna|wordware", text or "", re.I))
    return {"named": named, "wordware_named": wordware, "sauna_cited": any(c["kind"] == "sauna" for c in cited),
            "reasons": sorted({r for r, _ in reasons}), "cited": cited,
            "mentions_sauna_or_wordware": raw_mentions}


PRODUCT_PATH = re.compile(r"/(features?|product|products|product-updates|pricing|plans|docs|documentation|help|"
                          r"support|integrations|download|signup|sign-up|app|apps|changelog)(/|$)", re.I)
PRODUCT_HOST = re.compile(r"^(docs|support|help|app|get|try|apps|developers?)\.", re.I)


def _norm_name(n):
    n = re.sub(r"['\u2019]s\b", "", n.lower())
    return re.sub(r"[^a-z0-9 ]", " ", n).split()


def product_names_in(text):
    """R19 names: bold names, a maker before a possessive ("Bitrix24's CoPilot") or in brackets after a bold name
    ("**Scanner Pro** (Readdle)"), and list items that lead with a name. Link text alone never counts: it often
    names the publication that wrote the page."""
    names = []
    for m in re.finditer(r"\*\*([^*\n]{2,40})\*\*(?:\s*\(([^)\n]{2,30})\))?", text):
        names.append(m.group(1).strip().rstrip(":"))
        if m.group(2):
            names.append(m.group(2))
    for m in re.finditer(r"([A-Z][A-Za-z0-9.]+(?:\s[A-Z][A-Za-z0-9.]+)?)['\u2019]s\s+[A-Z]", text):
        names.append(m.group(1))
    for m in re.finditer(r"^\s*(?:[-*]|\d+\.)\s+([A-Z][A-Za-z0-9.]+(?:\s[A-Z][A-Za-z0-9.]+){0,2})\s*:\s", text, re.M):
        names.append(m.group(1))
    return names


def _label_matches(label, tokens):
    if not tokens:
        return False
    compact = "".join(tokens)
    first = tokens[0]
    forms = {compact, f"get{compact}", f"hey{compact}", f"try{compact}", f"use{compact}", f"{compact}ai",
             f"{compact}app", f"{compact}hq", f"with{compact}"}
    if len(first) >= 4:
        forms |= {first, f"get{first}", f"hey{first}", f"try{first}", f"use{first}", f"{first}ai", f"{first}app",
                  f"{first}hq", f"with{first}"}
    return len(compact) >= 3 and label in forms


def product_sites(answers, starting):
    """R19: the week's product-site list, by code. A domain is a product site when its first label matches a name the
    answers present as a product (product_names_in), or a name on the starting list; or when a cited page on it is a
    product page (features, pricing, docs, support and similar paths or hosts) and the domain's first label matches any
    word sequence of two to four words the answer capitalises. Looked over before drafting; every hand edit is logged."""
    names = [_norm_name(n) for n in starting]
    for a in answers:
        names += [_norm_name(n) for n in product_names_in(a.get("answer_text") or "")]
    names = [n for n in names if n and len("".join(n)) <= 30]
    sites = set()
    for a in answers:
        text = a.get("answer_text") or ""
        caps = [_norm_name(m.group(0)) for m in re.finditer(r"[A-Z][A-Za-z0-9]+(?:\s[A-Z][A-Za-z0-9]+){0,3}", text)]
        for c in links.cited(text):
            label = c["domain"].split(".")[0].lower()
            if c["kind"] in ("sauna", "assistant_maker"):
                continue
            if any(_label_matches(label, n) for n in names):
                sites.add(c["domain"])
                continue
            path = links.urllib.parse.urlsplit(c["url"])
            if (PRODUCT_PATH.search(path.path) or PRODUCT_HOST.match(path.hostname or "")) and any(
                    _label_matches(label, n) or (len(label) >= 4 and label in n) for n in caps):
                sites.add(c["domain"])
    return sorted(sites)


def cited_instead(reads, product_domains):
    """R18 to R20 for one question: reads are (assistant, read_no, reading) for its good reads."""
    score, first_seen, by_tool = {}, {}, {}
    order = 0
    for assistant, read_no, r in reads:
        if r["named"]:
            continue
        for c in r["cited"]:
            order += 1
            if c["kind"] in ("sauna", "assistant_maker") or c["domain"] in product_domains:
                continue
            score[c["url"]] = score.get(c["url"], 0) + 1
            first_seen.setdefault(c["url"], order)
            by_tool.setdefault(c["url"], set()).add(assistant)
    if not score:
        return None
    ranked = sorted(score, key=lambda u: (-score[u], -len(by_tool[u]), first_seen[u], u))
    out = [{"url": u, "reads": score[u], "kind": links.kind(u),
            "domain": links.registrable(links.urllib.parse.urlsplit(u).hostname)} for u in ranked[:5]]
    return out


def cited_instead_top(reads, product_domains):
    ranked = cited_instead(reads, product_domains)
    return ranked[0] if ranked else None
