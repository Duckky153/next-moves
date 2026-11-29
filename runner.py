"""Runs the asks for a set of questions: three passes over a seeded shuffle, the two assistants in parallel (one call at a
time each), caps counted per run, a failed read retried once at the end of its pass, a resume that asks only what is
missing. Writes one public record per read to runs/<week>/answers/ and the raw output to local/raw/<week>/.
"""
import hashlib
import json
import pathlib
import random
import threading
import time

import ask
import privacy

HERE = pathlib.Path(__file__).resolve().parent
S = ask.SETTINGS

PUBLIC_FIELDS = ("question_id", "question_sha", "assistant", "read", "asked_at", "finished_at", "duration_ms", "tool",
                 "tool_version", "model_requested", "models_reported", "models_note", "effort", "instruction_sha",
                 "system_sha", "status", "fail_reason", "answer_text", "search", "usage", "raw_sha256", "privacy")


def seed(label):
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16)


def tool_versions():
    import subprocess
    out = {}
    for name, cmd in (("claude", ["claude", "--version"]), ("gpt", ["codex", "--version"])):
        try:
            out[name] = subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception:
            out[name] = None
    return out


def answer_path(week, qid, assistant, n):
    return HERE / "runs" / week / "answers" / f"{qid}-{assistant}-r{n}.json"


def save(week, q, assistant, n, rec, raw, versions):
    raw_dir = HERE / "local" / "raw" / week
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_text = json.dumps(raw)
    (raw_dir / f"{q['id']}-{assistant}-r{n}.json").write_text(raw_text)
    rec = dict(rec)
    rec.update({"question_id": q["id"], "question_sha": ask.sha(q["text"])[:16], "assistant": assistant, "read": n,
                "tool_version": versions.get(assistant), "instruction_sha": ask.sha(ask.ASK)[:16],
                "system_sha": ask.sha(ask.CLAUDE_SYSTEM)[:16] if assistant == "claude" else None,
                "raw_sha256": ask.sha(raw_text)[:16]})
    if rec["status"] == "ok":
        rec["privacy"] = ask.privacy_check(rec)
    else:
        try:
            rec["privacy"] = ask.privacy_check(rec)
        except privacy.PrivacyStop:
            rec["answer_text"] = ""
            rec["search"] = {"queries": [], "results": []}
            rec["privacy"] = "withheld"
    pub = {k: rec.get(k) for k in PUBLIC_FIELDS}
    path = answer_path(week, q["id"], assistant, n)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(pub, ensure_ascii=False, indent=1))
    return pub


def plan_order(questions, week):
    passes = []
    for n in range(1, S["reads_per_question"] + 1):
        order = list(questions)
        random.Random(seed(f"next-moves|{week}|pass{n}")).shuffle(order)
        passes.append((n, order))
    return passes


def run(questions, week, scope, caps, assistants=("claude", "gpt"), resume=False):
    """Ask every question three times of each assistant. Returns the manifest."""
    versions = tool_versions()
    stop_all = threading.Event()
    manifest = {"week": week, "scope": scope, "started": ask.now(), "tool_versions": versions,
                "stopped": {}, "failed": {}, "asked": {}}
    lock = threading.Lock()
    root = pathlib.Path(S["work_root"]) / week

    def worker(assistant):
        cap = caps[f"{assistant}_asks"]
        home = ask.CodexHome(root / "codex") if assistant == "gpt" else None
        if home:
            home.__enter__()
        try:
            for n, order in plan_order(questions, week):
                retry = []
                for q in order:
                    if stop_all.is_set():
                        return
                    if answer_path(week, q["id"], assistant, n).exists():
                        prev = json.loads(answer_path(week, q["id"], assistant, n).read_text())
                        if prev["status"] == "ok" or not resume:
                            continue
                    ok = one(assistant, q, n, home, cap)
                    if ok is False:
                        retry.append(q)
                    elif ok is None:
                        return
                for q in retry:
                    if stop_all.is_set():
                        return
                    if one(assistant, q, n, home, cap) is None:
                        return
        finally:
            if home:
                home.__exit__(None, None, None)

    def one(assistant, q, n, home, cap):
        if ask.calls_made(f"{assistant}_ask", scope) >= cap:
            with lock:
                manifest["stopped"][assistant] = "stopped at cap"
            return None
        work = root / f"{assistant}-{q['id']}-r{n}-{int(time.time())}" / "work"
        try:
            if assistant == "claude":
                rec, raw = ask.ask_claude(q["text"], work)
            else:
                rec, raw = ask.ask_codex(q["text"], work, home)
        except ask.Stop as e:
            with lock:
                manifest["stopped"][assistant] = f"isolation: {e}"
            ask.log_call({"t": ask.now(), "kind": f"{assistant}_ask", "scope": scope, "q": q["id"], "read": n,
                          "outcome": "stop"})
            return None
        finally:
            import shutil
            shutil.rmtree(work.parent, ignore_errors=True)
        ask.log_call({"t": ask.now(), "kind": f"{assistant}_ask", "scope": scope, "q": q["id"], "read": n,
                      "outcome": rec["status"], "reason": rec["fail_reason"], "ms": rec["duration_ms"],
                      "notional_usd": rec.get("notional_usd"), "usage": rec.get("usage")})
        try:
            pub = save(week, q, assistant, n, rec, raw, versions)
        except privacy.PrivacyStop as e:
            q_dir = HERE / "local" / "quarantine" / week
            q_dir.mkdir(parents=True, exist_ok=True)
            (q_dir / f"{q['id']}-{assistant}-r{n}.json").write_text(json.dumps(raw))
            with lock:
                manifest["stopped"]["all"] = f"privacy stop on {q['id']} {assistant} read {n}"
            stop_all.set()
            return None
        with lock:
            manifest["asked"][assistant] = manifest["asked"].get(assistant, 0) + 1
            if pub["status"] != "ok":
                key = f"{assistant}: {pub['fail_reason']}"
                manifest["failed"][key] = manifest["failed"].get(key, 0) + 1
        if pub["fail_reason"] == "limit":
            with lock:
                manifest["stopped"][assistant] = "usage limit"
            return None
        time.sleep(S["pause_s"])
        return pub["status"] == "ok"

    threads = [threading.Thread(target=worker, args=(a,)) for a in assistants]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    manifest["finished"] = ask.now()
    mpath = HERE / "runs" / week / f"manifest-{scope}.json"
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(manifest, indent=1))
    return manifest
