"""The wording test: the public list (what this field forbids a tool to say) and the general checks on visible text.
One function for the review page's rule box, the drafts' check C8 and the page tests. Words inside quote marks are
exempt in rules and reasons, so a rule can name the word it bans; product names and private strings never are.
"""
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
W = json.loads((HERE / "wording.json").read_text())
GENERAL = ["built with", "powered by", "made by", "made with", "not affiliated", "unofficial", "accuracy", "100%",
           "self-improving", "verified by", "human in the loop", "in production", "real-time", "real time"]


def _rx(phrase):
    p = re.escape(phrase)
    if re.match(r"^[A-Za-z0-9#]", phrase):
        p = r"(?<![A-Za-z0-9])" + p
    if re.search(r"[A-Za-z0-9]$", phrase):
        p = p + r"(?![A-Za-z0-9])"
    return re.compile(p, re.I)


def strip_quoted(text):
    """Quoted words: double or curly quotes, and single quotes that open after a space and close before a space or
    punctuation. Apostrophes inside words (don't, it's, Sauna's) are never taken as quotes."""
    t = re.sub("[\"“][^\"”\n]*[\"”]", " ", text or "")
    return re.sub(r"(?:(?<=\s)|^)'[^'\n]{1,60}'(?=[\s.,;:!?)]|$)", " ", t)


def problems(text, rule_or_reason=False, products=()):
    """Every problem found, as short plain lines. Empty when the text passes."""
    full = text or ""
    t = strip_quoted(full) if rule_or_reason else full
    out = []
    if re.search("[—–]", t) or re.search(r"\s-\s", t):
        out.append("Use a comma, period or colon instead of a dash.")
    for group, words in W["public_list"].items():
        for w in words:
            if _rx(w).search(t):
                out.append(f"\"{w}\" isn't allowed ({W['public_why'][group]}).")
    for w in W["hype"]:
        if _rx(w).search(t):
            out.append(f"\"{w}\" is on the hype list.")
    for w in GENERAL:
        if _rx(w).search(t):
            out.append(f"\"{w}\" isn't allowed in anything published.")
    for sent in re.split(r"(?<=[.!?])\s+", t):
        if re.search(r"(?<![A-Za-z])Sauna(?![A-Za-z])", sent) and any(_rx(w).search(sent) for w in W["near_sauna"]):
            out.append("Don't describe Sauna as missing or behind; say what to change.")
            break
    for name in products:
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])", full):
            out.append("Leave other products out.")
            break
    try:
        import privacy
        if privacy.hits(full):
            out.append("This includes a private detail; leave it out.")
    except Exception:
        pass
    return out
