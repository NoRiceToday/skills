---
name: explain-html
description: Explain with an HTML page and pictures when the user does not understand something broader than one concrete question — your proposals, an architecture, a flow, a design, a review ("versteh ich nicht", "erklär mir das"). A single factual question gets a chat answer instead.
---

# explain-html

The user is lost in a whole subject, not stuck on one fact. A page that builds the subject up from what they already know, with a picture for each idea, gets them oriented faster than more chat text. The chat answer stays short and points to the page.

Look and picture blocks come from the `html-visuals` skill (`base.css`, `blocks.md`, `scripts/assemble.sh`).

## Steps

1. **Name the confusion.** From the user's words and the conversation, write down the one to four points they did not understand, in their words ("warum zwei Jobs", "wo die Daten herkommen"). Points that one picture answers together become one point. The subject is the conversation's most recent one unless they name another.
2. **Gather the facts.** Read the code, docs, MR, review or proposal the explanation rests on. Every claim on the page comes from something you read and is listed in the footnote, or is labelled an estimate.
3. **Pick the language and place.** Use the repo's documented language for working documents if it has one; otherwise the chat language. Place the page at `.scratch/<topic>/explain-<slug>.html` in the project, where `<topic>` is the existing folder of the ticket or feature, else `explain`. Without a project workspace: `$TMPDIR/explain/`.
4. **Build the page.** Run `scripts/assemble.sh template.html <out>` from the `html-visuals` skill, then fill it per "Content", with pictures from that skill's `blocks.md`. Remove every template comment and every unused block.
5. **Check it.** Each point from step 1 has its own section. `grep -c '{{' <out>` returns 0, the `<title>` included.
6. **Render and look.** Open the page in a browser, or screenshot it with a headless browser if one is available; fix overflowing, overlapping or cut-off elements and look again until clean. Every edit after a render gets a new render. If you cannot render it, say so in the chat answer.
7. **Answer in chat**: the short answer in two or three sentences, then the one-line `open <path>` command.

## Content

- **Head.** The title, and the `<title>` tag, name the subject in the reader's words. The lead's first sentence is the answer; the next one or two place the rest of the page.
- **Gesamtbild.** One main picture that holds the whole subject; every later section zooms into a part of it and reuses its labels.
- **One section per point of confusion**, in the order the reader needs them. Each starts from something already explained and adds one new idea. A term is explained where it first appears, or replaced by plain words.
- **Proposals** go into a compare block: what each option changes for the reader, what it costs, and the recommendation with its reason.
- **Was das für dich heißt** closes the page: the decision the reader faces, the next step, or the question back to them.

**Text.**

- Lead with the answer or the consequence, then the reasoning.
- Spell out every abbreviation at first use. Names from the code stay as they are, in code font. Codes like finding numbers or option letters stay out.
- A ticket key comes with its title, taken from a source you read (ticket, handover, MR).
- A number states what it counts and where it comes from.
- No emojis.
