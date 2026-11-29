"""The engine's guards, on fixtures only (no model, no network): limits, overage, plugins, Codex items, the split,
rules by kind, the paired test, the rule box, the review page and its server."""
import json
import pathlib
import re
import sys
import threading
import unittest
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ask  # noqa: E402
import loop  # noqa: E402
import wording  # noqa: E402


def claude_stream(rate=None, result=None, models=("claude-sonnet-5-5", "claude-haiku-5-5"), plugins=None, tools=("WebSearch",)):
    plugins = plugins if plugins is not None else [{"name": n, "path": "builtin"} for n in ask.SETTINGS["assistants"]["claude"]["builtin_plugins"]]
    evs = [{"type": "system", "subtype": "init", "model": "claude-sonnet-5-5", "tools": list(tools), "mcp_servers": [],
            "plugins": plugins},
           {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "WebSearch", "input": {"query": "x"}}]}}]
    if rate is not None:
        evs.append({"type": "rate_limit_event", "rate_limit_info": rate})
    evs.append(result or {"type": "result", "subtype": "success", "is_error": False,
                          "result": "An answer long enough to count as an answer here.",
                          "modelUsage": {m: {"webSearchRequests": 1} for m in models}})
    return "\n".join(json.dumps(e) for e in evs)


OK_RATE = {"status": "allowed", "overageStatus": "rejected", "isUsingOverage": False}


class Rates(unittest.TestCase):
    def test_rate_problem(self):
        self.assertIsNone(ask.rate_problem([OK_RATE]))
        self.assertEqual(ask.rate_problem([dict(OK_RATE, status="rejected")]), "limit")
        self.assertEqual(ask.rate_problem([dict(OK_RATE, isUsingOverage=True)]), "overage in use")
        self.assertEqual(ask.rate_problem([dict(OK_RATE, overageStatus="allowed")]), "overage not switched off")

    def test_limit_text(self):
        for s in ("You've hit your usage limit", "Rate limit reached", "Error 429: too many requests"):
            self.assertTrue(ask.LIMIT_TEXT.search(s), s)
        self.assertIsNone(ask.LIMIT_TEXT.search("Here are three assistants that schedule meetings."))

    def test_codex_error_messages_kept(self):
        log = "\n".join(json.dumps(e) for e in [{"type": "thread.started"},
                                                 {"type": "error", "message": "You've hit your usage limit."}])
        p = ask.parse_codex(log)
        self.assertTrue(p["failed"])
        self.assertTrue(ask.LIMIT_TEXT.search(" ".join(p["messages"])))

    def test_claude_parse_reads_rate_and_plugins(self):
        p = ask.parse_claude(claude_stream(rate=OK_RATE))
        self.assertEqual(p["rate"], [OK_RATE])
        self.assertEqual(len(p["init"]["plugins"]), 4)


class Split(unittest.TestCase):
    def test_sizes(self):
        self.assertEqual(min(loop.REVIEW_SIZE, 8 // 2), 4)
        self.assertEqual(min(loop.REVIEW_SIZE, 38 // 2), 10)
        self.assertEqual(min(loop.REVIEW_SIZE, 1 // 2), 0)

    def test_applies(self):
        self.assertTrue(loop.applies({"applies_to": ["all"]}, "new_page"))
        self.assertTrue(loop.applies({"applies_to": ["change_page"]}, "change_page"))
        self.assertFalse(loop.applies({"applies_to": ["change_page"]}, "outside_page"))

    def test_rules_text_shows_kinds(self):
        import tempfile
        week = "Ptest"
        d = loop.wk(week)
        d.mkdir(parents=True, exist_ok=True)
        try:
            (d / "rules-added.json").write_text(json.dumps({"added": [
                {"number": 17, "rule": "Point at the role's own page.", "applies_to": ["change_page"]},
                {"number": 18, "rule": "One change per move.", "applies_to": ["all"]}]}))
            text = loop.rules_text_with(week)
            self.assertIn("17. Point at the role's own page. (applies to change_page moves)", text)
            self.assertIn("18. One change per move. (applies to every kind of move)", text)
        finally:
            (d / "rules-added.json").unlink()
            d.rmdir()


class RuleBox(unittest.TestCase):
    def test_contractions_are_not_quotes(self):
        self.assertTrue(wording.problems("Don't name Lindy or say it's better than Sauna's page.", rule_or_reason=True,
                                         products=["Lindy"]))

    def test_quoted_banned_word_allowed(self):
        self.assertEqual(wording.problems("Don't write 'as a user' in a note.", rule_or_reason=True), [])
        self.assertEqual(wording.problems('Never say "guarantee".', rule_or_reason=True), [])

    def test_product_never_exempt_by_quotes(self):
        self.assertTrue(wording.problems('Don\'t mention "Lindy".', rule_or_reason=True, products=["Lindy"]))


class ReviewPage(unittest.TestCase):
    def test_enter_never_approves(self):
        src = (ROOT / "review_page.py").read_text()
        self.assertIn('<button type="button" class="big go" id="approve">Approve</button>', src)
        self.assertIn('<button type="submit" class="big go">Save the rule</button>', src)
        self.assertIn('id="approve">Approve</button>', src)
        self.assertNotIn('type="submit" class="big go" id="approve"', src)
        self.assertIn('f.onsubmit = ev => {{ ev.preventDefault();', src)

    def test_server_binds_local_and_refuses_without_week(self):
        import serve
        src = (ROOT / "serve.py").read_text()
        self.assertIn('ThreadingHTTPServer(("127.0.0.1", port)', src)
        serve.Handler.week = None
        srv = serve.http.server.ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            port = srv.server_address[1]
            req = urllib.request.Request(f"http://127.0.0.1:{port}/decide", data=b"{}", method="POST",
                                         headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(cm.exception.code, 404)
            serve.Handler.week = "Pnone"
            req = urllib.request.Request(f"http://127.0.0.1:{port}/decide", data=b"q=1", method="POST",
                                         headers={"Content-Type": "text/plain", "Origin": "https://example.com"})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(cm.exception.code, 403)
        finally:
            serve.Handler.week = None
            srv.shutdown()

    def test_run_sh_serves_no_review(self):
        self.assertNotIn("review", (ROOT / "run.sh").read_text())


class NoThrowawayHomes(unittest.TestCase):
    def test_no_sign_in_copies_left(self):
        for root in ("/private/tmp/nextmoves", "/private/tmp/nextmoves-probe", "/private/tmp/sauna-smoke"):
            p = pathlib.Path(root)
            if p.exists():
                self.assertEqual([str(x) for x in p.rglob("auth.json")], [], root)
        self.assertEqual([str(x) for x in ROOT.rglob("auth.json")], [])


if __name__ == "__main__":
    unittest.main()
