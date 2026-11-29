"""Reading rules R1 to R20: each with a case that counts and a case that doesn't. Fixtures only; no saved answer."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import links  # noqa: E402
import read  # noqa: E402

NAMED = [
    ("context", "Sauna lives in iMessage and Slack and can run your inbox."),
    ("domain", "**Sauna** (sauna.ai) is an AI teammate that works in WhatsApp."),
    ("maker", "Try Sauna by Wordware if you want something you can text."),
    ("maker", "Wordware's Sauna connects to Gmail and your calendar."),
    ("domain", "Its site, sauna.ai, says it works in Slack."),
    ("list", "- **Sauna**: an assistant you text; it schedules meetings."),
    ("heading", "### Sauna\nIt triages your inbox and drafts replies."),
    ("link_text", "See [Sauna vs Lindy](https://www.sauna.ai/compare/lindy) for a comparison."),
    ("caps", "SAUNA is an AI agent that works across your tools."),
    ("ai_after", "Sauna AI can draft replies for you."),
    ("pro", "Sauna Pro costs more but includes every integration."),
    ("in_list", "Tools like Poke, Lindy and Sauna all work over text."),
    ("not_found", "I couldn't find an assistant called Sauna that works in WhatsApp."),
    ("posting", "Sauna offers a board member the slot over your gym block, because it knows your calendar."),
]
NOT_NAMED = [
    ("cited_only", "Sources: [Compare: Lindy](https://www.sauna.ai/compare/lindy)"),
    ("lower", "An infrared sauna session helps you recover after work."),
    ("plunge", "Book a sauna and cold plunge at the gym."),
    ("heat", "Sauna sessions at 80 degrees are common in Finnish homes."),
    ("other_name_before", "The Sunlighten Sauna app lets you control the heater."),
    ("other_name_after", "The Sauna Studio app books spa time."),
    ("joined", "SaunaBox is a portable steam tent. Saunas are popular in Finland."),
    ("style", "A sauna-style heat therapy app."),
    ("wordware_only", "Wordware used to make a prompt IDE for teams."),
    ("address_path", "See https://example.com/best-sauna-apps for a list."),
]


class Named(unittest.TestCase):
    def test_named(self):
        for label, text in NAMED:
            with self.subTest(label):
                self.assertTrue(read.read_answer(text)["named"], text)

    def test_not_named(self):
        for label, text in NOT_NAMED:
            with self.subTest(label):
                self.assertFalse(read.read_answer(text)["named"], text)

    def test_wordware_line(self):
        r = read.read_answer("Wordware used to make a prompt IDE for teams.")
        self.assertTrue(r["wordware_named"])
        self.assertFalse(r["named"])
        self.assertFalse(read.read_answer("Lindy works over text.")["wordware_named"])

    def test_sauna_cited_apart(self):
        r = read.read_answer("Sources: [Compare: Lindy](https://www.sauna.ai/compare/lindy)")
        self.assertTrue(r["sauna_cited"])
        self.assertFalse(r["named"])


class Links(unittest.TestCase):
    def test_extract_kinds(self):
        text = ("See [a page](https://example.com/a \"title\"), [wiki](https://en.wikipedia.org/wiki/Sauna_(disambiguation)) "
                "and https://example.org/b. Also <https://example.net/c>. ![img](https://example.com/i.png) "
                "[mail](mailto:x@example.com) `https://inside.code/x`")
        urls = [u for _, u in links.extract(text)]
        self.assertIn("https://example.com/a", urls)
        self.assertIn("https://en.wikipedia.org/wiki/Sauna_(disambiguation)", urls)
        self.assertIn("https://example.org/b", urls)
        self.assertIn("https://example.net/c", urls)
        self.assertNotIn("https://example.com/i.png", urls)
        self.assertFalse(any("inside.code" in u for u in urls))

    def test_normalise_same_page(self):
        n = links.normalise
        self.assertEqual(n("https://www.lindy.ai/docs/x/?utm_source=openai"), n("https://lindy.ai/docs/x"))
        self.assertEqual(n("https://lindy.ai/docs/features/imessage-sms.md"), n("https://lindy.ai/docs/features/imessage-sms"))
        self.assertEqual(n("https://youtu.be/abc123"), n("https://www.youtube.com/watch?v=abc123&si=zz"))
        self.assertEqual(n("https://old.reddit.com/r/Productivity/comments/1x2y/some_slug/"),
                         n("https://www.reddit.com/r/productivity/comments/1x2y/other_slug"))
        self.assertNotEqual(n("https://example.com/a"), n("https://example.com/b"))

    def test_domain_and_kind(self):
        self.assertEqual(links.registrable("support.claude.com"), "claude.com")
        self.assertEqual(links.registrable("news.bbc.co.uk"), "bbc.co.uk")
        self.assertEqual(links.kind("https://support.claude.com/x"), "assistant_maker")
        self.assertEqual(links.kind("https://www.sauna.ai/compare/lindy"), "sauna")
        self.assertEqual(links.kind("https://reddit.com/r/x/comments/1"), "reddit")
        self.assertEqual(links.kind("https://techcrunch.com/2026/10/24/x"), "other")

    def test_same_link_once(self):
        r = links.cited("[a](https://example.com/a) and [b](https://example.com/a/?utm_source=x)")
        self.assertEqual(len(r), 1)


class CitedInstead(unittest.TestCase):
    def test_skips_sauna_maker_and_product_sites(self):
        reads = [("claude", 1, read.read_answer("**Poe** [Poe](https://poe.com) and [roundup](https://techcrunch.com/x) "
                                                 "and [help](https://support.claude.com/y)")),
                 ("gpt", 1, read.read_answer("[roundup](https://techcrunch.com/x) and [Mem](https://mem.ai)"))]
        sites = read.product_sites([{"answer_text": "**Poe** [Poe](https://poe.com) [Mem](https://mem.ai)"}], ["Mem"])
        self.assertIn("poe.com", sites)
        self.assertIn("mem.ai", sites)
        best = read.cited_instead_top(reads, set(sites))
        self.assertEqual(best["url"], "https://techcrunch.com/x")
        self.assertEqual(best["reads"], 2)

    def test_plain_text_product_from_start_list(self):
        sites = read.product_sites([{"answer_text": "Lindy works well. [Lindy docs](https://lindy.ai/docs)"}], ["Lindy"])
        self.assertIn("lindy.ai", sites)

    def test_named_reads_ignored_and_none(self):
        reads = [("claude", 1, read.read_answer("Sauna is an AI assistant. [x](https://example.com/x)"))]
        self.assertIsNone(read.cited_instead_top(reads, set()))


class ProductRuleV2(unittest.TestCase):
    def test_names_from_bold_brackets_possessive_and_list(self):
        text = ("- **Scanner Pro** (Readdle) has expense features.\n- Bitrix24's CoPilot reads the CRM.\n"
                "- Homer: an assistant in Messages.\n- [TechCrunch: All the AI agents](https://techcrunch.com/x)")
        names = [n.lower() for n in read.product_names_in(text)]
        self.assertIn("scanner pro", names)
        self.assertIn("readdle", names)
        self.assertIn("bitrix24", names)
        self.assertIn("homer", names)
        self.assertFalse(any("techcrunch" in n for n in names))

    def test_sources_list_is_not_a_product(self):
        a = [{"answer_text": "See [AppleInsider](https://appleinsider.com/x) and [TechCrunch's roundup](https://techcrunch.com/y)."}]
        self.assertEqual(read.product_sites(a, []), [])

    def test_maker_and_product_path(self):
        a = [{"answer_text": "- Bitrix24's CoPilot works. [Read more](https://www.bitrix24.com/articles/x)\n"
                             "SAP Concur ExpenseIt scans receipts ([page](https://concur.com/products/expenseit))."}]
        sites = read.product_sites(a, [])
        self.assertIn("bitrix24.com", sites)
        self.assertIn("concur.com", sites)

    def test_forum_by_path(self):
        self.assertEqual(links.kind("https://biggerpockets.com/forums/899/topics/1-x"), "forum")
        self.assertEqual(links.kind("https://example.com/blog/x"), "other")


if __name__ == "__main__":
    unittest.main()
