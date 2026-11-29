"""Drafting: one move per question that gets one, from a fixed prompt, a numbered rules file and the question's evidence.
Claude Opus with no tools writes JSON to schema/move.json; code checks every move (C1 to C9). A move that fails is sent
once more unchanged; if it fails again it is saved as "draft failed". Nothing is written or patched by hand.
"""
import hashlib
import json
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import ask
import links
import privacy
import wording

HERE = pathlib.Path(__file__).resolve().parent
SCHEMA = (HERE / "schema" / "move.json").read_text()
SYSTEM = (HERE / "prompts" / "draft-system.txt").read_text().strip()
PAGES = HERE / "pages"
UA = "research-prototype/0.1"

NEVER = ["nobody can find", "no one can find", "can't find sauna", "sauna lacks", "chatgpt says", "perplexity says",
         "says claude", "says gpt", "guarantee", "will rank", "will be cited", "#1", "number one"]
HYPE = ["in today's", "leverage", "utilize", "robust", "unlock", "supercharge", "delve", "it's worth noting",
        "at the end of the day", "game-changer", "game changer", "cutting-edge", "seamless", "revolutionize",
        "chatbot", "workflow builder", "automation tool", "important:", "critical:", "urgent:"]
DISCLOSE = re.compile(r"\b(from the Sauna team|the Sauna team|Sauna's team|we make Sauna|I work on Sauna)\b", re.I)


def inventory():
    inv = json.loads((PAGES / "inventory.json").read_text())
    return {links.normalise(r["url"]): r for r in inv if not r.get("error")}


def page_text(url):
    slug = url.replace("https://www.sauna.ai", "").replace("https://sauna.ai", "").strip("/") or "home"
    p = PAGES / (slug.replace("/", "__") + ".json")
    if p.exists():
        d = json.loads(p.read_text())
        return d.get("text") or "", d.get("read")
    return None, None


def norm_space(s):
    s = (s or "").replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def words(s):
    return set(re.findall(r"[a-z]{3,}", (s or "").lower()))


def candidates(q, reads_cited, inv):
    """Up to four Sauna pages whose text the drafter sees: the source page, Sauna pages cited or seen in search, then
    the closest by slug."""
    chosen = []

    def add(u):
        n = links.normalise(u)
        if n and n in inv and n not in chosen and len(chosen) < 4:
            chosen.append(n)

    add(q["source_page"])
    for u in reads_cited:
        add(u)
    qw = words(q["text"])
    ranked = sorted(inv, key=lambda u: (-len(qw & words(u.replace("-", " ").replace("/", " "))), u))
    for u in ranked:
        if len(chosen) >= 4:
            break
        if inv[u]["family"] in ("use-cases", "compare", "learn", "top", "integrations"):
            add(u)
    return chosen


def open_outside(url, cache):
    """The cited-instead page, opened once: opened, dead (404 or 410) or not checked (refused or timed out)."""
    if url in cache:
        return cache[url]
    if links.kind(url) in ("reddit", "youtube", "forum", "social", "wikipedia"):
        cache[url] = {"status": "community", "code": None}
        return cache[url]
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            cache[url] = {"status": "opened", "code": r.status}
    except urllib.error.HTTPError as e:
        cache[url] = {"status": "dead" if e.code in (404, 410) else "not checked", "code": e.code}
    except Exception:
        cache[url] = {"status": "not checked", "code": None}
    time.sleep(3)
    return cache[url]


def build_input(q, qrow, reads, rules_text, inv, outside, product_names):
    cited_counts, cited_kind, queries, sauna_seen = {}, {}, [], []
    excerpts = []
    for key, a, r in reads:
        for c in r["cited"]:
            cited_counts[c["url"]] = cited_counts.get(c["url"], 0) + 1
            cited_kind[c["url"]] = c["kind"]
        queries += [x for x in a["search"]["queries"] if x]
        for res in a["search"]["results"]:
            if links.kind(res["url"]) == "sauna":
                sauna_seen.append(res["url"])
        excerpts.append(f"[{a['assistant']}, read {a['read']}] " + norm_space(re.sub(r"\]\([^)]*\)", "]", a["answer_text"]))[:400])
    cands = candidates(q, [u for u in cited_counts if links.kind(u) == "sauna"] + sauna_seen, inv)
    ci = qrow.get("cited_instead")
    lines = [f"QUESTION ({q['id']}): {q['text']}",
             f"WRITTEN FROM: {q['source_page']}",
             f"READS: {qrow['good_reads']} good. Sauna named in {qrow['named']}.",
             "CITED PAGES (how many reads cite it, kind):"]
    for u, n in sorted(cited_counts.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"{n}  {cited_kind[u]:16} {u}")
    if ci:
        st = outside.get(ci["url"], {}).get("status", "not checked")
        lines.append(f"CITED INSTEAD: {ci['url']} (status: {st})")
    else:
        lines.append("CITED INSTEAD: none")
    lines.append("SEARCHES THE ASSISTANTS RAN:")
    lines += [f"- {x}" for x in dict.fromkeys(queries)][:18]
    lines.append("EXCERPTS (links removed):")
    lines += excerpts
    lines.append("SAUNA PAGE LIST (addresses that exist; a new_page must not be one of these; a change_page target must be one of the SAUNA PAGES TEXT pages below):")
    lines += sorted(u for u in inv if inv[u]["family"] in ("compare", "learn", "top"))
    lines += [u for u in sorted(inv) if inv[u]["family"] in ("use-cases", "integrations")
              and len(words(q["text"]) & words(u.replace("-", " "))) > 0][:40]
    for u in cands:
        text, when = page_text(inv[u]["url"])
        lines.append(f"SAUNA PAGES TEXT ({u}, read {when}):")
        lines.append(norm_space(text)[:6000])
    lines.append(f"OTHER PRODUCTS (never name these): {', '.join(sorted(product_names))}")
    lines.append("RULES:")
    lines.append(rules_text)
    return "\n".join(lines), cands


