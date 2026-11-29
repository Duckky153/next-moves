"""The correction loop for one week.

    round1 <week>    splits the questions that get a move into the review set and the kept-back set; opens each
                     cited-instead page once; drafts every move; kept-back drafts go to a sealed private folder
    rules <week>     after the decisions on the review set: each change request's rule, word for word, with the kinds it
                     applies to; locked as stage rules-<week>
    redraft <week>   the review set's changed moves and every kept-back move drafted again with all the rules, and every
                     kept-back move drafted once more with the starting rules only (the control); the two arms are
                     drafted move by move in a seeded order, and a stopped step resumes where it stopped
    measure <week>   OpenAI's model through Codex (no web search) checks every draft against every new rule that applies
                     to its kind, one draft per call, shuffled, with no round or arm in any request; the pass rules in
                     pass-rules.json are applied

A step that has written its output refuses to run again for that week unless given --reason "<why>", which is logged.
"""
import hashlib
import json
import pathlib
import random
import sys

import ask
import check
import draft
import jev_check
import lock

HERE = pathlib.Path(__file__).resolve().parent
START_RULES = HERE / "rules" / "drafting.md"
JQ = json.loads((HERE / "jev-questions.json").read_text())
PASS = HERE / "pass-rules.json"
REVIEW_SIZE = 10


def wk(week):
    return HERE / "runs" / week


def sealed(week):
    return HERE / "local" / "sealed" / week


def seed(label):
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16)


def is_practice(week):
    return week.startswith("P")


def caps(week):
    return ask.SETTINGS["caps"]["practice_round" if is_practice(week) else "week"]


def guard(week, step):
    """Refuse to overwrite a step's output without a logged reason."""
    marker = wk(week) / f".done-{step}"
    if marker.exists():
        reason = next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--reason" and i + 1 < len(sys.argv)), None)
        if not reason:
            raise SystemExit(f"{step} already ran for {week}; give --reason \"<why>\" to run it again (it is logged)")
        with (wk(week) / "reruns.log").open("a") as f:
            f.write(json.dumps({"t": ask.now(), "step": step, "reason": reason}) + "\n")


def done(week, step):
    (wk(week) / f".done-{step}").write_text(ask.now())


def drafts_made(week):
    return sum(ask.calls_made("draft", f"draft:{arm}-{week}") for arm in ("r1", "r2", "control"))


def load_week(week):
    w = json.loads((wk(week) / "questions-week.json").read_text())
    rd = json.loads((wk(week) / "reading.json").read_text())["reads"]
    qs = {q["id"]: q for q in json.loads((HERE / ("practice.json" if is_practice(week) else "questions.json")).read_text())["questions"]}
    chosen = check.chosen_cited(week)
    if chosen is None:
        raise SystemExit(f"run `nextmoves.py reread {week} --live` first: the cited-instead pages aren't checked yet")
    for q in w["questions"]:
        if q["id"] in chosen:
            q["cited_instead"] = chosen[q["id"]]
    return w, rd, qs


def reads_for(week, qid, rd):
    out = []
    for key, r in sorted(rd.items()):
        if key.startswith(qid + "-") and r["status"] == "ok":
            a = json.loads((wk(week) / "answers" / f"{key}.json").read_text())
            out.append((key, a, r))
    return out


def product_names(week):
    names = set(json.loads((HERE / "rules" / "products.json").read_text())["names"])
    ps = wk(week) / "product-sites.json"
    if ps.exists():
        names |= set(json.loads(ps.read_text()).get("names", []))
    return sorted(n for n in names if n.lower() != "sauna")


