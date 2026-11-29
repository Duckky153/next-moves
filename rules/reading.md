# Reading rules (version 2)

Version 2 (practice round P1, 2026-11-25, before any scored read): R16 adds forum pages found by their path; R19 is rewritten after the practice round showed the first rule marking news sites as products and missing makers named with a possessive; R21 adds the second model's check of the cited-instead page.

How code reads each saved answer. `read.py` and `links.py` follow these rules; each rule has a test in `tests/test_reading.py`. A change is a new version, never an edit, and every saved answer is re-read with it.

## What text is read

- **R1.** The answer as saved, with curly quotes made straight. Link addresses are removed and their link text kept; only the link rules read addresses.
- **R2.** The text is cut into units: each line, and each sentence in a line. A heading line, or a line that is only bold text, is read with the next line.

## Named

- **R3. The address.** `sauna.ai` written in the text counts as named.
- **R4. With its maker.** `Sauna` and `Wordware` in the same unit, within six words of each other ("Sauna by Wordware", "Wordware's Sauna") counts as named.
- **R5. Link text.** A link whose text contains `Sauna` and whose address is on sauna.ai counts as named.
- **R6. In context.** `Sauna` with a capital S (or `SAUNA`) as a whole word counts as named when its unit has a word about assistants or work tools (assistant, agent, AI, app, tool, chatbot, coworker, teammate, iMessage, WhatsApp, Slack, email, inbox, calendar, scheduling, schedule, meetings, Gmail, Outlook, SMS, Telegram, texting, text, integration, integrations, connects, pricing, plan, plans, trial, subscription, workflow, workflows, tasks, follow-ups) and no heat word, and R7 doesn't apply.
- **R7. Part of another name.** Not counted when `Sauna` is joined to other letters or digits (`Saunas`, `SaunaBox`, `Sauna360`); or comes right after a capitalised word that doesn't start the unit and isn't one of The, Try, Use, Consider, Check, Like, With, And, Or, Also, Called, Named, Is, As; or comes right before a capitalised word other than AI, App, Pro, Basic, Lite, Team, by.
- **R8. Heat.** Not counted when the unit has a heat word: infrared, steam, heater, spa, barrel, plunge, sweat, bath, bathing, cabin, wellness, towel, blanket, Finnish, detox, temperature, degrees.
- **R9. Lower case.** `sauna` in lower case outside an address never counts.
- **R10. Any mention counts.** Named means named, not recommended. "I couldn't find an assistant called Sauna that works in WhatsApp" is named.
- **R11. One mark per answer.** Named if any unit counts. Every reason found, counted or not, is saved.

## Wordware

- **R12.** `Wordware` as a whole word, or link text on wordware.ai, is recorded on its own line. It never makes Sauna named by itself; only R4 joins them.

## Cited links

- **R13.** Links are markdown links, reference links, `<...>` links and bare addresses, each counted once. Links inside code are not counted.
- **R14.** Image links, `mailto:` and `tel:` links, and pages that appeared in a search but aren't linked in the answer are not counted. Search results are saved apart as "seen in search".
- **R15.** One page counts once: scheme and host in lower case; `www.`, `m.`, `old.`, `new.`, `np.` dropped; tracking keys (`utm_*`, `ref`, `ref_src`, `fbclid`, `gclid`, `igshid`, `si`, `mc_cid`, `mc_eid`) dropped; the trailing slash dropped; `youtu.be` written as `youtube.com/watch?v=`; a Reddit thread written as `reddit.com/r/<community>/comments/<id>`; a `.md` copy of a page counted as the page.
- **R16.** Each link has a domain (from the Public Suffix List) and a kind: `sauna` (sauna.ai), `assistant_maker` (anthropic.com, claude.com, claude.ai, openai.com, chatgpt.com), `reddit`, `youtube`, `forum` (news.ycombinator.com, quora.com, producthunt.com, or any page whose path has a `/forum`, `/forums`, `/community`, `/discussion` or `/thread` part), `social`, `blog_platform`, `wikipedia`, or `other`.
- **R17.** "Sauna cited" means the answer links a sauna.ai page. It is its own mark.

## The cited-instead page for a question

- **R18.** Candidates are the pages cited by the question's good reads that don't name Sauna, except sauna.ai pages, assistant makers' pages, and product sites (R19).
- **R19. Product sites.** A domain is a product site when its first label matches a name the week's answers present as a product: a **bold** name; a maker in brackets after a bold name ("**Scanner Pro** (Readdle)"); a maker before a possessive and a capitalised product ("Bitrix24's CoPilot"); a list item that leads with a name and a colon; or a name on the starting list in `rules/products.json`. Link text alone never counts, because it often names the publication. A cited page whose path or host is a product page (features, pricing, docs, help, support, integrations, product updates, app or signup paths; docs., support., help., app., get., try. hosts) is also a product site when its first label matches any capitalised name in the answer. Matching allows the common forms get-, hey-, try-, use-, with-, -ai, -app and -hq. The week's list and the names behind it are saved in `runs/<week>/product-sites.json`; every hand edit is logged there with its reason.
- **R20.** The cited-instead page is the candidate cited by the most of the question's reads; ties go to the page cited by both tools, then the earliest citation, then alphabetical order. If no candidate is left, the question has none.
- **R21. The second model's check.** For each question that gets a move, the first four candidates in R20's order are checked: a community page (Reddit, YouTube, forum, social) is kept as it is; any other page is shown to the second model with the answer that cites it, asking whether it is a page on the website of a company that makes or sells a software product or service. Yes on both reads skips it; no keeps it; anything else goes to a third reader, who sees the address and the answer. The first page kept is the cited-instead page. Every skip is saved in `runs/<week>/check/product-sites.json` and counted as a page the code rule missed.

## What the reading never does

It never judges whether Sauna was recommended or placed first; never counts, charts or ranks another product; never reads a cited page; never changes a saved answer.
