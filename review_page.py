"""The review page, in the same look as the public page: Sauna's sky and window, one move at a time, the decision on its
own card under the draft. The six answers, the quoted Sauna lines and the ten checks are folded away until opened.
Served by serve.py on 127.0.0.1 only."""
import html
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent
KIND = {"change_page": "Change a Sauna page", "new_page": "New Sauna page", "outside_page": "Note to a publication",
        "community": "Brief on a community thread"}
STANDARD_PLAIN = [
    "Every fact about Sauna is on a Sauna page the move quotes.",
    "Done, it would answer the question the way it was asked.",
    "One specific change, at a real place, small enough for a week.",
    "The right kind: fix a Sauna page before making a new one; a note only to a publication whose page opened.",
    "A note says it’s from the Sauna team and asks for one thing; nothing to post in a community.",
    "It names a real task Sauna does, not adjectives.",
    "No other product named or compared.",
    "Plain and specific, in Sauna’s own way of writing.",
    "Fine if done for all forty questions.",
    "Says what to look for next week, and promises nothing.",
]


def plain(s):
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s or "")
    s = re.sub(r"https?://\S+", "", s)
    return " ".join(re.sub(r"[*_#`>]", "", s).split())


def words(s):
    return re.sub(r"\bq0?(\d{1,2})\b", r"question \1", s or "")


def data(week):
    run = HERE / "runs" / week
    w = json.loads((run / "questions-week.json").read_text())
    sp = json.loads((run / "split.json").read_text())
    rd = json.loads((run / "reading.json").read_text())["reads"]
    chosen = {}
    cp = run / "check" / "product-sites.json"
    if cp.exists():
        chosen = {r["question"]: r["chosen"] for r in json.loads(cp.read_text())["rows"]}
    dec_p = run / "decisions.json"
    dec = json.loads(dec_p.read_text())["decisions"] if dec_p.exists() else {}
    cites, cites_q = {}, {}
    for key, r in rd.items():
        if r["status"] != "ok" or r["named"]:
            continue
        for c in r["cited"]:
            cites[c["url"]] = cites.get(c["url"], 0) + 1
            cites_q.setdefault(c["url"], set()).add(key.split("-")[0])
    moves = []
    for qid in sp["A"]:
        f = run / "moves" / "r1" / f"{qid}.json"
        if not f.exists():
            continue
        res = json.loads(f.read_text())
        q = next(x for x in w["questions"] if x["id"] == qid)
        ci = chosen.get(qid) or q.get("cited_instead")
        reads = []
        for key in sorted(k for k in rd if k.startswith(qid + "-")):
            r = rd[key]
            if r["status"] != "ok":
                continue
            a = json.loads((run / "answers" / f"{key}.json").read_text())
            reads.append({"who": "Claude Code" if "-claude-" in key else "Codex", "n": key.rsplit("r", 1)[-1],
                          "sites": list(dict.fromkeys(c["domain"] for c in r["cited"]))[:4],
                          "text": plain(a["answer_text"])[:600]})
        m = res.get("move") or {}
        moves.append({"id": qid, "n": int(qid[1:]), "question": q["text"], "named": q["named"], "good": q["good_reads"],
                      "cited": ci["domain"] if ci else None, "ok": res["status"] == "drafted",
                      "reach": {"answers": cites.get(ci["url"], 0) if ci else 0,
                                "questions": len(cites_q.get(ci["url"], ())) if ci else 0},
                      "kind": KIND.get(m.get("kind"), ""), "kind_code": m.get("kind"), "title": m.get("headline"),
                      "target": m.get("target"), "detail": words(m.get("detail")), "now": m.get("current_line"),
                      "note": words(m.get("note")) if m.get("note") else None, "facts": m.get("sauna_facts") or [],
                      "reads": reads, "decision": dec.get(qid)})
    moves.sort(key=lambda m: (-m["reach"]["answers"], m["n"]))  # the same order as the public page
    return moves


ICONS = {
    "change_page": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 15.5l5.5-5.5 1.5 1.5-5.5 5.5H9z"/>',
    "new_page": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M12 11v6M9 14h6"/>',
    "outside_page": '<rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="m3.5 7 8.5 6 8.5-6"/>',
    "community": '<path d="M4 5h11a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H9l-4 3v-3H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"/><path d="M16 9h4a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-1v3l-3.5-3H12"/>',
}


