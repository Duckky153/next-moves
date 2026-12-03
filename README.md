# Next moves

A weekly check of whether AI assistants name Sauna, with a proposed next move for each question where they don't.

Every week it asks Claude Code and Codex forty questions someone new to Sauna might ask, with web search on, three times each. Code reads every answer for whether Sauna is named and which pages are cited. Where Sauna mostly isn't named, a model drafts one next move. A reviewer approves each move in a review set or sends it back with a rule, and the rules shape the next drafts.

**The week of Nov 23, 2026:** Sauna was named in 0 of 240 answers (0 of 120 from each tool), and no answer cited a sauna.ai page, so all 40 questions got a drafted move. An AI reviewer sent 7 of the 10 reviewed moves back, which made 4 new rules. 19 held-back moves came out the same kind of move both ways: drafted with the new rules, 6 of the 19 broke at least one of them; without, 18 of the 19 did.

**The page:** https://duckky153.github.io/next-moves/

![Next moves](screenshots/page.png)

## What the week shows

- **Sauna's site never came up.** None of the 6,528 search results the two tools saw was on sauna.ai.
- **The answers cited product sites and roundups, not communities.** Of 1,035 cited links, 539 were on the week's list of product sites, Reddit had none and YouTube one. Zapier's pages (blog posts, templates and automation guides) were cited for 20 of the 40 questions.
- **Codex mostly looked up brands it already knew.** 321 of its 408 searches included "official" or "site:".
- **Most current drafts fix Sauna's own pages.** Of the 39 current drafts, 34 change a Sauna page and 5 are notes to publications. The first drafts were 20 page changes, 15 new pages and 5 notes; rule 18 turned new pages into page changes.

## Try it

```
./run.sh                            # the page at http://127.0.0.1:5171/ from the saved week
python3 nextmoves.py show 2026-W48  # the week in the terminal: each question, both tools' marks, the page cited instead
python3 nextmoves.py recount 2026-W48   # reads every saved answer again with the written rules and compares
python3 build.py 2026-W48 --check   # rebuilds the page's data from the saved week and checks it matches
python3 summaries.py 2026-W48       # the week's numbers, from the saved files
./test.sh                           # every test
```

Python 3.9 or later, standard library only. No key and no model are needed: every answer, check and draft is saved in `runs/` and `answers/`.

## What happens each week

