(function () {
  "use strict";
  var W = null, D = null, ANSWERS = null;
  var state = { view: "list", move: null, tab: null, openRead: null, earlier: false, expanded: false };
  var FILM = new URLSearchParams(location.search).get("film") === "1" &&
    (location.hostname === "127.0.0.1" || location.hostname === "localhost");
  var app = document.getElementById("app");
  var REPO = "https://github.com/Duckky153/next-moves";
  var ROWS = 8;
  var WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"];
  var TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"];
  function num(n) { if (n < 20) return WORDS[n]; if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? "-" + WORDS[n % 10] : ""); return String(n); }
  function Num(n) { var s = num(n); return s.charAt(0).toUpperCase() + s.slice(1); }
  var focusNext = null;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmt(key, vals) {
    return String(W[key]).replace(/\{(\w+)\}/g, function (_, k) { return vals && k in vals ? vals[k] : ""; });
  }
  // a question id in a draft ("q35") is shown as words; the meaning is unchanged
  function words(s) {
    return String(s == null ? "" : s)
      .replace(/\b(a|any|each) q0?(\d{1,2}) answer(s?)\b/g, "$1 answer$3 to question $2")
      .replace(/\bq0?(\d{1,2}) answers\b/g, "answers to question $1")
      .replace(/\bany q0?(\d{1,2}) read\b/g, "any answer to question $1")
      .replace(/\blater q0?(\d{1,2}) reads\b/g, "later weekly checks of question $1")
      .replace(/\b(two|three|four|five|six) reads cited\b/gi, "$1 answers cited").replace(/\bof the six reads\b/g, "of the six answers")
      .replace(/\bq0?(\d{1,2})\b/g, "question $1")
      .replace(/\bcheck the weekly reads\b/g, "look at the weekly checks").replace(/\b([Ww])eekly read(s?)\b/g, "$1eekly check$2")
      .replace(/(eekly checks?(?: (?:of|for) question \d+)?[,:]) check (?:for )?one thing\b/g, "$1 look for one thing")
      .replace(/(eekly checks?(?: (?:of|for) question \d+)?[,:]) check for\b/g, "$1 look for")
      .replace(/(eekly checks?(?: (?:of|for) question \d+)?[,:]) check\b/g, "$1 see")
      .replace(/\bCheck one thing in (a later weekly check):/g, "In $1, look for one thing:")
      .replace(/\bCheck in (a later weekly check) whether\b/g, "In $1, see whether")
      .replace(/\bcheck one thing in (a later weekly check):/g, "in $1, look for one thing:")
      .replace(/\bcheck in (a later weekly check) whether\b/g, "in $1, see whether")
      .replace(/\bread of (this question|question \d+)/g, "answer to $1").replace(/\bany read\b/g, "any answer")
      .replace(/\bany of them cite\b([^.]*?)\bor name\b/g, "any answer cites$1or names").replace(/\bany of them cite\b/g, "any answer cites")
      .replace(/\ba answer\b/g, "an answer").replace(/\blook for whether\b/g, "see whether")
      .replace(/(^|[\s(\[:])'(?=\S)/g, "$1\u2018").replace(/'/g, "\u2019")
      .replace(/(^|[\s(\[])"/g, "$1\u201c").replace(/"/g, "\u201d");
  }
  function quotes(s) {
    return String(s == null ? "" : s).replace(/(^|[\s(\[:])'(?=\S)/g, "$1\u2018").replace(/'/g, "\u2019")
      .replace(/(^|[\s(\[])"/g, "$1\u201c").replace(/"/g, "\u201d");
  }
  var S = 'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"';
  var ICON = {
    change_page: '<svg viewBox="0 0 24 24" ' + S + '><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 15.5l5.5-5.5 1.5 1.5-5.5 5.5H9z"/></svg>',
    new_page: '<svg viewBox="0 0 24 24" ' + S + '><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M12 11v6M9 14h6"/></svg>',
    outside_page: '<svg viewBox="0 0 24 24" ' + S + '><rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="m3.5 7 8.5 6 8.5-6"/></svg>',
    community: '<svg viewBox="0 0 24 24" ' + S + '><path d="M4 5h11a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H9l-4 3v-3H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"/><path d="M16 9h4a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-1v3l-3.5-3H12"/></svg>',
    sealed: '<svg viewBox="0 0 24 24" ' + S + '><rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/></svg>',
    arrow: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    back: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5M11 18l-6-6 6-6"/></svg>',
    out: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7M9 7h8v8"/></svg>'
  };
  function icon(m) {
    if (!m.draft && m.status !== "Kept back") return '<span class="ic"></span>';
    var k = m.draft ? m.draft.kind : (m.status === "Kept back" ? "sealed" : "change_page");
    return '<span class="ic">' + (ICON[k] || ICON.change_page) + "</span>";
  }
  function kindLabel(m) {
    if (m.draft) return m.draft.kind_words;
    return m.status === "Kept back" ? fmt("question_n", { n: m.n }) : W.failed_label;
  }
  function dot(status) {
    if (status === "Draft failed") return "";
    return '<span class="dot ' + (status === "Approved" ? "on" : "off") + '" aria-hidden="true"></span>';
  }
  function statusName(s) { return (D.decided_by && W.statuses_decided && W.statuses_decided[s]) || W.statuses[s]; }
  function tabName(s) { return (D.decided_by && W.tabs_decided && W.tabs_decided[s]) || W.tabs[s]; }
  function statusTag(m) { return '<span class="tst">' + dot(m.status) + esc(statusName(m.status)) + "</span>"; }
  function titleOf(m) { return m.draft ? ((W.title_display || {})[m.id] || m.draft.title) : quotes(m.question); }
  function moveById(id) { for (var i = 0; i < D.moves.length; i++) if (D.moves[i].id === id) return D.moves[i]; return null; }
  function bar() {
    return '<div class="bar"><a class="name" href="#">' + esc(W.title) + '</a><span class="crumb">' + esc(D.week_label) + "</span>" +
      '<span class="barlinks"><a href="#checks"' + (state.view === "checks" ? ' aria-current="page"' : "") + ">" + esc(W.how) + '</a><a href="' + REPO + '">' + esc(W.code) + " " + ICON.out + "</a></span></div>";
  }
  var TABS = ["Approved", "Waiting", "Kept back", "Draft failed"];
  function counts() {
    var c = {};
    TABS.forEach(function (t) { c[t] = D.moves.filter(function (m) { return m.status === t; }).length; });
    return c;
  }

  function listView() {
    var c = D.count, n = counts();
    if (!state.tab || !n[state.tab]) state.tab = TABS.filter(function (t) { return n[t]; })[0] || "Waiting";
    var ctx = !D.decided_by ? "context" : D.decided_by === "ai-reviewer" ? "context_done_ai" : "context_done";
    var h = '<p class="mono">' + esc(W.kicker_short) + "</p>" +
      "<h1>" + esc(fmt("headline_a", c)) + " <em>" + esc(fmt("headline_b", c)) + "</em></h1>" +
      '<p class="lede">' + esc(fmt(ctx, {})) +
      (c.failed ? esc(fmt("context_failed", { failed: c.failed })) : "") + "</p>";
    return h + listRest(n);
  }
  // what the week shows, on the "How it was checked" page
  function findingsText() {
    var F = D.findings;
    if (!F) return "";
    return fmt("findings", {
      sauna: F.sauna_results === 0 ? "none" : F.sauna_results.toLocaleString("en-US"), results: F.results.toLocaleString("en-US"),
      links: F.links.toLocaleString("en-US"), reddit: F.reddit.toLocaleString("en-US"), youtube: F.youtube.toLocaleString("en-US"),
      top: F.top, top_q: F.top_questions, questions: F.questions });
  }
  function listRest(n) {
    var h = '<div class="tabs" role="tablist">' + TABS.filter(function (t) { return n[t]; }).map(function (t) {
      return '<button role="tab" data-tab="' + esc(t) + '" aria-selected="' + (state.tab === t) + '">' + esc(tabName(t)) + '<span class="n">' + n[t] + "</span></button>";
    }).join("") + "</div>";
    var note = (D.decided_by && W.tab_notes_decided && W.tab_notes_decided[state.tab]) || (W.tab_notes || {})[state.tab];
    if (note) h += '<p class="tabnote">' + esc(note) + "</p>";
    var list = D.moves.filter(function (m) { return m.status === state.tab; });
    var shown = state.expanded || list.length <= ROWS + 2 ? list : list.slice(0, ROWS);
    if (!list.length) h += '<p class="lede">' + esc(W.no_moves) + "</p>";
    h += '<ul class="tasks">' + shown.map(function (m) {
      var cite = m.cited ? fmt("row_cited", { domain: m.cited.domain }) :
        (m.reads.some(function (r) { return r.domains && r.domains.length; }) ? W.no_cited : W.no_cited_none);
      return '<li><a class="task" href="#move-' + esc(m.id) + '">' + icon(m) +
        '<span class="tbody"><span class="mono">' + esc(kindLabel(m)) + '</span><span class="tt">' + esc(titleOf(m)) + "</span>" +
        '<span class="td">' + esc(m.draft ? fmt("row_for", { question: quotes(m.question) }) : cite) + "</span></span>" +
        '<span class="arr">' + ICON.arrow + "</span></a></li>";
    }).join("") + "</ul>";
    if (list.length > ROWS + 2) h += '<div class="more"><button class="btn2" id="toggle">' + esc(state.expanded ? W.show_fewer : fmt("show_all", { n: list.length })) + "</button></div>";
    return h + foot();
  }
  function foot() {
    var parts = [], ck = D.checks || {}, added = D.rules.added.length, pre = "";
    if (ck.reread && ck.reread.reread) pre = '<p class="ft">' + esc(fmt("foot_reread", { n: ck.reread.reread, agreed: ck.reread.agreed })) + "</p>";
    if (added) parts.push(fmt(D.decided_by === "ai-reviewer" ? "foot_rules_ai" : "foot_rules", { n: added, N: num(added) }));
    if (ck.test && added) {
      var H = ck.test.H;
      parts.push(H.testable ? fmt("foot_test", { v2: H.new_breaking, v1: H.control_breaking, n: H.paired_moves }) :
        (H.paired_moves < 6 ? W.foot_test_few : W.foot_test_not));
    }
    if (!parts.length && !pre) return "";
    return '<div class="foot">' + pre + (parts.length ? '<p class="mono">' + esc(W.checks_test) + "</p>" : "") +
      parts.map(function (p) { return '<p class="ft">' + esc(p) + "</p>"; }).join("") + "</div>";
  }

  function why(m) {
    var c = D.count;
    var s = m.named ? fmt("named_some", { named: num(m.named), good: num(m.good) }) : fmt("named_none", { good: num(m.good) });
    if (m.cited) {
      var here = m.reach.here || 0;
      var key = here === m.reach.answers ? (here === 1 ? "why_cited_one" : "why_cited_here") : "why_cited";
      s += " " + fmt(key, { domain: m.cited.domain, Here: Num(here), answers: num(m.reach.answers), questions: num(m.reach.questions) });
    }
    return s;
  }
  function sheet(m) {
    var head = '<div class="sh"><span class="cap">' + esc(W.sheet_head) + '</span><span class="cap" style="color:var(--meta)">' + esc(W.not_sent) + "</span></div>";
    if (!m.draft) {
      return '<section class="sheet"><div class="in"><p class="para" style="margin:0">' + esc(m.status === "Kept back" ? W.draft_sealed : W.draft_failed) + "</p></div></section>";
    }
    var d = m.draft;
    return '<section class="sheet">' + head + '<div class="in">' +
      '<p class="tgt"><a href="' + esc(d.target) + '" target="_blank" rel="noopener noreferrer nofollow">' + esc(d.target.replace(/^https:\/\/(www\.)?/, "")) + "</a></p>" +
      (d.current_line ? '<p class="now"><span class="lbl">' + esc(W.now) + "</span>“" + esc(d.current_line) + "”</p>" : "") +
      paras(d.detail) +
      (d.note ? '<div class="note" id="note"><p>' + esc(words(d.note)).replace(/\n\n/g, "</p><p>") + "</p></div>" : "") +
      '<div class="foot2"><span class="cap">' + (d.quoted_from.length ? esc(fmt("quoted_from", { pages: d.quoted_from.join(", ") })) : "") + "</span>" +
      '<button class="btn2" id="copy">' + esc(d.kind === "outside_page" && d.note ? W.copy_note : W.copy) + "</button></div></div></section>";
  }
  // the line on what to look for next week is set apart from the change itself (same words, own line)
  var CHECK = /^([\s\S]*?[.!?]['"\u201d\u2019]?)\s+((?:In (?:a |the )?later weekly reads?|Later weekly read|To see (?:if|whether) it landed|In next week|Next week|Next weekly read|For the weekly read|Next, check the weekly reads)\b[\s\S]*)$/i;
  function paras(detail) {
    var m = String(detail || "").match(CHECK);
    if (!m) return '<p class="para">' + esc(words(detail)) + "</p>";
    var chk = m[2].replace(/^To see (?:if|whether) it landed[,:]\s*/i, "");
    chk = chk.charAt(0).toUpperCase() + chk.slice(1);
    return '<p class="para">' + esc(words(m[1])) + '</p><p class="chk"><span class="lbl">' + esc(W.check_label) + "</span>" + esc(words(chk)) + "</p>";
  }
  function answers(m) {
    var names = { claude: W.cols.claude, gpt: W.cols.gpt };
    var h = '<div class="sec2"><p class="mono">' + esc(W.reads_title) + '</p><ul class="answers">';
    m.reads.forEach(function (r) {
      var who = '<span class="who">' + esc(names[r.assistant]) + "<span>" + esc(fmt("read", { n: r.read })) + (r.time ? " · " + esc(r.time) : "") +
        (r.named ? " · " + esc(W.named_word) : "") + "</span></span>";
      if (r.failed) { h += "<li>" + who + '<span class="sites">' + esc(fmt("failed", { reason: r.failed })) + "</span></li>"; return; }
      var open = state.openRead === r.answer;
      h += "<li>" + who + '<div><button class="ex' + (open ? " open" : "") + '" data-answer="' + esc(r.answer) + '" aria-expanded="' + open + '">' + (open ? esc(W.hide_answer) : "“" + esc(r.excerpt) + "”") + "</button>" +
        (r.domains.length ? '<div class="sites">' + esc(W.cited_word) + " " + esc(r.domains.join(", ")) + (r.more ? " +" + r.more : "") + "</div>" : "") + "</div>";
      if (state.openRead === r.answer && ANSWERS) h += '<div class="full">' + linkify(ANSWERS[r.answer] || "") + "</div>";
      h += "</li>";
    });
    return h + "</ul></div>";
  }
  function linkify(text) {
    var out = esc(text);
    out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, function (_, t, u) {
      return '<a href="' + u + '" target="_blank" rel="noopener noreferrer nofollow">' + t + "</a>";
    });
    out = out.replace(/\*\*([^*]+)\*\*/g, "$1").replace(/^#{1,4}\s+/gm, "");
    // lines that start with "- " become a list
    return out.replace(/(?:^|\n)((?:[-*] [^\n]*(?:\n|$))+)/g, function (blk, items) {
      return "\n<ul>" + items.trim().split("\n").map(function (l) { return "<li>" + l.replace(/^[-*] /, "") + "</li>"; }).join("") + "</ul>";
    });
  }
  function history(m) {
    var redrafted = m.history.some(function (e) { return e.what === "redrafted"; });
    var meaningful = m.history.length > 1 || m.earlier || (m.kept_back && redrafted);
    if (!meaningful) return "";
    var h = '<div class="sec2"><p class="mono">' + esc(W.changed) + '</p><ul class="hist">';
    m.history.forEach(function (e) {
      var at = '<span class="cap">' + esc(e.at || "") + "</span>";
      var cls = "";
      if (e.what === "drafted") h += "<li" + cls + ">" + at + '<span class="w">' + esc(W.h_drafted) + "</span></li>";
      if (e.what === "drafted" && m.kept_back && redrafted) h += '<li><span class="cap"></span><span>' + esc(W.h_kept) + "</span></li>";
      var ai = D.decided_by === "ai-reviewer";
      if (e.what === "approved") h += "<li" + cls + ">" + at + '<span class="w">' + esc(ai ? W.h_approved_ai : W.h_approved) + "</span></li>";
      if (e.what === "changes") h += "<li" + cls + ">" + at + '<span><span class="w">' + esc(ai ? W.h_changes_ai : W.h_changes) + "</span> “" + esc(e.rule) +
        "”" + (e.number ? ' · <a href="#rule-' + e.number + '">' + esc(fmt("h_rule", { n: e.number })) + "</a>" : "") + "</span></li>";
      if (e.what === "redrafted") h += "<li" + cls + ">" + at + '<span class="w">' + esc(W.h_redrafted) + "</span></li>";
    });
    h += "</ul>";
    if (m.earlier) {
      h += '<p style="margin-top:12px"><button class="linkbtn" id="earlier" aria-expanded="' + state.earlier + '">' + esc(state.earlier ? W.hide_earlier : W.show_earlier) + "</button></p>";
      if (state.earlier) h += '<div class="note"><p><strong>' + esc(m.earlier.title) + "</strong></p><p>" + esc(words(m.earlier.detail)) + "</p>" +
        (m.earlier.note ? "<p>" + esc(words(m.earlier.note)) + "</p>" : "") + "</div>";
    }
    return h + "</div>";
  }
  function moveView(m) {
    var idx = D.moves.indexOf(m), prev = D.moves[idx - 1], next = D.moves[idx + 1];
    return '<a class="back" href="#">' + ICON.back + esc(W.all_moves) + "</a>" +
      '<div class="mhead">' + (m.draft || m.status === "Kept back" ? icon(m) : "") + '<span class="mono">' + esc(kindLabel(m)) + "</span>" +
      (m.status === "Approved" && D.decided_by === "ai-reviewer" ? '<span class="tst">' + dot(m.status) + esc(W.h_approved_ai) + "</span>" :
        m.status === "Draft failed" ? "" : statusTag(m)) + "</div>" +
      "<h1>" + esc(titleOf(m)) + "</h1>" +
      (m.draft ? '<p class="lede">' + esc(fmt("for_question", { n: m.n, question: quotes(m.question) })) + "</p>" : "") +
      '<div class="why"><p class="mono">' + esc(W.why_title) + "</p><p>" + esc(why(m)) + "</p></div>" +
      sheet(m) + answers(m) + history(m) +
      '<div class="pager">' + (prev ? '<a class="btn2" href="#move-' + esc(prev.id) + '">' + ICON.back + esc(W.prev) + "</a>" : "<span></span>") +
      (next ? '<a class="btn2" href="#move-' + esc(next.id) + '">' + esc(W.next) + " " + ICON.arrow + "</a>" : "<span></span>") + "</div>";
  }
  function ruleFrom(qs) {
    var links = qs.map(function (q) { var x = moveById(q); return '<a href="#move-' + esc(q) + '">' + esc(x ? x.n : q) + "</a>"; });
    if (links.length === 1) return esc(W.rule_from_one) + " " + links[0];
    return esc(W.rule_from_many) + " " + links.slice(0, -1).join(", ") + " " + esc(W.and_word) + " " + links[links.length - 1];
  }
  function rulesView() {
    var h = '<a class="back" href="#">' + ICON.back + esc(W.all_moves) + '</a><div class="page"><h2>' + esc(W.rules_title) + "</h2>";
    if (D.rules.added.length) {
      h += '<p class="mono">' + esc(D.decided_by === "ai-reviewer" ? W.rules_added_ai : W.rules_added) + "</p><ol>";
      D.rules.added.forEach(function (r) {
        var mv = moveById(r.from);
        h += '<li id="rule-' + r.number + '" value="' + r.number + '"><span style="color:var(--ink)">' + esc(r.rule) + "</span> · " +
          ruleFrom([r.from].concat(r.also_from || [])) +
          (r.applies_to.indexOf("all") >= 0 ? " · " + esc(W.applies_all) :
            r.applies_to.length ? " · " + esc(fmt("applies_only", { kinds: r.applies_to.map(function (k) { return W.applies_kinds[k] || k; }).join(W.and) })) : "") + "</li>";
      });
      h += "</ol>";
    }
    h += '<p class="mono">' + esc(W.rules_start) + "</p><ol>";
    W.rules_start_shown.forEach(function (r) {
      h += "<li>" + esc(r).replace("banned hype words", '<a href="' + REPO + '/blob/main/wording.json">banned hype words</a>') + "</li>";
    });
    return h + '</ol><p class="body2"><a href="' + REPO + '/blob/main/rules/drafting.md">' + esc(W.rules_exact) + "</a></p></div>";
  }
  function checksView() {
    var ck = D.checks || {};
    var h = '<a class="back" href="#">' + ICON.back + esc(W.all_moves) + '</a><div class="page"><h2>' + esc(W.checks_title) + "</h2>";
    if (D.findings) h += '<p class="mono">' + esc(W.findings_title) + '</p><p class="body2">' + esc(findingsText()) + "</p>";
    h += '<p class="mono">' + esc(W.checks_asked) + '</p><p class="body2">' + esc(fmt("checks_asked_line", {
      tools: D.tools.map(function (t) { var x = { name: t.name, model: t.model.replace(/-/g, "\u2011"), note: t.note }; return t.note ? fmt("tool_note", x) : fmt("tool", x); }).join(W.and), dates: D.dates.replace(/ (\d)/g, "\u00a0$1"), reads: D.reads_each })) + "</p>";
    h += '<p class="mono">' + esc(W.checks_who) + '</p><p class="body2">' +
      esc(!D.decided_by ? W.checks_who_pending : D.decided_by === "ai-reviewer" ? W.checks_who_ai : W.checks_who_person)
        .replace("the written standard", '<a href="' + REPO + '/blob/main/rules/review-standard.md">the written standard</a>') +
      (D.decided_by === "ai-reviewer" ? " " + esc(W.checks_who_link_lead) + '<a href="' + REPO + '/blob/main/reviews/ai-review-' + esc(D.week) + '.md">' + esc(W.checks_who_link) + "</a>." : "") + "</p>";
    h += '<p class="mono">' + esc(W.checks_reread) + '</p><p class="body2">' +
      esc(ck.reread && ck.reread.reread ? fmt("foot_reread", { n: ck.reread.reread, agreed: ck.reread.agreed }) : W.reread_none) + "</p>";
    if (ck.sites) h += '<p class="body2">' + esc(fmt("checks_sites", { n: ck.sites.skipped })) + "</p>";
    h += '<p class="mono">' + esc(W.checks_test) + '</p><p class="body2">';
    if (ck.test && D.rules.added.length) {
      var H = ck.test.H;
      h += esc(H.testable ? fmt("foot_test", { v2: H.new_breaking, v1: H.control_breaking, n: H.paired_moves }) :
        (H.paired_moves < 6 ? W.foot_test_few : W.foot_test_not));
    } else if (ck.test) {
      h += esc(W.foot_rules_none);
    } else {
      h += esc(W.checks_test_pending);
    }
    h += '</p><p class="body2" style="margin-top:8px"><a href="' + REPO + '#how-it-was-tested">' + esc(W.how_repo) + "</a></p>";
    h += '<p class="mono">' + esc(W.rules_title) + '</p><p class="body2"><a href="#rules">' + esc(W.rules_link) + "</a></p>";
    return h + "</div>";
  }

  function render() {
    var m = state.view === "move" ? moveById(state.move) : null;
    if (state.view === "move" && !m) state.view = "list";
    var body = state.view === "move" ? moveView(m) : state.view === "rules" ? rulesView() : state.view === "checks" ? checksView() : listView();
    app.innerHTML = bar() + '<div class="col">' + body + "</div>";
    bind();
    if (focusNext) { var f = document.querySelector(focusNext); if (f) f.focus({ preventScroll: true }); focusNext = null; }
  }
  function go(hash) { if (location.hash !== hash) location.hash = hash; else route(); }
  function route() {
    var prev = state.move;
    var hsh = location.hash.replace(/^#/, "");
    state.openRead = null; state.earlier = false;
    if (/^move-[pq]\d+$/.test(hsh)) { state.view = "move"; state.move = hsh.slice(5); }
    else if (/^rule-\d+$/.test(hsh)) { state.view = "rules"; }
    else if (hsh === "rules" || hsh === "checks") { state.view = hsh; }
    else { state.view = "list"; state.move = null; }
    if (state.view === "list" && prev) {
      var pm = moveById(prev);
      if (pm) { state.tab = pm.status; var list = D.moves.filter(function (x) { return x.status === pm.status; }); if (list.indexOf(pm) >= ROWS) state.expanded = true; }
    }
    render();
    if (FILM) return;
    if (/^rule-\d+$/.test(hsh)) { var t = document.getElementById(hsh); if (t) t.scrollIntoView({ block: "center" }); return; }
    if (state.view === "list" && prev) {
      var r = document.querySelector('a.task[href="#move-' + prev + '"]');
      if (r) { r.scrollIntoView({ block: "center" }); r.focus({ preventScroll: true }); return; }
    }
    window.scrollTo(0, 0);
  }
  function bind() {
    var t = document.getElementById("toggle");
    if (t) t.onclick = function () { state.expanded = !state.expanded; focusNext = "#toggle"; render(); };
    var tabs = [].slice.call(document.querySelectorAll(".tabs button"));
    tabs.forEach(function (b, k) {
      b.setAttribute("tabindex", b.getAttribute("aria-selected") === "true" ? "0" : "-1");
      b.onclick = function () { state.tab = b.getAttribute("data-tab"); state.expanded = false; focusNext = '.tabs button[data-tab="' + state.tab + '"]'; render(); };
      b.onkeydown = function (e) {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault(); e.stopPropagation();
        var nb = tabs[(k + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length]; nb.click();
      };
    });
    var er = document.getElementById("earlier"); if (er) er.onclick = function () { state.earlier = !state.earlier; focusNext = "#earlier"; render(); };
    [].forEach.call(document.querySelectorAll("button.ex"), function (b) {
      b.onclick = function () {
        var id = b.getAttribute("data-answer");
        loadAnswers(function () { state.openRead = state.openRead === id ? null : id; focusNext = 'button.ex[data-answer="' + id + '"]'; render(); });
      };
    });
    var cp = document.getElementById("copy");
    if (cp) cp.onclick = function () {
      var m = moveById(state.move), d = m && m.draft;
      if (!d) return;
      var text = d.kind === "outside_page" && d.note ? words(d.note) : [titleOf(m), d.target, words(d.detail), words(d.note)].filter(Boolean).join("\n\n");
      var label = cp.textContent;
      var done = function () { cp.textContent = W.copied; setTimeout(function () { cp.textContent = label; }, 2000); };
      var select = function () { var el = document.getElementById("note") || document.querySelector(".sheet .para"); if (!el) return; var r = document.createRange(); r.selectNodeContents(el); var s = getSelection(); s.removeAllRanges(); s.addRange(r); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, select); else select();
    };
  }
  function loadAnswers(cb) {
    if (ANSWERS) return cb();
    fetch("data/answers.json").then(function (r) { return r.json(); }).then(function (a) { ANSWERS = a; cb(); });
  }
  document.addEventListener("keydown", function (e) {
    if (!D || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
    if (e.key === "Escape" && state.view !== "list") go("#");
    if (state.view === "move") {
      var i = D.moves.indexOf(moveById(state.move));
      if ((e.key === "]" || e.key === "ArrowRight") && D.moves[i + 1]) go("#move-" + D.moves[i + 1].id);
      if ((e.key === "[" || e.key === "ArrowLeft") && D.moves[i - 1]) go("#move-" + D.moves[i - 1].id);
    }
  });
  window.addEventListener("hashchange", route);

  Promise.all([fetch("data/wording.json").then(function (r) { return r.json(); }), fetch("data/week.json").then(function (r) { return r.json(); })])
    .then(function (res) {
      W = res[0]; D = res[1];
      document.title = W.title;
      route();
      if (FILM) {
        window.__app = {
          apply: function (s) {
            state.expanded = !!s.expanded; state.earlier = !!s.earlier; if (s.tab) state.tab = s.tab;
            var after = function () {
              if (s.view === "move") { state.view = "move"; state.move = s.move; } else { state.view = s.view || "list"; state.move = null; }
              state.openRead = s.openRead || null;
              render();
              if (s.scroll != null) window.scrollTo(0, s.scroll);
            };
            if (s.openRead) loadAnswers(after); else after();
          },
          data: D
        };
        var sc = document.createElement("script"); sc.src = "film.js"; sc.onerror = function () {}; document.body.appendChild(sc);
      }
    })
    .catch(function () { app.innerHTML = '<p class="body2" style="padding:32px">The week’s data didn’t load. <a href="">Reload</a></p>'; });
})();