def run_drafter(prompt, scope="draft"):
    cfg = ask.SETTINGS["drafter"]
    work = pathlib.Path(ask.SETTINGS["work_root"]) / "draft" / hashlib.sha256(prompt.encode()).hexdigest()[:12]
    so, meta = ask.claude_structured(cfg["model"], cfg["effort"], SYSTEM, SCHEMA, prompt, cfg["timeout_s"], work, scope)
    return so, meta


def checks(move, q, qrow, reads, cands, inv, outside, product_names):
    """C1 to C9. Returns the list of failed checks (empty when the move passes)."""
    fails = []
    if not isinstance(move, dict):
        return ["C1 no structured output"]
    k, target = move.get("kind"), links.normalise(move.get("target") or "") or ""
    cited = {c["url"]: c["kind"] for _, _, r in reads for c in r["cited"]}
    if k == "change_page" and target not in cands:
        fails.append("C2 change_page target is not one of the Sauna pages given")
    if k == "new_page" and (not target.startswith("https://sauna.ai") or target in inv):
        fails.append("C2 new_page target is not a new sauna.ai path")
    if k == "outside_page":
        ci = (qrow.get("cited_instead") or {}).get("url")
        if target != ci or outside.get(ci, {}).get("status") != "opened":
            fails.append("C2 outside_page target is not the cited-instead page, or that page wasn't opened")
    if k == "community" and cited.get(target) not in ("reddit", "youtube", "forum", "social"):
        fails.append("C2 community target is not a cited community page")
    if isinstance(move.get("note"), str) and not move["note"].strip():
        move["note"] = None
    if (k == "outside_page") != isinstance(move.get("note"), str):
        fails.append("C3 a note belongs to outside_page only")
    if any(links.normalise(e) not in cited for e in move.get("evidence") or []):
        fails.append("C4 evidence is not among this question's cited pages")
    texts = [norm_space(page_text(inv[u]["url"])[0]) for u in cands]
    for f in move.get("sauna_facts") or []:
        if not any(norm_space(f) in t for t in texts):
            fails.append("C5 a Sauna fact isn't word for word on a given Sauna page")
            break
    if k == "change_page" and move.get("current_line"):
        tt = norm_space(page_text(inv[target]["url"])[0]) if target in inv else ""
        if norm_space(move["current_line"]) not in tt:
            fails.append("C5 current_line isn't word for word on the target page")
    if k == "outside_page":
        first = re.split(r"(?<=[.!?])\s", (move.get("note") or "").strip(), maxsplit=1)[0]
        if not DISCLOSE.search(first):
            fails.append("C6 the note doesn't say in its first sentence that it is from the Sauna team")
    visible = " ".join(str(move.get(x) or "") for x in ("headline", "detail", "note"))
    for name in product_names:
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])", visible):
            fails.append("C7 names another product")
            break
    low = visible.lower()
    if wording.problems(visible) or any(w in low for w in NEVER) or re.search(r"\b(chatbot|workflow builder|automation tool)\b", low):
        fails.append("C8 a banned word or a dash")
    if privacy.hits(visible):
        fails.append("C9 private string")
    return fails


def draft_one(q, qrow, reads, rules_text, inv, outside, product_names, tag):
    """Raises ask.ModelStop when the step must stop (limit, error, model); a bad draft is retried once, then saved
    as "draft failed"."""
    prompt, cands = build_input(q, qrow, reads, rules_text, inv, outside, product_names)
    pdir = HERE / "local" / "draft-inputs" / tag
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / f"{q['id']}.txt").write_text(prompt)
    attempts = []
    for attempt in (1, 2):
        move, meta = run_drafter(prompt, scope=f"draft:{tag}")
        fails = checks(move, q, qrow, reads, cands, inv, outside, product_names)
        attempts.append({"attempt": attempt, "fails": fails, "models": meta["models"]})
        if not fails:
            return {"status": "drafted", "move": move, "input_sha": hashlib.sha256(prompt.encode()).hexdigest()[:16],
                    "candidates": cands, "fact_sources": fact_sources(move, cands, inv), "attempts": attempts,
                    "models": meta["models"]}, prompt
    return {"status": "draft failed", "move": None, "input_sha": hashlib.sha256(prompt.encode()).hexdigest()[:16],
            "candidates": cands, "attempts": attempts}, prompt


def fact_sources(move, cands, inv):
    """The Sauna page each quoted fact was found on (C5 records it)."""
    out = []
    for f in move.get("sauna_facts") or []:
        src = next((u for u in cands if norm_space(f) in norm_space(page_text(inv[u]["url"])[0])), None)
        out.append({"fact": f, "page": src})
    return out
