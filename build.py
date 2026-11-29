"""Builds the page's data from the saved run files only. No model, no network.

    python3 build.py <week>            writes site/data/week.json and site/data/answers.json
    python3 build.py <week> --check    rebuilds in memory and fails if the published files differ (a test, not a score)
"""
import datetime as dt
import json
import pathlib
import re
import sys

import links

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "site" / "data"
KIND_WORDS = {"change_page": "Change a Sauna page", "new_page": "New Sauna page", "outside_page": "Note to a publication",
              "community": "Brief on a community thread"}
TOOL = {"claude": ("Claude Code", "claude-sonnet-5-5", ""), "gpt": ("Codex", "gpt-6-luna", "set to")}  # Codex's log doesn't report the model


def j(p):
    return json.loads(pathlib.Path(p).read_text())


def ny(ts):
    t = dt.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    t = t - dt.timedelta(hours=5)  # New York standard time in late November
    return t


def clock(ts):
    t = ny(ts)
    return t.strftime("%-I:%M %p").lower().replace(" ", " ")


def day(ts):
    return ny(ts).strftime("%b %-d")


def week_label(week):
    if week.startswith("P"):
        return f"Practice {week}"
    y, w = week.split("-W")
    monday = dt.date.fromisocalendar(int(y), int(w), 1)
    return "Week of " + monday.strftime("%b %-d")


def excerpt(text, named):
    plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text or "")
    plain = re.sub(r"[*_#`>]", "", plain)
    if not named:  # the opening paragraph only, so no list marker or heading runs into the excerpt
        first = re.split(r"\n\s*\n|\n\s*(?:[-*\u2022]|\d+\.)\s|\n\s*\S[^\n]{0,60}\n", plain.strip(), maxsplit=1)[0]
        plain = first if len(first.strip()) >= 40 else plain
    plain = re.sub(r"\s+", " ", plain).strip()
    if named:
        for s in re.split(r"(?<=[.!?])\s+", plain):
            if re.search(r"(?<![A-Za-z0-9])Sauna(?![A-Za-z0-9])|sauna\.ai", s):
                return s[:240]
    if len(plain) <= 120:
        return plain
    cut = plain[:120].rsplit(" ", 1)[0]
    cut = re.sub(r"[\s:,;\-\u2013\u2014]+$", "", cut)
    return cut + "…"


def findings(wk, rd, n_questions):
    """What the week shows: search results seen, links cited, and the outside site cited for the most questions."""
    results = sauna_results = 0
    for f in sorted((wk / "answers").glob("*.json")):
        a = j(f)
        if a.get("status") != "ok":
            continue
        rs = (a.get("search") or {}).get("results") or []
        results += len(rs)
        sauna_results += sum(1 for r in rs if "sauna.ai" in (r.get("url") or ""))
    cited = [(k.split("-")[0], c["domain"]) for k, r in rd.items() if r["status"] == "ok" for c in r["cited"]]
    by_q = {}
    for q, d in cited:
        by_q.setdefault(d, set()).add(q)
    top = max(sorted(by_q), key=lambda d: len(by_q[d])) if by_q else None
    return {"results": results, "sauna_results": sauna_results, "links": len(cited),
            "reddit": sum(1 for _, d in cited if d == "reddit.com" or d.endswith(".reddit.com")),
            "youtube": sum(1 for _, d in cited if d in ("youtube.com", "youtu.be") or d.endswith(".youtube.com")),
            "top": top, "top_questions": len(by_q[top]) if top else 0, "questions": n_questions}


