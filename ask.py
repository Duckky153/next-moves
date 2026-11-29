"""Asks one question of one assistant, once, through its own command-line tool with web search on, and checks the read.

Claude: `claude -p` with only its WebSearch tool, customizations off, one system line, an allow-listed environment,
from an empty folder. GPT: `codex --search exec`, read-only, ephemeral, user config ignored, apps, plugins, skills and
the other features in settings.json switched off, from one throwaway Codex home per run and an empty folder per read.

Every read is checked: the tool, the model, the items in its log, that it searched, and the personal-string check over
the answer, the searches and the results. Raw streams stay private in local/raw/; the public record keeps only
whitelisted fields.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import time

import privacy

HERE = pathlib.Path(__file__).resolve().parent
SETTINGS = json.loads((HERE / "settings.json").read_text())
ASK = (HERE / "prompts" / "ask.txt").read_text()
CLAUDE_SYSTEM = (HERE / "prompts" / "claude-system.txt").read_text().strip()
CALLS = HERE / "cache" / "calls.jsonl"
PATH = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:" + str(pathlib.Path.home() / "bin")


import re
LIMIT_TEXT = re.compile(r"usage limit|rate limit|limit reached|hit your (?:usage )?limit|quota|too many requests|\b429\b|"
                        r"out of (?:usage|credits)|try again (?:in|at|later)", re.I)


class Stop(RuntimeError):
    """Stops one assistant's queue (isolation, model, limit) or, for a PrivacyStop, the whole run."""


def sha(text):
    return hashlib.sha256(text.encode() if isinstance(text, str) else text).hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def prompt_for(question):
    return ASK.replace("{question}", question)


def log_call(rec):
    CALLS.parent.mkdir(exist_ok=True)
    with CALLS.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def calls_made(kind, scope):
    if not CALLS.exists():
        return 0
    n = 0
    for line in CALLS.read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("kind") == kind and r.get("scope") == scope and r.get("reason") != "limit":
            n += 1
    return n


def env_claude():
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "CLAUDE_CONFIG_DIR", "TMPDIR") if k in os.environ}
    env.update({"PATH": PATH, "LANG": "en_US.UTF-8", "TERM": "dumb", "TZ": "UTC", "DISABLE_AUTOUPDATER": "1"})
    return env


def run(cmd, prompt, env, cwd, timeout):
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
                         cwd=cwd)
    try:
        out, err = p.communicate(prompt, timeout=timeout)
        return p.returncode, out, err, False
    except subprocess.TimeoutExpired:
        for sig, wait in ((2, 10), (15, 5)):
            try:
                p.send_signal(sig)
                out, err = p.communicate(timeout=wait)
                return p.returncode, out, err, True
            except subprocess.TimeoutExpired:
                continue
        p.kill()
        out, err = p.communicate()
        return -9, out, err, True


# ------------------------------------------------------------------ Claude

def claude_cmd(model, effort, system, tools, schema=None, output="stream-json"):
    cmd = ["claude", "-p", "--model", model, "--effort", effort, "--system-prompt", system,
           "--tools", tools, "--permission-mode", "dontAsk", "--permission-prompts", "none",
           "--safe-mode", "--restricted", "--strict-mcp-config", "--disable-slash-commands", "--no-chrome",
           "--no-session-persistence", "--output-format", output]
    if tools:
        cmd += ["--allowedTools", tools]
    if output == "stream-json":
        cmd += ["--verbose"]
    if schema:
        cmd += ["--json-schema", schema]
    return cmd


def parse_claude(stream):
    out = {"init": None, "queries": [], "results": [], "result": None, "tool_uses": [], "denials": [], "rate": []}
    for line in stream.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type")
        if t == "system" and ev.get("subtype") == "init":
            out["init"] = ev
        elif t == "assistant":
            for c in ev.get("message", {}).get("content", []) or []:
                if c.get("type") == "tool_use":
                    out["tool_uses"].append(c.get("name"))
                    if c.get("name") == "WebSearch":
                        out["queries"].append((c.get("input") or {}).get("query"))
        elif t == "user" and isinstance(ev.get("tool_use_result"), dict):
            for item in ev["tool_use_result"].get("results") or []:
                if isinstance(item, dict):
                    for r in item.get("content") or []:
                        if isinstance(r, dict) and r.get("url"):
                            out["results"].append({"url": r.get("url"), "title": r.get("title")})
        elif t == "rate_limit_event":
            out["rate"].append(ev.get("rate_limit_info") or ev)
        elif t == "result":
            out["result"] = ev
    return out


