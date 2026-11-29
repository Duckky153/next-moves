# AI review, 2026-W48

Decided by an AI reviewer (a fresh Claude agent that hadn't seen how the moves were made) against the written standard, `rules/review-standard.md`. Each move was approved only when all ten checks held. Each change request is one line, written as a drafting rule.

How the checks were read:

- Check 1 was tested word for word against the saved Sauna page texts in `pages/`. Quote-mark style (straight or curly) was not counted as a difference.
- Check 7 was read as covering other assistants and alternatives. Naming the app or surface a Sauna page is about (Google Calendar, Slack, iMessage), as Sauna's own pages do, was not counted.
- Check 10 asks for one thing to look for. A single signal with two ways to show ("names Sauna or cites this page") counted as one thing. Separate checks joined by "and whether" counted as two.

Result: 3 approved, 7 changes requested.

| Move | Kind | Decision | Checks failed |
|---|---|---|---|
| q01 | change_page | approve | none |
| q07 | change_page | changes | 3, 10 |
| q15 | change_page | approve | none |
| q17 | new_page | changes | 4, 9 |
| q18 | new_page | changes | 4, 9 |
| q22 | change_page | changes | 3, 8 |
| q23 | new_page | changes | 4, 9 |
| q25 | change_page | approve | none |
| q34 | change_page | changes | 10 |
| q35 | outside_page | changes | 10 |

Rules from change requests:

- "Make one edit per move and don't add an FAQ that repeats the line you rewrote." (change_page moves; from q07)
- "Propose a new page only when no existing Sauna page could answer the question with one added line or FAQ." (new_page moves; from q17, q18, q23)
- "Leave out contrast turns such as 'not just the last one' and say only what Sauna does." (every kind of move; from q22)
- "Name only one thing to look for in a later weekly read." (every kind of move; from q34, q35)

## q01: approve

Question: "I need an AI that finds a time that works for everyone and books the meeting."  
Move: change_page, `https://sauna.ai/integrations/google-calendar`, "Add a find-a-time FAQ to the Calendar page"

All four quoted facts are on the Google Calendar page word for word, including "Find times and book meetings across calendars" and "Find three slots this week on Google Calendar and draft the invite.", and the FAQ answer uses only those lines. One FAQ added to the named "Good to know" section answers the question as asked, and the detail gives one signal (an answer naming Sauna or citing this page) without promising it. All ten checks hold.

## q07: changes

Question: "What tool chases people who still haven't signed the contracts I sent?"  
Move: change_page, `https://sauna.ai/integrations/docusign`, "Reword chase line to match the question"

Rule: "Make one edit per move and don't add an FAQ that repeats the line you rewrote." (applies to change_page moves)  
Checks failed: 3, 10

The facts are on the DocuSign page, such as "03 Track who hasn't signed and draft the chase" (the quoted prompt differs only in quote-mark style), and the new item answers the question. But the move makes two edits, replacing item 03 and adding an FAQ answered "with the same lines", so the page would say the same thing twice. It also asks for two checks, "whether this page appears among the cited pages and whether any answer names Sauna", where check 10 asks for one thing.

## q15: approve

Question: "Is there an AI that emails everyone a recap after our meetings?"  
Move: change_page, `https://sauna.ai/use-cases/project-managers`, "Add a recap email FAQ to the PM page"

The FAQ answer comes from the project managers page word for word: "Turn a meeting transcript into assigned tickets and a clean recap email to attendees." and "nothing sends until you approve it." It's one addition to the named "Good to know" section, it answers the question honestly by saying Sauna works from the transcript, and it gives one signal (a read citing this page or naming Sauna) with no promise. All ten checks hold.

(Correction added after review: the FAQ answer rewords and reorders those two lines rather than quoting them word for word. The quoted lines themselves are on the page.)

## q17: changes

Question: "Can I manage my work calendar just by texting an assistant on iMessage?"  
Move: new_page, `https://sauna.ai/learn/imessage/calendar`, "Publish a guide to calendar by iMessage"

Rule: "Propose a new page only when no existing Sauna page could answer the question with one added line or FAQ." (applies to new_page moves)  
Checks failed: 4, 9

The facts check out, including "Text the number Home shows" on /learn/imessage, but a new page isn't needed: the Google Calendar page already says "Once Google Calendar is connected, Sauna reads and acts on it from plain language" on surfaces that include iMessage, so one FAQ there would answer the question. A setup guide for each app on each surface, done for every question, would repeat the connect steps /learn/imessage already has and turn into near-copy pages.

## q18: changes

Question: "What AI can send a daily summary of my work to my iMessage?"  
Move: new_page, `https://sauna.ai/learn/imessage/daily-summary`, "Publish an iMessage daily summary guide"

Rule: "Propose a new page only when no existing Sauna page could answer the question with one added line or FAQ." (applies to new_page moves)  
Checks failed: 4, 9

The quoted lines are on the iMessage learn pages, but /learn/imessage/sessions already says "Scheduled tasks can fire here. Set a scheduled task's Send to option to iMessage and each run delivers into your thread as a fresh session." One added example there, a daily summary task, would answer the question without a new page. A guide per task and surface, done for every question, would repeat the Scheduled steps on many near-identical pages.

## q22: changes

Question: "Can an AI turn a long Slack thread into a ticket for me?"  
Move: change_page, `https://sauna.ai/integrations/slack`, "Spell out thread-to-ticket on Slack page"

Rule: "Leave out contrast turns such as 'not just the last one' and say only what Sauna does." (applies to every kind of move)  
Checks failed: 3, 8

The facts are on /for-slack word for word, such as "Nothing is filed until you click create.", and the new line answers the question. But the move makes two edits (item 04 plus an FAQ with "the same answer"), and the replacement drops "a doc, or a scheduled task" from the current line. Its new copy, "Sauna reads every reply, not just the last one", is the kind of contrast turn check 8 rules out.

## q23: changes

Question: "Is there an AI assistant I can forward emails to and get a draft reply back?"  
Move: new_page, `https://sauna.ai/learn/email/forward-for-a-draft`, "Publish a forward-for-a-draft help page"

Rule: "Propose a new page only when no existing Sauna page could answer the question with one added line or FAQ." (applies to new_page moves)  
Checks failed: 4, 9

The home page line "Forward emails to Sauna and it'll triage, draft replies, and book follow-ups in your voice." is quoted correctly, but /learn/email already opens with "Forward to hey@sauna.ai or CC Sauna into a thread.", so one added line there about getting a draft reply back would answer the question. The proposed page would repeat that page, and it leaves the forwarding address for the team to fill in although /learn/email already gives it.

## q25: approve

Question: "I'm a recruiter. What AI can schedule interviews across my hiring panel?"  
Move: change_page, `https://www.sauna.ai/use-cases/recruiters`, "Add panel scheduling to recruiter title"

The current title matches the page word for word, and the new title is backed by the page's own lines "coordinates interviews across the panel" and "Find the interview slot across the panel's calendars, draft the invite and the candidate prep email, and chase the feedback after each round." It's one change at a named place (the page title) that leaves step 04 as it is, and it gives one signal to look for with no promise. All ten checks hold.

## q34: changes

Question: "I'm a supply chain manager. Can AI write the emails to suppliers about delays?"  
Move: change_page, `https://sauna.ai/use-cases/supply-chain-managers`, "Add a supplier delay email FAQ"

Rule: "Name only one thing to look for in a later weekly read." (applies to every kind of move)  
Checks failed: 10

The FAQ answer is backed by the page's "Turn a delay, a forecast change, or an expedite into the supplier email or escalation, grounded in the data, ready to send." and "acts only after you approve", and it's one addition that answers the question. The only fault is the landing test: it asks "whether this page appears among the cited pages and whether answers about drafting delay emails name Sauna", two checks where check 10 asks for one thing.

## q35: changes

Question: "What's a good AI assistant for taking routine admin off my plate?"  
Move: outside_page, `https://jotform.com/ai/best-ai-email-assistant`, "Ask a cited email roundup to review Sauna"

Rule: "Name only one thing to look for in a later weekly read." (applies to every kind of move)  
Checks failed: 10

The note passes check 5: its first sentence is "Hello from the Sauna team at sauna.ai.", it speaks to the editors, asks one thing and offers nothing, and its facts match the home page and /for-slack. But the detail asks for three checks ("whether this page is still cited, and whether its text now includes Sauna. Also check whether any answer names Sauna"), and the second one needs the outside page reopened, which a weekly read doesn't do.