def build(week):
    wk = HERE / "runs" / week
    qw = j(wk / "questions-week.json")
    chosen = None
    cp = wk / "check" / "product-sites.json"
    if cp.exists():
        chosen = {r["question"]: r["chosen"] for r in j(cp)["rows"]}
        for q in qw["questions"]:
            if q["id"] in chosen:
                q["cited_instead"] = chosen[q["id"]]
    rd = j(wk / "reading.json")["reads"]
    sp = j(wk / "split.json") if (wk / "split.json").exists() else {"A": [], "B": []}
    dec = j(wk / "decisions.json")["decisions"] if (wk / "decisions.json").exists() else {}
    added = j(wk / "rules-added.json")["added"] if (wk / "rules-added.json").exists() else []
    measure = j(wk / "measure.json") if (wk / "measure.json").exists() else None
    reread = j(wk / "check" / "reread.json") if (wk / "check" / "reread.json").exists() else None
    sites = j(wk / "check" / "product-sites.json") if (wk / "check" / "product-sites.json").exists() else None
    answers, times = {}, []
    for p in sorted((wk / "answers").glob("*.json")):
        a = j(p)
        key = f"{a['question_id']}-{a['assistant']}-r{a['read']}"
        if a["status"] == "ok":
            answers[key] = a["answer_text"]
        times.append(a["asked_at"])
    days = sorted({day(t) for t in times})
    dates = " and ".join(days) if len(days) <= 2 else f"{days[0]} to {days[-1]}"

    # reach: answers that didn't name Sauna and cite a page, over the whole week
    cites, cites_q = {}, {}
    not_named = 0
    for key, r in rd.items():
        if r["status"] != "ok" or r["named"]:
            continue
        not_named += 1
        for c in r["cited"]:
            cites[c["url"]] = cites.get(c["url"], 0) + 1
            cites_q.setdefault(c["url"], set()).add(key.split("-")[0])

    rule_by_from = {q: a for a in added for q in [a["from"]] + a.get("also_from", [])}
    moves = []
    for q in qw["questions"]:
        if not q["gets_move"]:
            continue
        qid = q["id"]
        r1 = wk / "moves" / "r1" / f"{qid}.json"
        r2 = wk / "moves" / "r2" / f"{qid}.json"
        cur = j(r2) if r2.exists() else (j(r1) if r1.exists() else None)
        first = j(r1) if r1.exists() else None
        if qid in sp["B"] and (cur is None or cur["status"] == "drafted"):
            status = "Kept back"
        elif cur is None or cur["status"] != "drafted":
            status = "Draft failed"
        elif dec.get(qid, {}).get("decision") == "approve":
            status = "Approved"
        elif dec.get(qid, {}).get("decision") == "changes":
            status = "Waiting"
        else:
            status = "Waiting"
        ci = q.get("cited_instead")
        here = sum(1 for k, r in rd.items() if k.startswith(qid + "-") and r["status"] == "ok" and not r["named"]
                   and ci and any(c["url"] == ci["url"] for c in r["cited"]))
        reach = {"answers": cites.get(ci["url"], 0) if ci else 0,
                 "questions": len(cites_q.get(ci["url"], ())) if ci else 0, "here": here}
        reads = []
        for assistant in qw.get("tools_counted", ["claude", "gpt"]):
            for n in (1, 2, 3):
                key = f"{qid}-{assistant}-r{n}"
                r = rd.get(key)
                pa = wk / "answers" / f"{key}.json"
                a = j(pa) if pa.exists() else None
                if not r or not a:
                    continue
                if r["status"] != "ok":
                    reads.append({"assistant": assistant, "read": n, "failed": a.get("fail_reason")})
                    continue
                reads.append({"assistant": assistant, "read": n, "named": r["named"], "time": clock(a["asked_at"]),
                              "domains": list(dict.fromkeys(c["domain"] for c in r["cited"]))[:4],
                              "more": max(0, len(dict.fromkeys(c["domain"] for c in r["cited"])) - 4),
                              "wordware": r["wordware_named"], "links_sauna": r["sauna_cited"] and not r["named"],
                              "excerpt": excerpt(a["answer_text"], r["named"]), "answer": key})
        history = []
        if first:
            history.append({"what": "drafted", "at": None})
        d = dec.get(qid)
        if d:
            if d["decision"] == "approve":
                history.append({"what": "approved", "at": day(d["at"])})
            else:
                ru = rule_by_from.get(qid)
                history.append({"what": "changes", "at": day(d["at"]), "rule": d["reason"],
                                "number": ru and ru["number"]})
                if r2.exists():
                    history.append({"what": "redrafted", "at": None})
        elif qid in sp["B"] and r2.exists():
            history.append({"what": "redrafted", "at": None})
        draft = None
        if cur and cur["status"] == "drafted":
            m = cur["move"]
            draft = {"kind": m["kind"], "kind_words": KIND_WORDS[m["kind"]], "title": m["headline"],
                     "target": m["target"], "detail": m["detail"], "current_line": m.get("current_line"),
                     "note": m.get("note"), "facts": m.get("sauna_facts") or [],
                     "quoted_from": sorted({fs["page"].replace("https://", "").replace("www.", "", 1).rstrip("/") for fs in cur.get("fact_sources", [])
                                            if fs.get("page")})}
        earlier = None
        if first and r2.exists() and first["status"] == "drafted" and qid in sp["A"]:
            fm = first["move"]
            earlier = {"title": fm["headline"], "detail": fm["detail"], "note": fm.get("note"),
                       "kind_words": KIND_WORDS[fm["kind"]], "target": fm["target"]}
        moves.append({"id": qid, "n": int(qid[1:]), "question": q["text"], "marks": q["marks"], "named": q["named"],
                      "good": q["good_reads"], "cited": ci and {"url": ci["url"], "domain": ci["domain"],
                                                               "kind": ci["kind"]},
                      "status": status, "reach": reach, "reads": reads, "draft": draft, "earlier": earlier,
                      "history": history, "draft_failed": bool(cur and cur["status"] != "drafted"),
                      "kept_back": qid in sp["B"]})
    order = {"Waiting": 0, "Approved": 1, "Kept back": 2, "Draft failed": 3}
    moves.sort(key=lambda m: (order[m["status"]], m["n"]))
    near_zero = all(q["named"] == 0 for q in qw["questions"])
    start_rules = [l for l in (HERE / "rules" / "drafting.md").read_text().splitlines() if re.match(r"^\d+\. ", l)]
    data = {
        "week": week, "week_label": week_label(week), "dates": dates,
        "tools": [{"name": TOOL[t][0], "model": TOOL[t][1], "note": TOOL[t][2]} for t in qw.get("tools_counted", ["claude", "gpt"])],
        "questions": len(qw["questions"]), "reads_each": 3,
        "count": {"named": qw["answers_named"], "good": qw["answers_good"], "failed": qw["answers_failed"],
                  "not_named": not_named, "wordware": qw["wordware_named"]},
        "near_zero": near_zero,
        "findings": findings(wk, rd, len(qw["questions"])),
        "split": {"review": len(sp["A"]), "held": len(sp["B"])},
        "review": {"approved": sum(1 for d in dec.values() if d["decision"] == "approve"),
                   "changes": sum(1 for d in dec.values() if d["decision"] == "changes")},
        "decided_by": (j(wk / "decisions.json").get("decided_by", "person") if (wk / "decisions.json").exists() and dec else None),
        "moves": moves, "without_move": sum(1 for q in qw["questions"] if not q["gets_move"]),
        "rules": {"start": [re.sub(r"^\d+\. ", "", l) for l in start_rules],
                  "added": [{"number": a["number"], "rule": a["rule"], "from": a["from"], "also_from": a.get("also_from", []),
                             "applies_to": a["applies_to"]} for a in added]},
        "checks": {"reread": reread and {k: reread[k] for k in ("pool", "reread", "agreed", "misread")},
                   "reread_rows": reread and [{"answer": r["answer"], "code": r["code"], "jev": r["jev"],
                                               "settled": r["settled"], "misread": r["misread"]} for r in reread["rows"]],
                   "sites": sites and {"questions": sites["questions"], "skipped": sites["code_rule_misses"]},
                   "test": measure and {k: measure[k] for k in ("rules_added", "H", "P2", "validity", "draft_failures",
                                                                "yardstick_no_model", "kept_back_round1", "unsure")}},
    }
    return data, answers


def write(week):
    data, answers = build(week)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "week.json").write_text(json.dumps(data, indent=1, ensure_ascii=False))
    (OUT / "answers.json").write_text(json.dumps(answers, ensure_ascii=False))
    (OUT / "wording.json").write_text(json.dumps(json.loads((HERE / "wording.json").read_text())["page"], indent=1,
                                                 ensure_ascii=False))
    print(f"site/data written for {week}: {len(data['moves'])} moves")


def check(week):
    data, answers = build(week)
    same = (json.loads((OUT / "week.json").read_text()) == json.loads(json.dumps(data, ensure_ascii=False)) and
            json.loads((OUT / "answers.json").read_text()) == answers)
    print("build --check:", "the published data matches the saved run" if same else "MISMATCH")
    return 0 if same else 1


if __name__ == "__main__":
    wkarg = sys.argv[1]
    sys.exit(check(wkarg) if "--check" in sys.argv else write(wkarg) or 0)
