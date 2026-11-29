"""Serves the page on this machine only (127.0.0.1). With `review <week>`, on its own port (settings review_port),
it also serves the review page for that week's review set: each move beside its six reads, Approve, or a rule for
future drafts with Request changes. A decision is written to runs/<week>/decisions.json with its time and nothing
else; it sends nothing anywhere. Only JSON requests from the page itself are accepted.
"""
import html
import http.server
import json
import pathlib
import sys
import urllib.parse

import ask

HERE = pathlib.Path(__file__).resolve().parent
SITE = HERE / "site"
STANDARD_PLAIN = [
    "Every fact about Sauna is on a Sauna page the move quotes.",
    "Done, it would answer the question the way it was asked.",
    "One specific change, at a real place, small enough for a week.",
    "The right kind: fix a Sauna page before making a new one; a note only to a publication whose page opened.",
    "A note says it's from the Sauna team and asks for one thing; nothing to post in a community.",
    "It names a real task Sauna does, not adjectives.",
    "No other product named or compared.",
    "Plain and specific, in Sauna's own way of writing.",
    "Fine if done for all forty questions.",
    "Says what to look for next week, and promises nothing.",
]


def e(s):
    return html.escape(str(s if s is not None else ""))


def reads_html(week, qid):
    rd = json.loads((HERE / "runs" / week / "reading.json").read_text())["reads"]
    out = []
    for key in sorted(k for k in rd if k.startswith(qid + "-")):
        r = rd[key]
        a = json.loads((HERE / "runs" / week / "answers" / f"{key}.json").read_text())
        who = "Claude Code" if "-claude-" in key else "Codex"
        n = key.rsplit("r", 1)[-1]
        if r["status"] != "ok":
            out.append(f"<li><span class='meta'>{who} · read {n} · failed</span></li>")
            continue
        text = " ".join(a["answer_text"].split())[:220]
        doms = ", ".join(dict.fromkeys(c["domain"] for c in r["cited"]))
        out.append(f"<li><span class='meta'>{who} · read {n} · {'named Sauna' if r['named'] else 'not named'}"
                   f"{' · ' + e(doms) if doms else ''}</span><br>{e(text)}…</li>")
    return "<ul class='reads'>" + "".join(out) + "</ul>"


def review_html(week):
    w = json.loads((HERE / "runs" / week / "questions-week.json").read_text())
    sp = json.loads((HERE / "runs" / week / "split.json").read_text())
    dec_p = HERE / "runs" / week / "decisions.json"
    dec = json.loads(dec_p.read_text())["decisions"] if dec_p.exists() else {}
    std = "".join(f"<li>{e(s)}</li>" for s in STANDARD_PLAIN)
    rows = []
    for qid in sp["A"]:
        f = HERE / "runs" / week / "moves" / "r1" / f"{qid}.json"
        if not f.exists():
            continue
        res = json.loads(f.read_text())
        q = next(x for x in w["questions"] if x["id"] == qid)
        if res["status"] != "drafted":
            rows.append(f'<section class="rv"><h2>{e(q["text"])}</h2><p class="meta">The draft failed its checks twice, '
                        f'so there is nothing to decide.</p></section>')
            continue
        m = res["move"]
        done = dec.get(qid)
        state = ("Approved" if done and done["decision"] == "approve" else
                 f'Changes requested: “{e(done["reason"])}”' if done else "Waiting")
        facts = "".join(f"<li>{e(x)}</li>" for x in m.get("sauna_facts") or [])
        kind = m["kind"].replace("_", " ")
        rows.append(f'''<section class="rv" id="{qid}">
<p class="meta">{e(qid)} · Sauna named in {q["named"]} of {q["good_reads"]} reads</p>
<h2>{e(q["text"])}</h2>
<details><summary>The six reads</summary>{reads_html(week, qid)}</details>
<p class="kind">{e(kind)} · <a href="{e(m["target"])}" target="_blank" rel="noopener noreferrer">{e(m["target"])}</a></p>
<p class="head">{e(m["headline"])}</p>
<p>{e(m["detail"])}</p>
{f'<p class="cur">Now: “{e(m["current_line"])}”</p>' if m.get("current_line") else ""}
{f'<blockquote>{e(m["note"])}</blockquote>' if m.get("note") else ""}
{f'<p class="meta">Sauna lines it quotes</p><ul class="facts">{facts}</ul>' if facts else ""}
<p class="status" data-q="{qid}">{state}</p>
<form data-q="{qid}" data-kind="{e(m["kind"])}">
<button type="button" class="approve">Approve</button>
<label class="rulebox">Or write the rule future {e(kind)} drafts should follow
<input name="reason" placeholder="For example: Point at the role's own page, not the home page." maxlength="140"></label>
<label class="all"><input type="checkbox" name="all"> Applies to every kind of move</label>
<p class="problems" aria-live="polite"></p>
<button type="submit" class="sec">Request changes</button></form>
</section>''')
    return f'''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Next moves · review</title><link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/review.css">
<main class="window review"><p class="cap">Next moves · review · {e(week)}</p>
<h1>{len(sp["A"])} moves to decide</h1>
<details open><summary>Approve a move only when all ten hold</summary><ol class="std">{std}</ol></details>
{"".join(rows)}</main>
<script>
async function send(f, decision) {{
  const reason = f.reason.value.trim();
  const p = f.querySelector(".problems");
  if (decision === "changes" && !reason) {{ f.reason.focus(); p.textContent = "Write the rule first."; return; }}
  const r = await fetch("/decide", {{method: "POST", headers: {{"Content-Type": "application/json"}},
    body: JSON.stringify({{q: f.dataset.q, decision, reason: decision === "changes" ? reason : "", all: f.all.checked}})}});
  if (r.status === 422) {{ p.textContent = (await r.json()).problems.join(" "); return; }}
  const s = document.querySelector('.status[data-q="' + f.dataset.q + '"]');
  s.textContent = r.ok ? (decision === "approve" ? "Approved" : "Changes requested: “" + reason + "”") : "Not saved";
}}
document.querySelectorAll("form[data-q]").forEach(f => {{
  f.querySelector(".approve").addEventListener("click", () => send(f, "approve"));
  f.addEventListener("submit", ev => {{ ev.preventDefault(); send(f, "changes"); }});
  f.reason.addEventListener("input", async () => {{
    const r = await fetch("/check", {{method: "POST", headers: {{"Content-Type": "application/json"}},
      body: JSON.stringify({{text: f.reason.value}})}});
    f.querySelector(".problems").textContent = r.ok ? (await r.json()).problems.join(" ") : "";
  }});
}});
</script>'''


