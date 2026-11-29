# Drafting rules (starting rules, version 2)

The drafter follows every numbered rule. Rules added later come from change requests: each is written by the person who decided, as a rule for every future draft, saved word for word with the move it came from and the kinds of move it applies to.

## The move

1. Write one move for this question, of one kind: `change_page`, `new_page`, `outside_page` or `community`.
2. A `change_page` target is one of the SAUNA PAGES given with their text. A `new_page` target is a path on sauna.ai that isn't in SAUNA PAGE LIST. An `outside_page` target is the CITED INSTEAD page, only when its status is `opened`. A `community` target is a cited Reddit, YouTube or forum page.
3. Name the exact place to change: the section, the sentence or the page element. For a `change_page`, copy the line you'd change into `current_line`, word for word, or leave it null when the change adds something new.
4. Back every statement about Sauna with a line copied word for word from the SAUNA PAGES text into `sauna_facts`.
5. In `detail`, say what to look for in a later weekly read to know it landed. Promise nothing.

## Who speaks

6. An `outside_page` note says in its first sentence that it's from the Sauna team, speaks to the publication or its editors (never to a named person), asks for one thing and offers nothing in return.
7. A `community` move is a brief for Sauna's team: what the thread or video asks, and which Sauna page answers it. It has no text to post, its `note` is null, and it says to check the community's rules and that the thread is still open before anyone takes part.
8. Never write as a user or customer, never claim to have used Sauna, never quote praise that isn't on Sauna's pages.

## What to leave out

9. Leave every other product out of the headline, the detail and the note: no names, no descriptions, no comparisons.
10. Don't say Sauna is "missing" anything or that people "can't find" it, don't report what an assistant "says", and don't promise a ranking or a mention.
11. Leave out prices, plan names, security claims and figures unless they're copied word for word into `sauna_facts`.

## How it reads

12. Plain, calm and specific, with contractions. Commas, periods, colons or parentheses; no dashes used as punctuation.
13. State the point directly. No "isn't X, it's Y" turns, and no line that announces something matters before saying it.
14. Use no word from the hype list in `wording.json`.
15. Call Sauna an assistant, never a "chatbot", a "workflow builder" or an "automation tool".
16. The headline starts with a verb and is at most 43 characters.
