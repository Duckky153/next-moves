"""The page: its wording, what it may load, and what it may never do. Each check has a clean and a broken case."""
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import wording  # noqa: E402

PAGE = json.loads((ROOT / "wording.json").read_text())["page"]
APP = (ROOT / "site" / "app.js").read_text()
HTML = (ROOT / "site" / "index.html").read_text()
CSS = (ROOT / "site" / "style.css").read_text()


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


class Wording(unittest.TestCase):
    def test_every_page_string_passes(self):
        rules = set(PAGE.get("rules_start_shown", []))
        for s in strings(PAGE):
            with self.subTest(s=s):
                self.assertEqual(wording.problems(s, rule_or_reason=s in rules), [], s)

    def test_the_test_catches_planted_words(self):
        for bad in ("Sauna is missing from these answers.", "We guarantee a mention.", "Sauna — the assistant",
                    "This is a game-changer.", "As a user, I love it."):
            with self.subTest(bad=bad):
                self.assertTrue(wording.problems(bad), bad)

    def test_quoted_words_allowed_in_rules_only(self):
        rule = 'Don\'t use the word "guarantee" in a note.'
        self.assertEqual(wording.problems(rule, rule_or_reason=True), [])
        self.assertTrue(wording.problems(rule.replace('"', "")))

    def test_banned_page_words(self):
        text = " ".join(strings(PAGE)).lower()
        for w in ("blind", "built with", "made by", "not affiliated", "unofficial", "chatgpt says", "needs a decision",
                  "to review"):
            with self.subTest(w=w):
                self.assertNotIn(w, text)


class Loads(unittest.TestCase):
    def test_no_outside_hosts_for_code_styles_or_fonts(self):
        for src in (APP, HTML, CSS):
            self.assertIsNone(re.search(r"(src|href)=[\"']https?://(?!github\.com/)", src))
            self.assertNotIn("fonts.googleapis", src)
        self.assertIn("fonts/Besley-latin.woff2", CSS)

    def test_no_browser_storage(self):
        for w in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
            self.assertNotIn(w, APP)

    def test_answers_render_as_text(self):
        self.assertIn("function linkify(text)", APP)
        self.assertRegex(APP, r"var out = esc\(text\)")
        self.assertIn('rel="noopener noreferrer nofollow"', APP)

    def test_film_hook_local_only(self):
        self.assertIn('location.hostname === "127.0.0.1"', APP)
        self.assertIn("window.__app", APP)

    def test_page_strings_live_in_wording(self):
        # app.js may hold markup and one fallback line for when the wording file itself fails to load
        sentences = re.findall(r"[\"']([A-Z][a-z]+(?: [a-z']+){3,}[.?!])[\"']", APP)
        self.assertEqual(sentences, [])


if __name__ == "__main__":
    unittest.main()
