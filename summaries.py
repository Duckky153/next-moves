"""Prints every number the README states, from the saved run files only. No model, no network.

    python3 summaries.py 2026-W48
"""
import collections
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def j(p):
    p = pathlib.Path(p)
    return json.loads(p.read_text()) if p.exists() else None


def main(week):
    wk = HERE / "runs" / week
    qw = j(wk / "questions-week.json")
    rd = j(wk / "reading.json")["reads"]
    ans = [j(p) for p in sorted((wk / "answers").glob("*.json"))]
    print(f"Week {week}")
    print(f"  questions: {len(qw['questions'])}; tools counted: {', '.join(qw['tools_counted'])}")
    print(f"  answers: {len(ans)} saved, {qw['answers_good']} good, {qw['answers_failed']} failed")
    fails = collections.Counter(f"{a['assistant']}: {a['fail_reason']}" for a in ans if a["status"] != "ok")
    for k, v in sorted(fails.items()):
        print(f"    failed, {k}: {v}")
    print(f"  Sauna named: {qw['answers_named']} of {qw['answers_good']}")
    for t in qw["tools_counted"]:
        good = sum(1 for k, r in rd.items() if f"-{t}-" in k and r["status"] == "ok")
        named = sum(1 for k, r in rd.items() if f"-{t}-" in k and r["status"] == "ok" and r["named"])
        print(f"    {t}: {named} of {good}")
    print(f"  Wordware named: {qw['wordware_named']}; a sauna.ai page cited: "
          f"{sum(1 for r in rd.values() if r['status'] == 'ok' and r['sauna_cited'])}")
    kinds = collections.Counter(c["kind"] for r in rd.values() if r["status"] == "ok" for c in r["cited"])
    print("  cited links by kind: " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()))
    print(f"  questions with a move: {sum(q['gets_move'] for q in qw['questions'])}")
    rr = j(wk / "check" / "reread.json")
    if rr:
        print(f"  re-read: {rr['reread']} of {rr['pool']} qualifying answers; agreed {rr['agreed']}; misread {rr['misread']}")
    ps = j(wk / "check" / "product-sites.json")
    if ps:
        print(f"  company pages the code rule missed (skipped by the check): {ps['code_rule_misses']}")
    sp = j(wk / "split.json")
    if sp:
        print(f"  review set: {len(sp['A'])}; kept back: {len(sp['B'])}")
    dec = j(wk / "decisions.json")
    if dec:
        c = collections.Counter(d["decision"] for d in dec["decisions"].values())
        print(f"  decisions: approved {c.get('approve', 0)}, changes requested {c.get('changes', 0)}")
    m = j(wk / "measure.json")
    if m:
        print(f"  rules added: {m['rules_added']}")
        print(f"  H: {json.dumps(m['H'])}")
        print(f"  P2: {json.dumps(m['P2'])}; validity: {json.dumps(m['validity'])}")
        print(f"  draft failures: {json.dumps(m['draft_failures'])}; yardstick: {json.dumps(m['yardstick_no_model'])}")
    costs = j(wk / "costs.json")  # copied from the private call and spend logs when the week closed
    if costs:
        lp = costs["list_price_usd"]
        print(f"  calls: {json.dumps(costs['calls'])}")
        print(f"  Claude list-price equivalent (not a bill): asks ${lp.get('claude_ask', 0):.2f}, drafts ${lp.get('draft', 0):.2f}, "
              f"together ${sum(lp.values()):.2f}")
        jv = costs["jev_whole_build"]
        print(f"  Jev, whole build: {jv['input_tokens']} input tokens, ${jv['usd']:.4f} (cap ${jv['cap_usd']:.2f})")
    if m:
        own = m.get("own", [])
        followed = sum(1 for o in own if o["r2"] == "yes")
        failed = sum(1 for o in own if o.get("redraft_failed"))
        same = sum(1 for o in own if o["r2"] in ("yes", "no", "unsure", "not read"))
        print(f"  graded drafts: {m['graded']}; kept-back first drafts breaking a new rule: "
              f"{m['kept_back_round1']['breaking']} of {m['kept_back_round1']['drafts']}")
        print(f"  own rule: {followed} of {same} same-kind redrafts followed; changed kind {sum(o['changed_kind'] for o in own)}; "
              f"redraft failed {failed}; counting the failed redraft: {followed} of {same + failed}")
    start = [l for l in (HERE / "rules" / "drafting.md").read_text().splitlines() if l[:1].isdigit()]
    print(f"  starting drafting rules: {len(start)}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2026-W48")
