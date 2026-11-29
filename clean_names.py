"""Looks over a week's product-name list before drafting (plan 19.7 and 20.7 m2): removes Sauna's own integrations and
surfaces (they're on Sauna's own pages, so a draft may name them as places Sauna works), and labels that aren't product
names (section headings an answer put in bold, like "Options" or "How to start"). Every removal is logged in the
week's product-sites.json with its reason. Product names stay.

    python3 clean_names.py <week>
"""
import datetime as dt
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
SURFACES = {"imessage", "whatsapp", "whatsapp business", "slack", "email", "gmail", "outlook", "superhuman", "sms",
            "google calendar", "calendar", "microsoft teams", "teams", "zoom", "google meet"}


def sauna_integrations():
    inv = json.loads((HERE / "pages" / "inventory.json").read_text())
    names = set()
    for r in inv:
        if r.get("family") == "integrations" and "/integrations/" in r["url"]:
            slug = r["url"].rstrip("/").split("/integrations/")[-1]
            names.add(slug.replace("-", " ").lower())
            title = (r.get("title") or "").split("—")[0].split("|")[0]
            m = re.match(r"\s*Sauna\s*(?:\+|for|and|x)\s*(.+?)\s*$", title, re.I)
            if m:
                names.add(m.group(1).strip().lower())
    return names


DICT = set()
for _p in ("/usr/share/dict/words",):
    try:
        DICT |= {w.strip().lower() for w in open(_p) if w.strip()}
    except OSError:
        pass
START = {n.lower() for n in json.loads((HERE / "rules" / "products.json").read_text())["names"]}
LINKERS = {"and", "or", "with", "in", "for", "of", "to", "on", "at", "by", "the", "a"}


def label_not_name(n):
    s = n.strip()
    if s.lower() in START:
        return None
    if re.search(r"[\[\]()@/]|https?:|\bAI\. It\b", s) and not re.match(r"^[A-Z][\w.]+ \([A-Z][\w ]+\)$", s):
        return "a link, an address or a fragment, not a product name"
    ws = s.split()
    branded = any(re.search(r"\d|\.[a-z]|[a-z][A-Z]|^[A-Z]{2,}$", w) for w in ws)
    if len(ws) == 1 and not branded and s.lower() in DICT:
        return "an ordinary word, not a product name"
    if len(ws) > 1 and not branded and any(w[0].islower() and w.lower() not in LINKERS for w in ws):
        return "a phrase, not a product name"
    if not s or len(s) > 30 or s.endswith((".", "?", ":")) or "$" in s:
        return "a sentence or label, not a product name"
    words = s.split()
    if len(words) > 4:
        return "a phrase, not a product name"
    if words[0].lower() in {"a", "an", "the", "if", "how", "for", "my", "other", "more", "good", "best", "before", "after",
                            "when", "what", "ask", "check", "keep", "look", "match", "use", "give", "be", "automate",
                            "block", "capture", "draft", "free", "general", "dedicated", "built-in", "built", "main",
                            "lower-cost", "options", "limits", "cost", "coverage", "human", "next", "later", "neither",
                            "choosing", "handoff", "drafting", "availability", "accuracy", "compliance", "confidentiality",
                            "integrations", "cautions", "caveats", "evidence", "facts", "commitments", "confirmations",
                            "deadline", "data", "design", "document", "email-based", "email-focused", "everyday",
                            "external", "follow-up", "formatting", "getting", "it", "lead", "meeting", "meetings",
                            "note-taker", "panel-focused", "do-it-yourself", "diy", "calendaring", "chasing", "catch",
                            "daily", "dashboards", "demos", "complex", "contract-specific", "content", "hosted", "basic",
                            "by", "all-in-one", "calculations", "channel", "inside", "first", "first-draft", "draft-based",
                            "draft-for-review", "enforcement", "auditability", "automation", "automatic", "moves",
                            "message", "no", "note", "pros", "cons", "step", "tip", "tips", "why", "where", "who",
                            "which", "option", "summary", "verdict", "bottom", "overall", "top", "quick", "short"}:
        return "a label an answer put in bold, not a product name"
    return None


def main(week):
    p = HERE / "runs" / week / "product-sites.json"
    d = json.loads(p.read_text())
    integ = sauna_integrations()
    keep, removed = [], []
    for n in d.get("names", []):
        low = n.strip().lower()
        if low in SURFACES or low in integ:
            removed.append((n, "a place Sauna works or one of its integrations, named on Sauna's own pages"))
            continue
        why = label_not_name(n)
        if why:
            removed.append((n, why))
            continue
        keep.append(n)
    t = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    d["names"] = sorted(set(keep))
    d.setdefault("edits", []).append({"names_removed": len(removed), "why": "looked over before drafting: Sauna's own "
                                      "integrations and surfaces, and bold labels that aren't product names",
                                      "removed": [{"name": n, "why": w} for n, w in removed], "at": t})
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    print(f"{week}: kept {len(keep)} product names; removed {len(removed)}")


if __name__ == "__main__":
    main(sys.argv[1])