def split(week, qids):
    order = sorted(qids)
    random.Random(seed(f"next-moves|{week}|split")).shuffle(order)
    size = min(REVIEW_SIZE, len(order) // 2)
    out = {"seed": f"next-moves|{week}|split", "A": sorted(order[:size]), "B": sorted(order[size:])}
    (wk(week) / "split.json").write_text(json.dumps(out, indent=1))
    return out


def fp(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def save_move(path, res):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(res, indent=1, ensure_ascii=False))


def round1(week):
    guard(week, "round1")
    w, rd, qs = load_week(week)
    movers = [r["id"] for r in w["questions"] if r["gets_move"]]
    sp = json.loads((wk(week) / "split.json").read_text()) if (wk(week) / "split.json").exists() else split(week, movers)
    lock.add_if_missing(f"split-{week}", [f"runs/{week}/split.json"])
    inv = draft.inventory()
    op = wk(week) / "outside-pages.json"
    outside = json.loads(op.read_text()) if op.exists() else {}
    for r in w["questions"]:
        if r["gets_move"] and r.get("cited_instead"):
            draft.open_outside(r["cited_instead"]["url"], outside)
    op.write_text(json.dumps(outside, indent=1))
    rules_text = START_RULES.read_text()
    names = product_names(week)
    sp_file = wk(week) / "sealed-r1.json"
    seal = json.loads(sp_file.read_text())["fingerprints"] if sp_file.exists() else {}
    for qid in movers:
        path = (sealed(week) / "r1" / f"{qid}.json") if qid in sp["B"] else (wk(week) / "moves" / "r1" / f"{qid}.json")
        if path.exists():
            continue
        if drafts_made(week) >= caps(week)["drafts"]:
            raise SystemExit("drafting cap reached; stopped")
        qrow = next(x for x in w["questions"] if x["id"] == qid)
        try:
            res, prompt = draft.draft_one(qs[qid], qrow, reads_for(week, qid, rd), rules_text, inv, outside, names, f"r1-{week}")
        except ask.ModelStop as e:
            raise SystemExit(f"round 1 stopped at {qid}: {e}. Run round1 again to resume.")
        res.update({"question_id": qid, "round": 1, "rules": "start"})
        save_move(path, res)
        if qid in sp["B"]:
            seal[qid] = fp(res)
            sp_file.write_text(json.dumps({"note": "Fingerprints of the kept-back round-1 drafts, sealed until the new "
                                                   "rules are locked.", "fingerprints": seal}, indent=1))
        print(qid, "review set" if qid in sp["A"] else "kept back (sealed)", res["status"])
    done(week, "round1")
    return 0


def decisions(week):
    p = wk(week) / "decisions.json"
    return json.loads(p.read_text()) if p.exists() else {"decisions": {}}


def rules(week):
    guard(week, "rules")
    sp = json.loads((wk(week) / "split.json").read_text())
    dec = decisions(week)["decisions"]
    drafted = [q for q in sp["A"] if (wk(week) / "moves" / "r1" / f"{q}.json").exists()
               and json.loads((wk(week) / "moves" / "r1" / f"{q}.json").read_text())["status"] == "drafted"]
    missing = [q for q in drafted if q not in dec]
    if missing:
        raise SystemExit(f"waiting for decisions on {missing}")
    start_n = max(int(l.split(".")[0]) for l in START_RULES.read_text().splitlines() if l[:1].isdigit())
    added, n = [], start_n
    for qid in sorted(dec):
        d = dec[qid]
        if d["decision"] != "changes":
            continue
        applies = d.get("applies_to") or ["all"]
        same = next((a for a in added if a["rule"] == d["reason"].strip() and a["applies_to"] == applies), None)
        if same:  # the same words for the same kinds, from another move: one rule, not a copy
            same.setdefault("also_from", []).append(qid)
            continue
        n += 1
        added.append({"number": n, "rule": d["reason"].strip(), "from": qid, "decided_at": d["at"],
                      "applies_to": applies,
                      "question": JQ["compliance_template"].replace("{rule}", d["reason"].strip())})
    out = {"week": week, "start_rules_sha": hashlib.sha256(START_RULES.read_bytes()).hexdigest()[:16], "added": added}
    (wk(week) / "rules-added.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    files = ["rules/drafting.md", f"runs/{week}/split.json", f"runs/{week}/rules-added.json"]
    if (wk(week) / "decisions.json").exists():
        files.insert(1, f"runs/{week}/decisions.json")
    lock.add_if_missing(f"rules-{week}", files)
    done(week, "rules")
    print(f"{len(added)} rules added from change requests; locked as rules-{week}")
    return 0


def rules_text_with(week):
    added = json.loads((wk(week) / "rules-added.json").read_text())["added"]
    text = START_RULES.read_text()
    if added:
        def kinds(a):
            return "every kind of move" if "all" in a["applies_to"] else ", ".join(a["applies_to"]) + " moves"
        text += "\n## Rules from change requests\n\n" + "\n".join(
            f"{a['number']}. {a['rule']} (applies to {kinds(a)})" for a in added) + "\n"
    return text


def redraft(week):
    if lock.check() != 0 or f"rules-{week}" not in lock.load()["stages"]:
        raise SystemExit(f"the rules aren't locked for {week}; run rules first")
    w, rd, qs = load_week(week)
    sp = json.loads((wk(week) / "split.json").read_text())
    dec = decisions(week)["decisions"]
    inv = draft.inventory()
    outside = json.loads((wk(week) / "outside-pages.json").read_text())
    names = product_names(week)
    new_rules, start = rules_text_with(week), START_RULES.read_text()
    jobs = [(q, "r2") for q in sp["A"] if dec.get(q, {}).get("decision") == "changes"]
    for q in sp["B"]:
        arms = [(q, "r2"), (q, "control")]
        random.Random(seed(f"next-moves|{week}|arm|{q}")).shuffle(arms)
        jobs += arms
    for qid, rnd in jobs:
        path = (sealed(week) / "control" / f"{qid}.json") if rnd == "control" else (wk(week) / "moves" / "r2" / f"{qid}.json")
        if path.exists():
            continue
        if drafts_made(week) >= caps(week)["drafts"]:
            raise SystemExit("drafting cap reached; stopped")
        qrow = next(x for x in w["questions"] if x["id"] == qid)
        try:
            res, prompt = draft.draft_one(qs[qid], qrow, reads_for(week, qid, rd), start if rnd == "control" else new_rules,
                                          inv, outside, names, f"{rnd}-{week}")
        except ask.ModelStop as e:
            raise SystemExit(f"redraft stopped at {qid} ({rnd}): {e}. Run redraft again to resume.")
        res.update({"question_id": qid, "round": 2 if rnd == "r2" else "control",
                    "rules": "start" if rnd == "control" else "start+added"})
        save_move(path, res)
        print(qid, rnd, res["status"])
    for sub in ("r1", "control"):
        dst = wk(week) / "moves" / sub
        dst.mkdir(parents=True, exist_ok=True)
        for f in (sealed(week) / sub).glob("*.json"):
            (dst / f.name).write_text(f.read_text())
    done(week, "redraft")
    return 0


QUESTION_TEXT = {}


def question_text(qid):
    if not QUESTION_TEXT:
        for f in ("questions.json", "practice.json"):
            for q in json.loads((HERE / f).read_text())["questions"]:
                QUESTION_TEXT[q["id"]] = q["text"]
    return QUESTION_TEXT.get(qid, "")


def draft_text(res):
    m = res["move"]
    return (f"Question it answers: {question_text(res['question_id'])}\nKind: {m['kind']}\nTarget: {m['target']}\n"
            f"Headline: {m['headline']}\nDetail: {m['detail']}\nCurrent line: {m.get('current_line') or ''}\n"
            f"Note: {m.get('note') or ''}")


def applies(rule, kind):
    return "all" in rule["applies_to"] or kind in rule["applies_to"]


def measure(week, live=False):
    guard(week, "measure")
    added = json.loads((wk(week) / "rules-added.json").read_text())["added"]
    sp = json.loads((wk(week) / "split.json").read_text())
    pr = json.loads(PASS.read_text())
    items = []
    for arm in ("r1", "r2", "control"):
        for f in sorted((wk(week) / "moves" / arm).glob("*.json")):
            res = json.loads(f.read_text())
            items.append({"arm": arm, "qid": res["question_id"], "res": res})
    random.Random(seed(f"next-moves|{week}|compliance")).shuffle(items)
    graded, missing = [], False
    import grade
    home = None
    if live:
        ask.preflight(use_codex=True)
        home = ask.CodexHome(pathlib.Path(ask.SETTINGS["work_root"]) / week / "codex-grade").__enter__()
    try:
        for it in items:
            if it["res"]["status"] != "drafted":
                continue
            kind = it["res"]["move"]["kind"]
            rules_here = [{"id": f"rule_{a['number']}", "rule": a["rule"]} for a in added if applies(a, kind)]
            rid = hashlib.sha256(f"{week}|{it['arm']}|{it['qid']}".encode()).hexdigest()[:12]
            if not rules_here:
                graded.append({"id": rid, "arm": it["arm"], "qid": it["qid"], "kind": kind, "verdicts": {}})
                continue
            if live and ask.calls_made("grade", f"grade:{week}") >= caps(week)["jev_compliance"]:
                raise SystemExit("grading cap reached; stopped")
            try:
                verdicts, rec = grade.grade(draft_text(it["res"]), rules_here, rid, home, live, week)
            except ask.ModelStop as e:
                raise SystemExit(f"measure stopped: {e}. Run measure again to resume; saved grades are reused.")
            if verdicts is None:
                missing = True
                continue
            graded.append({"id": rid, "arm": it["arm"], "qid": it["qid"], "kind": kind, "verdicts": verdicts})
    finally:
        if home:
            home.__exit__(None, None, None)
    if missing:
        print("some grades aren't saved; run measure with --live")
        return None

    def g(arm, qid):
        return next((x for x in graded if x["arm"] == arm and x["qid"] == qid), None)

    def breaks(x):
        return any(v == "no" for v in x["verdicts"].values())

    pairs = [q for q in sp["B"] if g("control", q) and g("r2", q)]
    same = [q for q in pairs if g("control", q)["kind"] == g("r2", q)["kind"]]
    b_ctrl = sum(breaks(g("control", q)) for q in same)
    b_new = sum(breaks(g("r2", q)) for q in same)
    testable = len(same) >= pr["H"]["min_moves"] and b_ctrl >= pr["H"]["min_control_breaks"]
    own = []
    for a in added:
        for q in [a["from"]] + a.get("also_from", []):  # every move with a change request (pass-rules P2)
            x1, x2 = g("r1", q), g("r2", q)
            r2v = x2 and x2["verdicts"].get(f"rule_{a['number']}")
            changed_kind = bool(x1 and x2 and x1["kind"] != x2["kind"])
            own.append({"rule": a["number"], "from": q, "r1": x1 and x1["verdicts"].get(f"rule_{a['number']}"),
                        "r2": "changed kind" if changed_kind and r2v is None else r2v, "changed_kind": changed_kind,
                        "redraft_failed": bool(not x2 and (wk(week) / "moves" / "r2" / f"{q}.json").exists())})
    followed = sum(1 for o in own if o["r2"] == "yes")
    scored = [o for o in own if o["r2"] in ("yes", "no", "unsure", "not read")]

    def first_fail(arm, qids):
        return sum(1 for it in items if it["arm"] == arm and it["qid"] in qids and it["res"].get("attempts")
                   and it["res"]["attempts"][0]["fails"])

    failed = {arm: sum(1 for it in items if it["arm"] == arm and it["res"]["status"] != "drafted")
              for arm in ("r1", "r2", "control")}
    kinds = {arm: {} for arm in ("r2", "control")}
    for q in pairs:
        for arm in kinds:
            k = g(arm, q)["kind"]
            kinds[arm][k] = kinds[arm].get(k, 0) + 1
    result = {"week": week, "rules_added": len(added), "graded": len(graded),
              "H": {"paired_moves": len(same), "all_pairs": len(pairs), "kind_switches": len(pairs) - len(same),
                    "control_breaking": b_ctrl, "new_breaking": b_new,
                    "all_pairs_control_breaking": sum(breaks(g("control", q)) for q in pairs),
                    "all_pairs_new_breaking": sum(breaks(g("r2", q)) for q in pairs),
                    "testable": testable,
                    "passed": testable and b_new * pr["H"]["max_ratio_den"] <= b_ctrl * pr["H"]["max_ratio_num"]},
              "kinds_by_arm": kinds,
              "draft_failures": failed,
              "yardstick_no_model": {"first_attempt_failed_checks": {"r2": first_fail("r2", pairs),
                                                                      "control": first_fail("control", pairs)},
                                     "on_pairs": len(pairs)},
              "P2": {"followed": followed, "of": len(scored), "changed_kind": sum(o["changed_kind"] for o in own),
                     "applicable": len(own) > 0,
                     "passed": (len(scored) > 0 and followed * pr["P2"]["den"] >= len(scored) * pr["P2"]["num"])
                     if own else None},
              "validity": {"breaks_own_rule_r1": sum(1 for o in own if o["r1"] == "no"), "of": len(own)},
              "kept_back_round1": {"breaking": sum(breaks(g("r1", q)) for q in sp["B"] if g("r1", q)),
                                   "drafts": sum(1 for q in sp["B"] if g("r1", q))},
              "unsure": sum(1 for x in graded for v in x["verdicts"].values() if v == "unsure"),
              "not_read": sum(1 for x in graded for v in x["verdicts"].values() if v == "not read"),
              "own": own, "grades": graded}
    (wk(week) / "measure.json").write_text(json.dumps(result, indent=1))
    done(week, "measure")
    print(json.dumps({k: result[k] for k in ("rules_added", "graded", "H", "kinds_by_arm", "draft_failures",
                                             "yardstick_no_model", "P2", "validity", "kept_back_round1", "unsure",
                                             "not_read")}, indent=1))
    return result