1. **Ask.** Forty frozen questions (`questions.json`) go to Claude Code (claude-sonnet-5-5; its log also reports claude-haiku-5-5 for some steps) and Codex (set to gpt-6-luna; its log doesn't report which model answered). Each runs through its own command-line tool with web search on, three times, from clean folders, with the same instruction (`prompts/ask.txt`). A read counts only if the tool searched.
2. **Read.** Code marks each answer: Sauna named or not, Wordware named, a sauna.ai page cited, and every page it links (`rules/reading.md`, each rule with a test).
3. **Check.** A model from another company (TypeSafe's Jev) re-reads every answer that mentions Sauna or links its site. It also looks at the top pages cited instead and skips company websites, so notes go to publications.
4. **Draft.** Where Sauna is named in fewer than half of a question's reads, Claude Opus drafts one move (`prompts/draft-system.txt`, `rules/drafting.md`). A move changes a Sauna page, briefs a new page, is a note from the Sauna team to a publication the answers cite, or briefs a community thread with nothing to post. Code checks every draft: real targets, every Sauna line it quotes found word for word on Sauna's pages, no product from the week's list named, no banned words.
5. **Decide.** A review set of up to ten moves is decided on a local review page: approve, or write the rule future drafts of that kind should follow. The other moves are held back.
6. **Redraft and test.** The sent-back moves and every held-back move are drafted again with the new rules, and every held-back move once more without them. OpenAI's model through Codex, with no web search and not told which draft is which, checks each draft against each new rule that applies to it.
7. **Build the page** from the saved files only.

## Who decided this week

An AI reviewer decided this week's review set, not a person. It was a fresh Claude agent that hadn't seen how the moves were made, working only from the written standard (`rules/review-standard.md`). It approved 3 of the 10 moves and sent 7 back with 4 rules. Its reason for each move is in `reviews/ai-review-2026-W48.md`. The drafting rules file, locked before the week, still says the person who decided writes the rules; this week that was the AI reviewer. In normal use a person makes these decisions on the local review page (`python3 nextmoves.py review <week>`). Nothing is sent or posted by the system: an approval records a decision and nothing else.

## How it was tested

- `./test.sh` runs 38 tests: the reading rules on fixed sample answers, the page's wording, and the engine's guards (limits, isolation, the split, rules by kind, the review page and its server).
- `python3 build.py 2026-W48 --check` rebuilds the page's data from the saved week and checks that it matches what's published.
- **The rule test.** The 30 held-back moves were never reviewed. Each was drafted twice more in fresh sessions, in shuffled order: once with the 16 starting rules plus the 4 new ones, and once with the starting rules only. OpenAI's model through Codex, not told which draft was which, checked every draft against each new rule that applies to its kind. It graded 106 drafts, answering yes or no for each rule.
  - In 19 of the 30 pairs both drafts were the same kind. There, 6 drafts written with the new rules broke at least one of them, against 18 written without them. The bar, set before the week, was at most half: it's met. Across all 30 pairs: 8 against 29.
  - Rule 20 ("Name only one thing to look for in a later weekly read") is behind 16 of the 18 breaks without the new rules. The grader reads it more strictly than the reviewer who wrote it, counting "names Sauna or cites this page" as two things. Leaving rule 20 out, it's 6 of 19 against 14 of 19, still within the bar.
  - In the other 11 pairs the new rules changed the kind, every time from a new page to a change to an existing Sauna page, which is what rule 18 asks.
  - The test shows the drafter follows the rules it's given. It doesn't show the rules are good ones.
- **The moves sent back.** The grader found that all 7 first drafts broke the rule written for them. Of the redrafts, 3 of the 4 that kept their kind followed their rule. Two changed from a new page to a page change, as rule 18 asks. Question 23's redraft failed the code checks twice. Counting that failure, as the bar's wording does, it's 3 of 5, which misses the bar of 3 in 4. The grader also marked question 7's redraft as breaking rule 17, but that redraft makes one edit and leaves the FAQ as it is, so that mark looks like a grader error.
- **One count was corrected after the rule test ran.** The own-rule count first covered only 4 of the 7 sent-back moves and read 2 of 3. `CHANGES.md` has the details.
- **What it cost.** Claude Code and Claude Opus ran on an existing subscription with extra usage switched off. The list-price equivalent was $4.06 for the 120 Claude Code asks and $20.19 for the 158 drafting calls, $24.25 together, not a bill (`runs/2026-W48/costs.json`). Codex ran on a free plan. Jev's re-reads and checks for the whole build came to under one cent, under a hard cap of $0.50.

## Running a new week

You need Claude Code and Codex signed in, and `TYPESAFE_API_KEY` for the re-read (a few cents a week, under a hard cap of $0.50 checked before every request). Drafting also needs a saved copy of Sauna's pages in `pages/`, and the privacy check needs a private word list in `local/`; neither is published.

```
python3 nextmoves.py ask week 2026-W49      # about an hour: 240 answers
python3 nextmoves.py read 2026-W49
python3 nextmoves.py reread 2026-W49 --live # the re-read and the check of cited pages
python3 nextmoves.py round1 2026-W49        # drafts every move; held-back drafts are sealed
python3 nextmoves.py review 2026-W49        # the review page at http://127.0.0.1:5172/review
python3 nextmoves.py rules 2026-W49         # each change request becomes a rule, then locked
python3 nextmoves.py redraft 2026-W49       # the redraft and the control
python3 nextmoves.py measure 2026-W49 --live
python3 build.py 2026-W49
```

## Limits

- Claude Code and Codex aren't the consumer apps a buyer uses. They stand in for them. ChatGPT, Perplexity, Gemini and Google's AI answers aren't read.
- Answers change from read to read. Three reads per tool show the spread; they don't measure it precisely.
- The forty questions come from Sauna's own pages and none names another product, so Sauna's comparison pages are tested only when a general question leads there.
- One week so far, so there's no change from last week yet.
- This week's rules came from an AI reviewer, not a person, and the grader is one model. Nineteen pairs is a small test.
- Rule 18 favours editing an existing page over a new one. A growth team building pages at scale might reject it.
- Drafts are shown as the model wrote them, with display changes to the wording that keep the meaning (`words()` and `paras()` in `site/app.js`):
  - codes like "q15" read as "question 15", and quote marks are made curly;
  - the project's word "read" shows as "check" for a weekly run and as "answer" for one answer, and the words around it are adjusted to read plainly: "check the weekly reads" shows as "look at the weekly checks", "any of them cite" as "any answer cites", "check whether" after a weekly check as "see whether" or "look for", a few clauses are reordered ("In a later weekly check, look for one thing:"), and "later q17 reads" gains "weekly";
  - on the page, a leading "To see if it landed" is dropped under the label that already says it;
  - question 25's title, "Add panel scheduling to recruiter title", shows as "Retitle recruiter page for panel scheduling", because the original reads like a job title.
  The copy button makes the same changes, except that it keeps the "To see if it landed" lead-in. All 39 drafts end with a line on what to look for next week, and questions 1 and 16 quote two page headings run together.
- Code checks the Sauna lines a draft quotes, not the new copy it proposes or what it says about the answers. Question 26's draft adds claims that aren't on its page, question 30's says all six answers relied on roundups, though the Codex answers cite product sites, and question 38's makes a similar claim that holds only for Claude Code.
- The page picker that hands the drafter Sauna pages matches words in page addresses, common words included. It never offered question 23 the email page, and offered weak pages for a few others. It's a locked file, so the fix is for next week.
- The site check judged the same Jotform page a company website for one question and not for another, so the note for question 35 goes to Jotform's guide, and names Jotform.
- Held-back drafts had no decision; they're shown as drafted. The six redrafted moves wait for a decision on their new draft.
- The moves are drafts. Nothing was shipped, so nothing here shows that a move works.

## Files

- `nextmoves.py`: every command. `ask.py`, `runner.py`: asking. `read.py`, `links.py`, `weekly.py`: reading. `check.py`, `jev_check.py`: the re-read and the cited-page check. `draft.py`, `loop.py`, `grade.py`: drafting, the loop and the rule check. `serve.py`, `review_page.py`: the page and the review page. `build.py`: the page's data. `summaries.py`: the week's numbers. `clean_names.py`: the product-name cleanup. `privacy.py`, `wording.py`: the checks on every answer and every draft. `lock.py`, `lock.json`: what was locked, and each later version with its reason.
- `questions.json`, `practice.json`: the frozen questions. `rules/`, `prompts/`, `schema/`: everything the models were given. `pass-rules.json`: the bars, set before the scored week.
- `runs/2026-W48/`: the week's answers, readings, checks, drafts, decisions, measurements and cost totals. `answers/`: every saved model check. `reviews/ai-review-2026-W48.md`: the AI reviewer's reasons.
- `CHANGES.md`: what changed and when. `DECISIONS.md`: each choice and why.

## Fonts

Besley and Hanken Grotesk, under the SIL Open Font License; the files and licences are in `site/fonts/`.