def rate_problem(events):
    """A read stops its tool only when a rate-limit event isn't "allowed" or shows overage in use; and every read
    stops if overage isn't switched off (the per-read proof that Claude can't charge)."""
    for ev in events:
        if not isinstance(ev, dict):
            continue
        if ev.get("status") not in (None, "allowed", "allowed_warning"):
            return "limit"
        if ev.get("isUsingOverage"):
            return "overage in use"
        if ev.get("overageStatus") not in (None, "rejected"):
            return "overage not switched off"
    return None


def ask_claude(question, workdir):
    cfg = SETTINGS["assistants"]["claude"]
    workdir.mkdir(parents=True, exist_ok=True)
    cmd = claude_cmd(cfg["model"], cfg["effort"], CLAUDE_SYSTEM, "WebSearch")
    t0 = time.time()
    asked = now()
    code, out, err, timed_out = run(cmd, prompt_for(question), env_claude(), workdir, cfg["timeout_s"])
    rec = {"tool": "claude-code", "asked_at": asked, "finished_at": now(), "duration_ms": int((time.time() - t0) * 1000),
           "model_requested": cfg["model"], "effort": cfg["effort"]}
    raw = {"stdout": out, "stderr": err, "exit": code}
    p = parse_claude(out)
    res = p["result"] or {}
    rec["models_reported"] = sorted((res.get("modelUsage") or {}).keys())
    rec["answer_text"] = res.get("result") or ""
    rec["search"] = {"queries": [q for q in p["queries"] if q], "results": p["results"]}
    usage = res.get("usage") or {}
    rec["usage"] = {"input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
                    "cache_read_input_tokens": usage.get("cache_read_input_tokens"),
                    "cache_creation_input_tokens": usage.get("cache_creation_input_tokens")}
    rec["notional_usd"] = res.get("total_cost_usd")
    searches = sum((u or {}).get("webSearchRequests", 0) for u in (res.get("modelUsage") or {}).values())
    reason = None
    init = p["init"] or {}
    rp = rate_problem(p["rate"])
    limit_text = LIMIT_TEXT.search((err or "") + " " + (res.get("result") or "") + " " + (out or "")[-2000:])
    if rp in ("overage in use", "overage not switched off"):
        raise Stop("Claude's plan could charge for extra usage: " + rp)
    elif rp == "limit" or ((code != 0 or res.get("is_error") or not p["result"]) and limit_text):
        reason = "limit"
    elif timed_out:
        reason = "timeout"
    elif code != 0 or not p["result"]:
        reason = "no result"
    elif res.get("is_error") or res.get("subtype") != "success":
        reason = "tool error"
    elif not p["rate"]:
        raise Stop("Claude's read carried no rate-limit event, so overage can't be checked")
    elif init.get("model") != cfg["model"] or cfg["model"] not in rec["models_reported"]:
        raise Stop(f"Claude reported model {init.get('model')!r} / {rec['models_reported']}")
    elif set(rec["models_reported"]) - set(cfg["allowed_models"]):
        raise Stop(f"Claude reported a model outside the allowed set: {rec['models_reported']}")
    elif init.get("tools") != ["WebSearch"] or init.get("mcp_servers"):
        raise Stop("Claude's tools or MCP servers are not exactly web search")
    elif sorted(pl.get("name") for pl in init.get("plugins") or []) != sorted(cfg["builtin_plugins"]) or any(
            pl.get("path") != "builtin" for pl in init.get("plugins") or []):
        raise Stop("Claude's plugins are not exactly the four built-in ones")
    elif set(p["tool_uses"]) - {"WebSearch"}:
        raise Stop(f"Claude used a tool other than web search: {p['tool_uses']}")
    elif searches < 1 and not p["queries"]:
        reason = "no search"
    elif len(rec["answer_text"].strip()) < SETTINGS["min_answer_chars"]:
        reason = "empty answer"
    rec["status"], rec["fail_reason"] = ("failed", reason) if reason else ("ok", None)
    return rec, raw


# ------------------------------------------------------------------ Codex

