"""Cited links: found in an answer's text, normalised so one page counts once, and given a domain and a kind.
Rules R13 to R17 in rules/reading.md. No network: the registrable domain comes from a saved Public Suffix List.
"""
import pathlib
import re
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
PSL = HERE / "data" / "public_suffix_list.dat"

DROP_PREFIX = ("www.", "m.", "old.", "new.", "np.")
DROP_QUERY = re.compile(r"^(utm_.*|ref|ref_src|fbclid|gclid|igshid|si|mc_cid|mc_eid)$", re.I)
ASSISTANT_MAKERS = ("anthropic.com", "claude.com", "claude.ai", "openai.com", "chatgpt.com")
COMMUNITY = {"reddit.com": "reddit", "youtube.com": "youtube", "quora.com": "forum", "news.ycombinator.com": "forum",
             "producthunt.com": "forum", "x.com": "social", "twitter.com": "social", "linkedin.com": "social",
             "facebook.com": "social", "medium.com": "blog_platform", "wikipedia.org": "wikipedia"}

_rules = None


def _load_psl():
    global _rules
    if _rules is None:
        normal, wild, exc = set(), set(), set()
        for line in PSL.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            line = line.split()[0].lower()
            if line.startswith("!"):
                exc.add(line[1:])
            elif line.startswith("*."):
                wild.add(line[2:])
            else:
                normal.add(line)
        _rules = (normal, wild, exc)
    return _rules


def registrable(host):
    """The registrable domain (eTLD+1) of a host, from the Public Suffix List."""
    host = host.lower().strip(".")
    normal, wild, exc = _load_psl()
    labels = host.split(".")
    suffix_len = 1
    for i in range(len(labels)):
        cand = ".".join(labels[i:])
        if cand in exc:
            suffix_len = len(labels) - i - 1
            break
        if cand in normal:
            suffix_len = len(labels) - i
            break
        parent = ".".join(labels[i + 1:])
        if parent and parent in wild:
            suffix_len = len(labels) - i
            break
    if len(labels) <= suffix_len:
        return host
    return ".".join(labels[-(suffix_len + 1):])


MD_LINK = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*<?(https?://(?:[^()\s<>]|\([^()\s]*\))+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF = re.compile(r"^\s*\[([^\]]+)\]:\s*<?(https?://\S+?)>?\s*$", re.M)
REF_USE = re.compile(r"\[((?:[^\[\]])+)\]\[([^\]]+)\]")
AUTOLINK = re.compile(r"<(https?://[^>\s]+)>")
BARE = re.compile(r"https?://[^\s<>\"'\]\)]+(?:\([^\s()]*\)[^\s<>\"'\]\)]*)*")
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def _trim(url):
    while url and url[-1] in ".,;:!?'\"":
        url = url[:-1]
    while url.endswith(")") and url.count("(") < url.count(")"):
        url = url[:-1]
    return url


def extract(text):
    """Every link the answer shows, in order: (link_text, url). Image links and links inside code are not counted."""
    text = text or ""
    masked = CODE.sub(lambda m: " " * len(m.group(0)), text)
    spans, out = [], []

    def taken(a, b):
        return any(a < y and x < b for x, y in spans)

    for m in MD_LINK.finditer(masked):
        spans.append(m.span())
        if m.group(1) == "!":
            continue
        out.append((m.start(), m.group(2).strip(), m.group(3)))
    defs = {k.lower(): v for k, v in REF_DEF.findall(masked)}
    for m in REF_DEF.finditer(masked):
        spans.append(m.span())
    for m in REF_USE.finditer(masked):
        if taken(*m.span()):
            continue
        url = defs.get(m.group(2).lower())
        if url:
            spans.append(m.span())
            out.append((m.start(), m.group(1).strip(), url))
    for m in AUTOLINK.finditer(masked):
        if taken(*m.span()):
            continue
        spans.append(m.span())
        out.append((m.start(), "", m.group(1)))
    for m in BARE.finditer(masked):
        if taken(*m.span()):
            continue
        spans.append(m.span())
        out.append((m.start(), "", _trim(m.group(0))))
    out.sort(key=lambda x: x[0])
    return [(t, u) for _, t, u in out]


def normalise(url):
    """R15: one page counts once."""
    try:
        p = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return None
    if p.scheme.lower() not in ("http", "https") or not p.hostname:
        return None
    host = p.hostname.lower()
    for pre in DROP_PREFIX:
        if host.startswith(pre) and host.count(".") >= 2:
            host = host[len(pre):]
            break
    path = urllib.parse.unquote(p.path or "/")
    query = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True) if not DROP_QUERY.match(k)]
    if host == "youtu.be" and path.strip("/"):
        host, query = "youtube.com", [("v", path.strip("/").split("/")[0])]
        path = "/watch"
    if host == "youtube.com" and path == "/watch":
        query = [(k, v) for k, v in query if k == "v"]
    m = re.match(r"^/r/([^/]+)/comments/([^/]+)", path)
    if registrable(host) == "reddit.com" and m:
        host, path, query = "reddit.com", f"/r/{m.group(1).lower()}/comments/{m.group(2)}", []
    if path.endswith(".md") and len(path) > 3:
        path = path[:-3]
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    q = urllib.parse.urlencode(query)
    return "https://" + host + path + ("?" + q if q else "")


def kind(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    dom = registrable(host)
    if dom == "sauna.ai":
        return "sauna"
    if dom in ASSISTANT_MAKERS:
        return "assistant_maker"
    if host == "news.ycombinator.com":
        return "forum"
    path = urllib.parse.urlsplit(url).path.lower()
    if dom not in COMMUNITY and re.search(r"/(forum|forums|community|communities|discussions?|threads?|t)/", path) \
            and re.search(r"/(forum|forums|community|communities|discussions?|threads?)(/|$)", path):
        return "forum"
    return COMMUNITY.get(dom, "other")


def cited(text):
    """R13 to R16: the answer's cited links, each once, with raw address, normalised address, domain, kind, link text."""
    seen, out = set(), []
    for link_text, raw in extract(text):
        norm = normalise(raw)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        host = urllib.parse.urlsplit(norm).hostname
        out.append({"raw": raw, "url": norm, "host": host, "domain": registrable(host), "kind": kind(norm),
                    "text": link_text})
    return out
