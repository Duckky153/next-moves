"""The week's reading by code, and read-only views of it in the terminal.

    read <week>      reads every saved answer; writes runs/<week>/reading.json, product-sites.json, questions-week.json
    recount <week>   reads every saved answer again and compares with reading.json (a test, not a score)
    show <week> [<question id>|rules]
"""
import json
import pathlib

import read as reader

HERE = pathlib.Path(__file__).resolve().parent


def answers(week):
    folder = HERE / "runs" / week / "answers"
    return [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))]


def questions_for(week):
    for f in ("questions.json", "practice.json"):
        p = HERE / f
        if p.exists():
            qs = json.loads(p.read_text())["questions"]
            ids = {a["question_id"] for a in answers(week)}
            if ids and ids <= {q["id"] for q in qs}:
                return qs
    return []


def reading_of(week):
    out = {}
    for a in answers(week):
        key = f"{a['question_id']}-{a['assistant']}-r{a['read']}"
        if a["status"] != "ok":
            out[key] = {"status": "failed", "fail_reason": a["fail_reason"]}
            continue
        r = reader.read_answer(a["answer_text"])
        out[key] = {"status": "ok", "named": r["named"], "wordware_named": r["wordware_named"],
                    "sauna_cited": r["sauna_cited"], "reasons": r["reasons"],
                    "mentions_sauna_or_wordware": r["mentions_sauna_or_wordware"],
                    "cited": [{k: c[k] for k in ("url", "domain", "kind", "text")} for c in r["cited"]]}
    return out


def mark(named, good):
    if good < 2:
        return "too few"
    if named == good:
        return "check"
    return "half" if named else "dash"


def counted_tools(week, qs):
    """Claude Code always counts; Codex counts only if it completed at least one full pass (every question has a
    saved record for that read number, ok or failed). Written before the run (plan 19.3)."""
    have = {(a["question_id"], a["assistant"], a["read"]) for a in answers(week)}
    tools = ["claude"]
    if any(all((q["id"], "gpt", n) in have for q in qs) for n in (1, 2, 3)):
        tools.append("gpt")
    return tools


def summarise(week, reading, product_domains):
    qs = questions_for(week)
    tools = counted_tools(week, qs)
    planned = 3 * len(tools)
    min_good = -(-2 * planned // 3)
    rows = []
    for q in qs:
        reads = []
        per = {"claude": [0, 0], "gpt": [0, 0]}
        wordware = cited_sauna = 0
        for assistant in tools:
            for n in (1, 2, 3):
                r = reading.get(f"{q['id']}-{assistant}-r{n}")
                if not r or r["status"] != "ok":
                    continue
                per[assistant][1] += 1
                per[assistant][0] += int(r["named"])
                wordware += int(r["wordware_named"])
                cited_sauna += int(r["sauna_cited"])
                reads.append((assistant, n, r))
        good = sum(v[1] for v in per.values())
        named = sum(v[0] for v in per.values())
        ranked = reader.cited_instead(reads, product_domains) or []
        ci = ranked[0] if ranked else None
        gets_move = good >= min_good and named * 2 < good
        rows.append({"id": q["id"], "text": q["text"], "group": q.get("group"), "good_reads": good, "named": named,
                     "marks": {a: mark(*per[a]) for a in per}, "per_assistant": per, "wordware_named": wordware,
                     "sauna_cited": cited_sauna, "cited_instead": ci, "candidates": ranked, "gets_move": gets_move,
                     "too_few_reads": good < min_good})
    return rows


def read(week):
    rd = reading_of(week)
    starting = json.loads((HERE / "rules" / "products.json").read_text())["names"]
    ok = [a for a in answers(week) if a["status"] == "ok"]
    sites = reader.product_sites(ok, starting)
    folder = HERE / "runs" / week
    (folder / "reading.json").write_text(json.dumps({"version": reader.VERSION, "reads": rd}, indent=1))
    ps = folder / "product-sites.json"
    if not ps.exists():
        names = set()
        for a in ok:
            names |= {n.strip() for n in reader.product_names_in(a["answer_text"]) if 2 < len(n.strip()) <= 30}
        ps.write_text(json.dumps({"version": reader.VERSION, "status": "computed, not yet looked over",
                                  "domains": sites, "names": sorted(names), "edits": []}, indent=1))
    domains = set(json.loads(ps.read_text())["domains"])
    rows = summarise(week, rd, domains)
    good = sum(r["good_reads"] for r in rows)
    named = sum(r["named"] for r in rows)
    out = {"week": week, "reading_version": reader.VERSION, "tools_counted": counted_tools(week, questions_for(week)),
           "answers_good": good, "answers_named": named,
           "answers_failed": sum(1 for v in rd.values() if v["status"] != "ok"),
           "wordware_named": sum(r["wordware_named"] for r in rows), "questions": rows}
    (folder / "questions-week.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"{week}: Sauna named in {named} of {good} good answers; {out['answers_failed']} failed reads; "
          f"{sum(r['gets_move'] for r in rows)} of {len(rows)} questions get a move; {len(domains)} product sites listed")
    return 0


def recount(week):
    saved = json.loads((HERE / "runs" / week / "reading.json").read_text())["reads"]
    fresh = reading_of(week)
    bad = [k for k in set(saved) | set(fresh) if saved.get(k) != fresh.get(k)]
    print(f"recount {week}: {len(fresh)} reads, {len(bad)} differ from reading.json (a test, not a score)")
    for k in sorted(bad)[:20]:
        print("  differs:", k)
    return 1 if bad else 0


def show(week, what=None):
    w = json.loads((HERE / "runs" / week / "questions-week.json").read_text())
    sym = {"check": "✓", "half": "◐", "dash": "─", "too few": "?"}
    if what is None:
        print(f"{week}: Sauna was named in {w['answers_named']} of {w['answers_good']} answers "
              f"({w['answers_failed']} failed reads not counted; Wordware named {w['wordware_named']} times).")
        print(f"{'id':5} {'Cl':2} {'GPT':3}  {'cited instead':34} question")
        for r in w["questions"]:
            ci = (r["cited_instead"] or {}).get("url", "none").replace("https://", "")[:34]
            print(f"{r['id']:5} {sym[r['marks']['claude']]:2} {sym[r['marks']['gpt']]:3}  {ci:34} {r['text']}")
        return 0
    r = next(x for x in w["questions"] if x["id"] == what)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    return 0
