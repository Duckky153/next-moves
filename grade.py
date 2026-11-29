"""The rule check for drafts: OpenAI's model through Codex (a different company from the drafter), with no web search,
read-only, apps and the other features off, from the run's throwaway Codex home. One draft per call; the rules that
apply to its kind, in a shuffled order; no round, arm, date or question id in the request. It answers each rule with
follows yes or no and one short reason, as JSON to a schema. Every answer is saved by the request's fingerprint and
replayed, so the numbers can be rebuilt with no model.
"""
import hashlib
import json
import pathlib
import random
import time

import ask

HERE = pathlib.Path(__file__).resolve().parent
INSTRUCTIONS = (HERE / "prompts" / "grade.txt").read_text()
SCHEMA_PATH = HERE / "schema" / "grade.json"
SAVED = HERE / "answers" / "grade"


def request(draft_text, rules, seed_label):
    order = list(rules)
    random.Random(int(hashlib.sha256(seed_label.encode()).hexdigest()[:16], 16)).shuffle(order)
    lines = "\n".join(f"{r['id']}: {r['rule']}" for r in order)
    return INSTRUCTIONS.replace("{rules}", lines).replace("{draft}", draft_text)


def grade(draft_text, rules, seed_label, home, live, week):
    """Returns {rule id: "yes"|"no"|"not read"} and the saved record. rules: [{"id", "rule"}]."""
    prompt = request(draft_text, rules, seed_label)
    key = hashlib.sha256(prompt.encode()).hexdigest()[:20]
    path = SAVED / week / f"{key}.json"
    if path.exists():
        rec = json.loads(path.read_text())
        return rec["verdicts"], rec
    if not live:
        return None, {"missing": True}
    cfg = ask.SETTINGS["assistants"]["gpt"]
    work = pathlib.Path(ask.SETTINGS["work_root"]) / week / f"grade-{key}" / "work"
    work.mkdir(parents=True, exist_ok=True)
    last = work.parent / "last.txt"
    cmd = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
           "-s", "read-only", "-C", str(work), "-m", cfg["model"], "-c", f"model_reasoning_effort={cfg['effort']}",
           "--color", "never", "--output-schema", str(SCHEMA_PATH), "-o", str(last)]
    for f in cfg["disable"]:
        cmd += ["--disable", f]
    cmd += ["-"]
    env = {"PATH": ask.PATH, "HOME": str(home.home), "CODEX_HOME": str(home.codex_home), "LANG": "en_US.UTF-8",
           "TERM": "dumb", "TZ": "UTC"}
    t0 = time.time()
    code, out, err, timed_out = ask.run(cmd, prompt, env, work, cfg["timeout_s"])
    home.after_read()
    p = ask.parse_codex(out)
    limited = bool(ask.LIMIT_TEXT.search((err or "") + " " + " ".join(p["messages"])))
    ask.log_call({"t": ask.now(), "kind": "grade", "scope": f"grade:{week}", "outcome": "ok" if p["answer"] else "failed",
                  "reason": "limit" if limited else None, "ms": int((time.time() - t0) * 1000), "usage": p["usage"]})
    if limited:
        raise ask.ModelStop("usage limit")
    extra = [i for i in p["items"] if i not in ("agent_message", "reasoning")]
    if extra:
        raise ask.Stop(f"Codex used an item outside the allowed set while grading: {sorted(set(extra))}")
    if timed_out or code != 0 or not p["answer"]:
        raise ask.ModelStop(f"grading failed (exit {code})")
    try:
        data = json.loads(p["answer"])
        got = {v["rule"]: v for v in data["verdicts"]}
        verdicts = {r["id"]: (got[r["id"]]["follows"] if r["id"] in got and got[r["id"]]["follows"] in ("yes", "no")
                              else "not read") for r in rules}
        reasons = {r["id"]: got.get(r["id"], {}).get("why", "") for r in rules}
    except (ValueError, KeyError, TypeError):
        verdicts, reasons = {r["id"]: "not read" for r in rules}, {}
    ask.privacy_check({"answer_text": json.dumps(reasons), "search": {"queries": [], "results": []}})
    rec = {"request_sha": key, "model_requested": cfg["model"], "verdicts": verdicts, "reasons": reasons}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return verdicts, rec
