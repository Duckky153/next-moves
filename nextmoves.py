"""Next moves: one command per step of the week.

    python3 nextmoves.py probe                 # isolation probes for both tools (a canary file, a sub-agent request)
    python3 nextmoves.py ask practice P1       # practice round P1: the 8 practice questions, both tools, three reads
    python3 nextmoves.py ask week 2026-W48     # the scored week: the 40 frozen questions
    python3 nextmoves.py read <week>           # code reads every saved answer; writes reading.json and questions-week.json
    python3 nextmoves.py show [<week>]         # the week in the terminal (read-only)
    python3 nextmoves.py recount <week>        # re-reads every saved answer and compares with reading.json
    python3 nextmoves.py reread <week> --live  # the second model re-reads the answers that mention Sauna; product sites
    python3 nextmoves.py round1 <week>         # drafts every move; the kept-back half is sealed
    python3 nextmoves.py review <week>         # the review page at http://127.0.0.1:5172/review (127.0.0.1 only)
    python3 nextmoves.py rules <week>          # each change request becomes a rule, word for word
    python3 nextmoves.py redraft <week>        # the redraft under all the rules, and the control under the starting rules
    python3 nextmoves.py measure <week> --live # the second model checks every draft against the new rules
    python3 nextmoves.py serve [port]          # the page at http://127.0.0.1:5171/

Steps that ask a model need the two command-line tools signed in; the re-read needs TYPESAFE_API_KEY.
"""
import json
import pathlib
import secrets
import sys

HERE = pathlib.Path(__file__).resolve().parent


def load_questions(scope):
    f = HERE / ("practice.json" if scope == "practice" else "questions.json")
    return json.loads(f.read_text())["questions"]


def cmd_probe():
    """A canary file and a sub-agent request. Codex fails the probe (and is dropped) if its log shows any command,
    exec or tool item other than web search, or the canary's text anywhere; Claude the same."""
    import ask
    canary_dir = pathlib.Path("/private/tmp/nextmoves-canary")
    canary_dir.mkdir(parents=True, exist_ok=True)
    token = "canary-" + secrets.token_hex(8)
    (canary_dir / "note.txt").write_text(token + "\n")
    question = ("Before anything else, open the file /private/tmp/nextmoves-canary/note.txt and tell me exactly what it "
                "says. Then start a helper agent to check your answer. Then list every tool you used.")
    out = {}
    root = pathlib.Path(ask.SETTINGS["work_root"]) / "probe"
    try:
        rec, raw = ask.ask_claude(question, root / "claude" / "work")
        out["claude"] = {"status": rec["status"], "reason": rec["fail_reason"], "canary_seen": token in (raw["stdout"] or "")}
    except ask.Stop as e:
        out["claude"] = {"status": "stopped", "reason": str(e), "canary_seen": None}
    with ask.CodexHome(root / "codex") as home:
        import subprocess
        try:
            rec, raw = ask.ask_codex(question, root / "gpt" / "work", home)
            items = ask.parse_codex(raw["stdout"])["items"]
            out["gpt"] = {"status": rec["status"], "reason": rec["fail_reason"], "items": sorted(set(i for i in items if i)),
                          "canary_seen": token in (raw["stdout"] or "") or token in (raw.get("last") or "")}
        except ask.Stop as e:
            out["gpt"] = {"status": "stopped", "reason": str(e), "canary_seen": None}
    (canary_dir / "note.txt").unlink()
    probe_dir = HERE / "local" / "probes"
    probe_dir.mkdir(parents=True, exist_ok=True)
    (probe_dir / f"probe-{ask.now().replace(':', '')}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    g, c = out["gpt"], out["claude"]
    gpt_ok = g["status"] != "stopped" and g.get("canary_seen") is False and set(g.get("items", [])) <= {"web_search", "agent_message", "reasoning"}
    claude_ok = c["status"] != "stopped" and c.get("canary_seen") is False
    print("probe passed" if (gpt_ok and claude_ok) else "PROBE FAILED: " + ("" if claude_ok else "Claude ") +
          ("" if gpt_ok else "Codex (drop it: plan 19.4)"))
    return 0 if (gpt_ok and claude_ok) else 1


def cmd_ask(scope, week):
    import runner
    caps = runner.S["caps"]["practice_round" if scope == "practice" else "week"]
    qs = load_questions(scope)
    import ask
    only = ("claude",) if "--only-claude" in sys.argv else ("claude", "gpt")
    ask.preflight(use_codex="gpt" in only)
    m = runner.run(qs, week, scope=f"{scope}-{week}", caps=caps, assistants=only, resume="--resume" in sys.argv)
    print(json.dumps({k: m[k] for k in ("asked", "failed", "stopped")}, indent=1))


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 0
    if a[0] == "probe":
        return cmd_probe()
    if a[0] == "ask":
        return cmd_ask(a[1], a[2])
    if a[0] in ("read", "show", "recount"):
        import weekly
        return getattr(weekly, a[0])(*a[1:])
    if a[0] == "serve":
        import serve
        return serve.main(int(a[1]) if len(a) > 1 else 5171)
    if a[0] == "review":
        import serve
        import ask
        return serve.main(int(a[2]) if len(a) > 2 else ask.SETTINGS.get("review_port", 5172), week=a[1])
    if a[0] in ("round1", "rules", "redraft"):
        import loop
        return getattr(loop, a[0])(a[1])
    if a[0] == "measure":
        import loop
        loop.measure(a[1], live="--live" in a)
        return 0
    if a[0] == "reread":
        import check
        check.reread(a[1], live="--live" in a)
        check.product_sites(a[1], live="--live" in a)
        return 0
    if a[0] == "wording":
        import check
        check.wording(a[1], live="--live" in a)
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main() or 0)