def page(week):
    payload = json.dumps(data(week), ensure_ascii=False).replace("</", "<\\/")
    wd = json.loads((HERE / "wording.json").read_text())["page"]
    wtext = json.dumps({k: wd[k] for k in ("named_some", "named_none", "why_cited", "why_cited_one", "why_cited_here")},
                       ensure_ascii=False)
    icons = json.dumps(ICONS)
    std = "".join(f"<li>{html.escape(s)}</li>" for s in STANDARD_PLAIN)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Next moves · your review</title><link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/review.css"></head>
<body><div class="sky" aria-hidden="true"></div><main class="window">
<div class="bar"><span class="name">Next moves</span><span class="crumb">Your review</span><span class="barlinks"><span class="cap" id="progress"></span></span></div>
<div class="col" id="move"></div>
</main>
<script>
const MOVES = {payload};
const ICONS = {icons};
const STD = `<details class="std"><summary>The ten checks a move should pass</summary><ol>{std}</ol></details>`;
let i = Math.max(0, MOVES.findIndex(m => !m.decision));
const el = document.getElementById("move");
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}})[c]);
const ic = k => `<span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${{ICONS[k] || ICONS.change_page}}</svg></span>`;
const W = {wtext};
const fmt = (k, v) => String(W[k]).replace(/\{{(\w+)\}}/g, (_, x) => x in v ? v[x] : "");
function why(m) {{
  let s = m.named ? fmt("named_some", {{named: m.named, good: m.good}}) : fmt("named_none", {{good: m.good}});
  if (m.cited) {{
    const k = m.reach.answers === 1 ? "why_cited_one" : m.reach.questions === 1 ? "why_cited_here" : "why_cited";
    const NUM = ["", "One", "Two", "Three", "Four", "Five", "Six"];
    s += " " + fmt(k, {{domain: m.cited, answers: m.reach.answers, Answers: NUM[m.reach.answers] || m.reach.answers, questions: m.reach.questions}});
  }}
  return s;
}}
function status(m) {{
  if (!m.decision) return `<span class="tst"><span class="dot on"></span>Waiting</span>`;
  return m.decision.decision === "approve" ? `<span class="tst"><span class="dot off"></span>Approved</span>` : `<span class="tst"><span class="dot off"></span>Changes requested</span>`;
}}
function render() {{
  const m = MOVES[i];
  const decided = MOVES.filter(x => x.decision).length;
  document.getElementById("progress").textContent = `Move ${{i + 1}} of ${{MOVES.length}} · ${{decided}} decided`;
  if (!m.ok) {{ el.innerHTML = `<h1>${{esc(m.question)}}</h1><p class="lede">The draft failed its checks twice, so there’s nothing to decide.</p>` + nav(); bind(); return; }}
  const done = m.decision ? (m.decision.decision === "approve" ? `<p class="done">You approved this move.</p>` : `<p class="done">You asked for changes: “${{esc(m.decision.reason)}}”</p>`) : "";
  el.innerHTML = `
    <div class="mhead">${{ic(m.kind_code)}}<span class="mono">${{esc(m.kind)}}</span>${{status(m)}}</div>
    <h1>${{esc(m.title)}}</h1>
    <p class="lede">For question ${{m.n}}: “${{esc(m.question)}}”</p>
    <div class="why"><p class="mono">Why this move</p><p>${{esc(why(m))}}</p></div>
    <section class="sheet"><div class="sh"><span class="cap">The drafted move</span><span class="cap" style="color:var(--meta)">Not sent.</span></div><div class="in">
      <p class="tgt"><a href="${{esc(m.target)}}" target="_blank" rel="noopener noreferrer">${{esc((m.target || "").replace(/^https:\\/\\//, ""))}}</a></p>
      <p class="para">${{esc(m.detail)}}</p>
      ${{m.now ? `<p class="now"><span class="mono">On the page now</span><br>“${{esc(m.now)}}”</p>` : ""}}
      ${{m.note ? `<div class="note">${{esc(m.note)}}</div>` : ""}}
      <details class="fold"><summary>The Sauna lines it quotes</summary><ul class="facts">${{m.facts.map(f => `<li>“${{esc(f)}}”</li>`).join("")}}</ul></details>
      <details class="fold"><summary>The six answers it’s based on</summary><ul class="answers">${{m.reads.map(r => `<li><span class="who">${{esc(r.who)}}<span>Answer ${{esc(r.n)}}</span></span><div><p class="atext">“${{esc(r.text)}}…”</p>${{r.sites.length ? `<div class="sites">Cited ${{esc(r.sites.join(", "))}}</div>` : ""}}</div></li>`).join("")}}</ul></details>
    </div></section>
    <section class="sheet decide"><div class="sh"><span class="cap">Your decision</span><span class="cap" style="color:var(--meta)">It sends nothing.</span></div><div class="in">
      ${{done}}
      <div class="two"><button type="button" class="big go" id="approve">Approve</button><button type="button" class="big no" id="changes">Request changes</button></div>
      <form id="rule" hidden>
        <label for="reason">Write the rule future drafts of this kind should follow</label>
        <input id="reason" maxlength="140" placeholder="For example: Point at the role’s own page, not the home page." autocomplete="off">
        <label class="all"><input type="checkbox" id="all"> Every kind of move, not only “${{esc(m.kind.toLowerCase())}}”</label>
        <p class="problems" id="problems" aria-live="polite"></p>
        <button type="submit" class="big go">Save the rule</button>
      </form>
      ${{STD}}
    </div></section>` + nav();
  bind();
}}
function nav() {{
  return `<div class="pager"><button type="button" class="btn2" id="prev" ${{i === 0 ? "disabled" : ""}}>Previous</button><button type="button" class="btn2" id="next" ${{i === MOVES.length - 1 ? "disabled" : ""}}>Next</button></div>`;
}}
async function send(decision, reason, all) {{
  const m = MOVES[i];
  const r = await fetch("/decide", {{method: "POST", headers: {{"Content-Type": "application/json"}}, body: JSON.stringify({{q: m.id, decision, reason, all}})}});
  if (r.status === 422) {{ document.getElementById("problems").textContent = (await r.json()).problems.join(" "); return; }}
  if (!r.ok) {{ const p = document.getElementById("problems"); p.textContent = "That didn’t save. Try again."; return; }}
  m.decision = {{decision, reason}};
  const nextOpen = MOVES.findIndex((x, k) => k > i && !x.decision);
  if (nextOpen >= 0) i = nextOpen;
  render();
  window.scrollTo(0, 0);
}}
function bind() {{
  const a = document.getElementById("approve"); if (a) a.onclick = () => send("approve", "", false);
  const c = document.getElementById("changes");
  if (c) c.onclick = () => {{ document.getElementById("rule").hidden = false; document.getElementById("reason").focus(); }};
  const f = document.getElementById("rule");
  if (f) {{
    f.onsubmit = ev => {{ ev.preventDefault(); const t = document.getElementById("reason").value.trim(); if (!t) {{ document.getElementById("problems").textContent = "Write the rule first."; return; }} send("changes", t, document.getElementById("all").checked); }};
    document.getElementById("reason").oninput = async e => {{
      const r = await fetch("/check", {{method: "POST", headers: {{"Content-Type": "application/json"}}, body: JSON.stringify({{text: e.target.value}})}});
      document.getElementById("problems").textContent = r.ok ? (await r.json()).problems.join(" ") : "";
    }};
  }}
  const p = document.getElementById("prev"); if (p) p.onclick = () => {{ i = Math.max(0, i - 1); render(); window.scrollTo(0, 0); }};
  const n = document.getElementById("next"); if (n) n.onclick = () => {{ i = Math.min(MOVES.length - 1, i + 1); render(); window.scrollTo(0, 0); }};
}}
document.addEventListener("keydown", e => {{
  if (e.target.tagName === "INPUT") return;
  if (e.key === "ArrowRight" && i < MOVES.length - 1) {{ i++; render(); window.scrollTo(0, 0); }}
  if (e.key === "ArrowLeft" && i > 0) {{ i--; render(); window.scrollTo(0, 0); }}
}});
render();
</script></body></html>'''
