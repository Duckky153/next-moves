# Decisions

Each choice and why.

## What it's for

- **Act on the answers, not only count them.** A count of how often an assistant names Sauna is a start. The useful part is the next move for each question where it doesn't: which Sauna page should answer it, or which page the assistants trust instead.
- **A reviewer decides.** Each move in the review set is approved, or sent back with the rule future drafts should follow. This week an AI reviewer made those decisions, not a person. Nothing is sent or posted by the system.
- **Corrections should carry over.** A rule written about one move only matters if it changes the next drafts. So some moves are kept back from review, drafted again with and without the new rules, and checked by a model from another company that isn't told which draft is which.

## The questions

- **Forty questions, written from Sauna's own pages.** Each one is something Sauna's pages say it does, with the exact line as its basis. A question about something Sauna doesn't do would make a miss look like a gap.
- **No product names in a question.** A question that names a product invites a claim about that product. Platforms (iMessage, WhatsApp, Slack, email) are fine.
- **Frozen.** A changed list is a new version, never an edit. Before freezing, a second model read every question for wording that points at one product.

## Asking

- **Two assistants, through their own command-line tools, with web search on:** Claude Code (claude-sonnet-5-5) and Codex (gpt-6-luna). Neither is the consumer app a buyer uses, so the page never says "ChatGPT says". They stand in for what a buyer might see, and the page names them once.
- **Three reads each.** Answers change from one read to the next. Three reads per tool per question shows that spread without pretending to measure it.
- **A read counts only if the tool searched.** An answer from memory isn't a read of what the web says this week.
- **Clean setups.** Both tools run from empty folders, with no settings, no plugins beyond Claude Code's built-in ones, and Codex's connected apps switched off. Every read is checked for that, and for anything personal.

## Reading

- **Code reads every answer, from written rules.** "Named" means the product Sauna. A sauna you sit in doesn't count, and neither does the word inside another name. The rules and their edge cases are in `rules/reading.md`, each with a test.
- **Named, not recommended.** The reading never judges whether an answer recommended Sauna or put it first.
- **A second look where it matters.** A model from another company re-reads every answer that mentions Sauna or links its site. It also checks the top pages cited instead and skips company websites, since a note to another product's site makes no sense. It isn't perfect: this week it judged the same Jotform page a company website for one question and not for another.

## Drafting

- **Four kinds of move:** change a Sauna page, brief a new one, a note from the Sauna team to a publication whose page the answers cite, or a brief about a community thread (never text to post there).
- **Sauna facts quoted word for word.** Code checks every line a draft quotes as a Sauna fact against the page it came from. The new copy a draft proposes is checked for banned words and product names, not against Sauna's pages.
- **No competing product named or compared** in any draft. Tools Sauna works with (Slack, Gmail, DocuSign) can be named, as Sauna's own pages name them. Code checks against the week's product-name list, which missed Jotform: the note for question 35 names it.
- **Starting rules** follow Sauna's own guide for writing in its name.

## The test of the new rules

- **Kept back, drafted both ways.** Kept-back moves are drafted again with the new rules and once more without them. The comparison is between the same moves, of the same kind.
- **The checker isn't told which is which.** OpenAI's model, through Codex with no web search, checks each draft against each new rule that applies to its kind. In practice the first checker tried couldn't decide on 18 of 25 rule checks (22 with a sharper wording), so it was replaced before anything was locked.
- **What decides the result was locked before the scored week:** the questions, the reading rules and code, the prompts, the drafting rules, the review standard, the checks and the pass rules. Four changes were made during the week, each locked as a new version with its reason (`lock.json`, `CHANGES.md`): the drafting cap, merging identical rules, the own-rule count (after the rule test ran) and a note in the decisions file. The week's product-name list was cleaned by hand and logged, not locked.

## The look

- **Sauna's own guide for apps, and its working review desk:** the painted sky with the work on one off-white window (the guide's own shell for apps, loaded from Sauna's site; the address the guide gives redirects to www.sauna.ai), its colours, its two fonts (Besley and Hanken Grotesk, both under the Open Font License), system monospace for small labels as the review desk sets them, the review desk's task rows (a line mark for the kind of move, the title, the question, the status) and a focused page for each move. No logo or wordmark.
- **One accent.** Forest green marks only a move that waits for a decision.

## Left out

Questions that name products, rankings or counts of other products, paid-ads or traffic numbers, a weekly schedule, and any claim that a move worked. Nothing has been shipped, so nothing could have worked yet.
