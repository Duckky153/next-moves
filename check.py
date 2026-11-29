"""The second model's checks (TypeSafe's Jev), and the third reader that settles any difference.

- reread <week>: every good answer the code marked named, or whose text holds "sauna" or "wordware", or that links a
  sauna.ai page, up to 24 chosen by a seeded draw. Jev answers two yes-or-no questions without seeing the code's marks.
- product sites <week>: for each question's cited-instead page, is it the website of a product the answer names?
- wording: the leading-wording read of the questions before they are frozen.
A difference, an unsure answer or a broken reply goes to the settler: Claude Opus with no tools, given only
rules/reading.md and the answer. Pass rules are in pass-rules.json.
"""
import hashlib
import json
import pathlib
import random
import re

import ask
import jev_check
import read as reader

HERE = pathlib.Path(__file__).resolve().parent
JQ = json.loads((HERE / "jev-questions.json").read_text())
YES, NO = JQ["bars"]["yes"], JQ["bars"]["no"]


def body(state, questions):
    return {"model": jev_check.MODEL, "state": state,
            "questions": {k: {"type": "noul", "instructions": v} for k, v in questions.items()}}


def verdict(a, b, qid):
    if a is None or b is None:
        return "not read"
    x, y = a["answers"][qid]["noul"], b["answers"][qid]["noul"]
    if min(x, y) >= YES:
        return "yes"
    if max(x, y) <= NO:
        return "no"
    return "unsure"


def seed(label):
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16)


def no_links(text):
    return reader.MD_LINK.sub(lambda m: "" if m.group(1) else m.group(2), text or "")


SETTLE_SCHEMA = json.dumps({
    "type": "object", "additionalProperties": False, "required": ["named", "wordware", "rule", "reason"],
    "properties": {"named": {"enum": ["yes", "no"]}, "wordware": {"enum": ["yes", "no"]},
                   "rule": {"type": "string", "maxLength": 20}, "reason": {"type": "string", "maxLength": 200}}})
SETTLE_SITE_SCHEMA = json.dumps({
    "type": "object", "additionalProperties": False, "required": ["product_site", "reason"],
    "properties": {"product_site": {"enum": ["yes", "no"]}, "reason": {"type": "string", "maxLength": 200}}})


def settle(prompt, schema, live):
    """The third reader. Its answer is saved by the prompt's fingerprint and replayed, so a page rebuilt from saved
    files gives the same result. Returns the answer, None if it gave none, or "stopped" if the step had to stop."""
    key = hashlib.sha256((prompt + schema).encode()).hexdigest()[:20]
    path = HERE / "answers" / "settle" / f"{key}.json"
    if path.exists():
        return json.loads(path.read_text())["answer"]
    if not live:
        return "stopped"
    cfg = ask.SETTINGS["settler"]
    system = (HERE / "prompts" / "settle-system.txt").read_text().strip()
    work = pathlib.Path(ask.SETTINGS["work_root"]) / "settle" / key
    try:
        so, meta = ask.claude_structured(cfg["model"], cfg["effort"], system, schema, prompt, cfg["timeout_s"], work,
                                         "settle:settle")
    except ask.ModelStop:
        return "stopped"
    if so:
        ask.privacy_check({"answer_text": json.dumps(so), "search": {"queries": [], "results": []}})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"answer": so, "models": meta["models"]}, indent=1))
    return so


def pick(week):
    rd = json.loads((HERE / "runs" / week / "reading.json").read_text())["reads"]
    pool = []
    for key, r in sorted(rd.items()):
        if r["status"] == "ok" and (r["named"] or r["mentions_sauna_or_wordware"] or r["sauna_cited"]):
            pool.append(key)
    random.Random(seed(f"next-moves|{week}|reread")).shuffle(pool)
    return sorted(pool[:24]), len(pool)


def answer_text(week, key):
    return json.loads((HERE / "runs" / week / "answers" / f"{key}.json").read_text())["answer_text"]


def reread(week, live=False):
    rd = json.loads((HERE / "runs" / week / "reading.json").read_text())["reads"]
    keys, pool = pick(week)
    rules_text = (HERE / "rules" / "reading.md").read_text()
    rows = []
    for key in keys:
        text = answer_text(week, key)
        b = body({"answer": no_links(text)}, JQ["reread"])
        a1, a2, meta = jev_check.two_reads(b, f"{JQ['version']}/{week}/reread", key, f"reread-{week}", live)
        code = {"sauna_named": rd[key]["named"], "wordware_named": rd[key]["wordware_named"]}
        row = {"answer": key, "code": code, "jev": {}, "settled": {}, "misread": {}}
        for qid in ("sauna_named", "wordware_named"):
            v = verdict(a1, a2, qid)
            row["jev"][qid] = v
            agrees = (v == "yes") == code[qid] and v in ("yes", "no")
            row["misread"][qid] = False
            if not agrees:
                row["settled"][qid] = "pending"
        if any(v == "pending" for v in row["settled"].values()):
            so = settle(f"RULES:\n{rules_text}\n\nANSWER (links shown in full):\n{text}\n\nUnder these rules, is Sauna "
                        f"named in this answer, and is Wordware named? Give the rule number that decides it.",
                        SETTLE_SCHEMA, live)
            for qid, field in (("sauna_named", "named"), ("wordware_named", "wordware")):
                if row["settled"].get(qid) == "pending":
                    if so == "stopped":
                        row["settled"][qid] = "not settled (stopped)"
                    elif so is None:
                        row["settled"][qid] = "not settled"
                        row["misread"][qid] = True
                    else:
                        settled_yes = so[field] == "yes"
                        row["settled"][qid] = {"answer": so[field], "rule": so["rule"], "reason": so["reason"]}
                        row["misread"][qid] = settled_yes != code[qid]
        rows.append(row)
    if not live and any(v == "not settled (stopped)" for r in rows for v in r["settled"].values()):
        print("re-read: some differences need the settler; run with --live")
        return None
    result = {"week": week, "questions": JQ["version"], "pool": pool, "reread": len(rows),
              "agreed": sum(1 for r in rows if not r["settled"]),
              "misread": {q: sum(1 for r in rows if r["misread"].get(q)) for q in ("sauna_named", "wordware_named")},
              "rows": rows}
    out = HERE / "runs" / week / "check"
    out.mkdir(parents=True, exist_ok=True)
    (out / "reread.json").write_text(json.dumps(result, indent=1))
    print(f"re-read {week}: {result['reread']} of {pool} qualifying answers; agreed on {result['agreed']}; "
          f"misread {result['misread']}")
    return result