class CodexHome:
    """One throwaway Codex home for a whole run. Holds only a copy of the existing sign-in file. If Codex refreshes the
    copy during the run, the new file is copied back to his own Codex folder atomically (his old file kept beside it)."""

    def __init__(self, root):
        self.root = pathlib.Path(root)
        self.home = self.root / "home"
        self.codex_home = self.root / "codex-home"
        self.real = pathlib.Path.home() / ".codex" / "auth.json"

    def __enter__(self):
        for d in (self.home, self.codex_home):
            d.mkdir(parents=True, exist_ok=True)
        self.copy = self.codex_home / "auth.json"
        shutil.copyfile(self.real, self.copy)
        os.chmod(self.copy, 0o600)
        self.fp = sha(self.copy.read_bytes())
        self.real_fp = sha(self.real.read_bytes())
        self.rows = self.table_rows()
        self.last_grew = False
        return self

    def table_rows(self):
        """Rows in the thread, memory, goal and queue tables (migration and progress tables excepted)."""
        import sqlite3
        total = {}
        for db in self.codex_home.glob("*.sqlite"):
            try:
                con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
                for (name,) in con.execute("select name from sqlite_master where type='table'"):
                    if any(x in name for x in ("migration", "backfill", "progress", "_sqlx")):
                        continue
                    if any(x in name for x in ("thread", "memor", "goal", "queue")) or any(
                            x in db.name for x in ("memor", "goal", "queue")):
                        total[f"{db.name}:{name}"] = con.execute(f'select count(*) from "{name}"').fetchone()[0]
                con.close()
            except sqlite3.Error:
                continue
        return total

    def after_read(self):
        if (self.codex_home / "cache" / "codex_apps_tools").exists():
            raise Stop("Codex fetched the account's apps tool list")
        rows = self.table_rows()
        grew = self.rows is not None and any(rows.get(k, 0) > self.rows.get(k, 0) for k in rows)
        self.rows = rows
        self.last_grew = grew
        new = sha(self.copy.read_bytes())
        if new != self.fp:
            if sha(self.real.read_bytes()) != self.real_fp:
                raise Stop("both his Codex sign-in and the run's copy changed; nothing copied back")
            backup = self.real.with_name("auth.json.before-nextmoves")
            if not backup.exists():
                shutil.copyfile(self.real, backup)
                os.chmod(backup, 0o600)
            tmp = self.real.with_name("auth.json.nextmoves-tmp")
            shutil.copyfile(self.copy, tmp)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.real)
            log_call({"t": now(), "kind": "codex_signin_refreshed", "scope": "run", "note": "copied back; old kept"})
            self.fp = new
            self.real_fp = sha(self.real.read_bytes())

    def __exit__(self, *exc):
        try:
            if self.copy.exists():
                self.copy.unlink()
        finally:
            shutil.rmtree(self.root, ignore_errors=True)
        return False


def parse_codex(log):
    out = {"items": [], "answer": None, "queries": [], "results": [], "usage": None, "failed": False, "errors": [],
           "messages": []}
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type")
        if t in ("turn.failed", "error"):
            out["failed"] = True
            out["errors"].append(t)
            e = ev.get("error") if isinstance(ev.get("error"), dict) else {}
            out["messages"].append(str(ev.get("message") or e.get("message") or ""))
        elif t == "turn.completed":
            out["usage"] = ev.get("usage")
        elif t == "item.completed":
            item = ev.get("item") or {}
            out["items"].append(item.get("type"))
            if item.get("type") == "agent_message":
                out["answer"] = item.get("text")
            elif item.get("type") == "web_search":
                action = item.get("action") or {}
                qs = action.get("queries") or ([item.get("query")] if item.get("query") else [])
                out["queries"] += [q for q in qs if q]
                for r in item.get("results") or []:
                    if r.get("url"):
                        out["results"].append({"url": r.get("url"), "title": r.get("title")})
            elif item.get("type") == "error":
                out["errors"].append("error item")
                out["messages"].append(str(item.get("message") or ""))
    return out


def ask_codex(question, workdir, home):
    cfg = SETTINGS["assistants"]["gpt"]
    workdir.mkdir(parents=True, exist_ok=True)
    last = workdir.parent / (workdir.name + "-last.txt")
    cmd = ["codex", "--search", "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules",
           "--skip-git-repo-check", "-s", "read-only", "-C", str(workdir), "-m", cfg["model"],
           "-c", f"model_reasoning_effort={cfg['effort']}", "--color", "never", "-o", str(last)]
    for f in cfg["disable"]:
        cmd += ["--disable", f]
    cmd += ["-"]
    env = {"PATH": PATH, "HOME": str(home.home), "CODEX_HOME": str(home.codex_home), "LANG": "en_US.UTF-8",
           "TERM": "dumb", "TZ": "UTC"}
    t0 = time.time()
    asked = now()
    code, out, err, timed_out = run(cmd, prompt_for(question), env, workdir, cfg["timeout_s"])
    lastmsg = last.read_text() if last.exists() else None
    if last.exists():
        last.unlink()
    home.after_read()
    rec = {"tool": "codex", "asked_at": asked, "finished_at": now(), "duration_ms": int((time.time() - t0) * 1000),
           "model_requested": cfg["model"], "effort": cfg["effort"], "models_reported": [],
           "models_note": "Codex's log doesn't report the model"}
    raw = {"stdout": out, "stderr": err, "exit": code, "last": lastmsg}
    p = parse_codex(out)
    rec["answer_text"] = p["answer"] or ""
    rec["search"] = {"queries": p["queries"], "results": p["results"]}
    rec["usage"] = p["usage"]
    reason = None
    extra = [i for i in p["items"] if i not in cfg["allowed_items"]]
    if timed_out:
        reason = "timeout"
    elif extra:
        raise Stop(f"Codex used an item outside the allowed set: {sorted(set(extra))}")
    elif p["failed"] or code != 0 or (p["errors"] and LIMIT_TEXT.search(" ".join(p["messages"]))):
        reason = "limit" if LIMIT_TEXT.search((err or "") + " " + " ".join(p["messages"])) else "tool error"
    elif p["errors"]:
        reason = "tool error"
    elif (p["usage"] or {}).get("input_tokens", 0) > cfg["max_input_tokens"]:
        raise Stop(f"Codex read {(p['usage'] or {}).get('input_tokens')} input tokens, over the ceiling")
    elif home.last_grew:
        reason = "home kept a thread, memory, goal or queue row"
    elif not p["queries"]:
        reason = "no search"
    elif lastmsg is not None and lastmsg.strip() != (p["answer"] or "").strip():
        reason = "last message differs from log"
    elif len(rec["answer_text"].strip()) < SETTINGS["min_answer_chars"]:
        reason = "empty answer"
    rec["status"], rec["fail_reason"] = ("failed", reason) if reason else ("ok", None)
    return rec, raw