class Handler(http.server.SimpleHTTPRequestHandler):
    week = None

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(SITE), **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.week and urllib.parse.urlsplit(self.path).path == "/review":
            import review_page
            body = review_page.page(self.week).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return super().do_GET()

    def reply_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local_json(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        origin = self.headers.get("Origin")
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip()
        origin_ok = origin is None or urllib.parse.urlsplit(origin).hostname in ("127.0.0.1", "localhost")
        return host in ("127.0.0.1", "localhost") and origin_ok and ctype == "application/json"

    def do_POST(self):
        if not self.week or self.path not in ("/decide", "/check") or not self.local_json():
            self.send_error(403 if self.week else 404)
            return
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
        import loop
        import wording
        if self.path == "/check":
            self.reply_json(200, {"problems": wording.problems(data.get("text") or "", rule_or_reason=True,
                                                               products=loop.product_names(self.week))})
            return
        sp = json.loads((HERE / "runs" / self.week / "split.json").read_text())
        q, d, reason = data.get("q"), data.get("decision"), (data.get("reason") or "").strip()[:140]
        if q not in sp["A"] or d not in ("approve", "changes") or (d == "changes" and not reason):
            self.send_error(400)
            return
        if f"rules-{self.week}" in json.loads((HERE / "lock.json").read_text())["stages"]:
            self.send_error(409, "the rules for this week are already locked")
            return
        if d == "changes":
            found = wording.problems(reason, rule_or_reason=True, products=loop.product_names(self.week))
            if found:
                self.reply_json(422, {"problems": found})
                return
        kind = json.loads((HERE / "runs" / self.week / "moves" / "r1" / f"{q}.json").read_text())["move"]["kind"]
        p = HERE / "runs" / self.week / "decisions.json"
        dec = json.loads(p.read_text()) if p.exists() else {"week": self.week, "standard": "review-standard.md",
                                                             "decisions": {}}
        dec["decisions"][q] = {"decision": d, "reason": reason if d == "changes" else "", "at": ask.now(),
                               "applies_to": ["all"] if data.get("all") else [kind]}
        p.write_text(json.dumps(dec, indent=1, ensure_ascii=False))
        self.send_response(204)
        self.end_headers()


def main(port=5171, week=None):
    Handler.week = week
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"http://127.0.0.1:{port}/" + ("review" if week else ""))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 5171, sys.argv[2] if len(sys.argv) > 2 else None)