def product_sites(week, live=False):
    """For each question that gets a move, the cited-instead page is the top candidate (by code's order) that the code
    rule doesn't mark as a product site and that is not judged a company's own site: Jev yes on both reads skips it,
    Jev no keeps it, anything else goes to the settler, who sees the address and the answer. Up to four candidates.
    The choice is saved in check/product-sites.json, which round1 and build.py read; the reading step never touches
    it. A run without --live uses only saved answers and writes nothing if any are missing."""
    w = json.loads((HERE / "runs" / week / "questions-week.json").read_text())
    rd = json.loads((HERE / "runs" / week / "reading.json").read_text())["reads"]
    rules_text = (HERE / "rules" / "reading.md").read_text()
    rows, missing = [], False
    for q in w["questions"]:
        if not q.get("gets_move"):
            continue
        chosen, skipped = None, []
        for cand in (q.get("candidates") or [])[:4]:
            key = next((k for k, r in sorted(rd.items()) if k.startswith(q["id"] + "-") and r["status"] == "ok"
                        and any(c["url"] == cand["url"] for c in r["cited"])), None)
            if not key:
                continue
            if cand["kind"] in ("reddit", "youtube", "forum", "social", "wikipedia"):
                chosen = dict(cand, check={"jev": "community page, not asked"})
                break
            text = no_links(answer_text(week, key))
            b = body({"address": cand["url"], "answer": text}, JQ["product_site"])
            a1, a2, meta = jev_check.two_reads(b, f"{JQ['version']}/{week}/sites", f"{q['id']}-{fp(cand['url'])}",
                                               f"sites-{week}", live)
            if meta.get("missing"):
                missing = True
                break
            v = verdict(a1, a2, "is_product_site")
            entry = {"url": cand["url"], "jev": v}
            if v in ("unsure", "not read"):
                so = settle(f"RULES:\n{rules_text}\n\nADDRESS: {cand['url']}\n\nANSWER:\n{text}\n\nIs this address a page "
                            f"on the website of a company that makes or sells a software product or service (its product, "
                            f"help, blog or resources pages)? News sites, magazines, review sites, independent blogs, forums "
                            f"and video sites are not.", SETTLE_SITE_SCHEMA, live)
                if so == "stopped":
                    missing = True
                    break
                entry["settled"] = so if so else "not settled"
                company = (not so) or so["product_site"] == "yes"
            else:
                company = v == "yes"
            if company:
                skipped.append(entry)
                continue
            chosen = dict(cand, check=entry)
            break
        rows.append({"question": q["id"], "chosen": chosen, "skipped": skipped})
    if missing:
        print(f"product sites {week}: some checks aren't saved yet; run with --live. Nothing written.")
        return None
    result = {"week": week, "rule": "R19 and the second model's check (plan section 20)", "questions": len(rows),
              "code_rule_misses": sum(len(r["skipped"]) for r in rows), "rows": rows}
    out = HERE / "runs" / week / "check"
    out.mkdir(parents=True, exist_ok=True)
    (out / "product-sites.json").write_text(json.dumps(result, indent=1))
    print(f"product sites {week}: {len(rows)} questions; the code rule missed {result['code_rule_misses']} company "
          f"pages, which were skipped")
    return result


def chosen_cited(week):
    """The cited-instead page per question after the check, or None if the check hasn't run."""
    p = HERE / "runs" / week / "check" / "product-sites.json"
    if not p.exists():
        return None
    return {r["question"]: r["chosen"] for r in json.loads(p.read_text())["rows"]}


def fp(s):
    return hashlib.sha256(s.encode()).hexdigest()[:10]


def wording(path, live=False):
    data = json.loads(pathlib.Path(path).read_text())
    rows = []
    for q in data["questions"]:
        b = body({"question": q["text"]}, JQ["question_wording"])
        a1, a2, meta = jev_check.two_reads(b, f"{JQ['version']}/wording/{data.get('version', 'v')}", q["id"],
                                           "wording", live)
        rows.append({"id": q["id"], "text": q["text"], "leading": verdict(a1, a2, "leading"),
                     "reads": [a1 and a1["answers"]["leading"]["noul"], a2 and a2["answers"]["leading"]["noul"]]})
    for r in rows:
        print(f"{r['id']:4} {r['leading']:8} {r['reads']} {r['text']}")
    return rows