def privacy_check(rec):
    """Zero tolerance on the answer, the searches and the results. A hit stops the whole run."""
    blob = "\n".join([rec.get("answer_text") or ""] + [q or "" for q in rec["search"]["queries"]] +
                     [(r.get("url") or "") + " " + (r.get("title") or "") for r in rec["search"]["results"]])
    privacy.check(blob, "a read's answer or searches")
    return "clear"


# ------------------------------------------------------------------ preflight and model steps

def codex_plan():
    """The plan type in the existing Codex sign-in, read in code and never printed."""
    import base64
    d = json.loads((pathlib.Path.home() / ".codex" / "auth.json").read_text())
    tok = ((d.get("tokens") or {}).get("id_token") or "").split(".")
    if len(tok) < 2:
        return None, None
    pad = tok[1] + "=" * (-len(tok[1]) % 4)
    claims = json.loads(base64.urlsafe_b64decode(pad))
    return (claims.get("https://api.openai.com/auth") or {}).get("chatgpt_plan_type"), d.get("last_refresh")


def preflight(use_codex=True):
    """Refuses to start a run that could charge money. Claude's per-call rate event proves overage is off (checked
    on every call); Codex must be on a free plan. The readings are written to a private log."""
    rec = {"t": now()}
    if use_codex:
        plan, refreshed = codex_plan()
        rec.update({"codex_plan": plan, "codex_last_refresh": refreshed})
        if plan != "free":
            raise Stop(f"Codex's sign-in isn't on a free plan ({plan!r}); a run could use paid credits")
    log = HERE / "local" / "preflight.jsonl"
    log.parent.mkdir(exist_ok=True)
    with log.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


class ModelStop(RuntimeError):
    """A model step (draft or settle) hit a limit, an error result or an unexpected model: the step stops and can be
    resumed. Never saved as a failed draft or counted as a misread."""


def claude_structured(model, effort, system, schema, prompt, timeout, workdir, scope):
    """One Claude call with no tools, returning its structured output. Checks the model, the rate event and the
    result; raises ModelStop on anything that means the step should stop, not that the draft was bad."""
    cmd = claude_cmd(model, effort, system, "", schema=schema, output="stream-json")
    workdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    code, out, err, timed_out = run(cmd, prompt, env_claude(), workdir, timeout)
    p = parse_claude(out)
    res = p["result"] or {}
    models = sorted((res.get("modelUsage") or {}).keys())
    rp = rate_problem(p["rate"])
    log_call({"t": now(), "kind": scope.split(":")[0], "scope": scope, "outcome": "ok" if res.get("structured_output") else "no output",
              "reason": "limit" if rp == "limit" else None, "ms": int((time.time() - t0) * 1000),
              "notional_usd": res.get("total_cost_usd"), "models": models})
    if rp in ("overage in use", "overage not switched off"):
        raise Stop("Claude's plan could charge for extra usage: " + rp)
    if rp == "limit" or LIMIT_TEXT.search((err or "") + " " + (res.get("result") or "")):
        raise ModelStop("usage limit")
    if timed_out:
        raise ModelStop("timed out")
    if code != 0 or not p["result"] or res.get("is_error"):
        raise ModelStop(f"error result (exit {code})")
    if not p["rate"]:
        raise Stop("no rate-limit event, so overage can't be checked")
    if model not in models:
        raise ModelStop(f"reported models {models}, not {model}")
    return res.get("structured_output"), {"models": models, "notional_usd": res.get("total_cost_usd")}
