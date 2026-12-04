---
name: review-report-html
description: Turn a code review's handover.md into a single-file HTML report — verdict and summary on top, the change explained, findings by severity. Use after the adversarial-review skill writes a handover, or when asked for an HTML report of an existing review.
---

# review-report-html

The reader decides from the head of the report how deep to go and in what frame of mind to read on. Critical findings get read closely, nits get skimmed. Every report has the same look: the CSS stays as it is, you fill in content only. Colours, base CSS and picture blocks come from the `html-visuals` skill. `example.html` is a finished sample report showing the expected density and tone.

## Steps

1. **Read the inputs.** The `handover.md` is required. Next to it, `review-package.md` (diff, commits) feeds "Worum es geht", if present. Title, author and branch come from the handover, else from the forge's MR/PR view, else from `git log` of the branch. The date is the review date.
2. **Pick the language.** Use the reviewed repo's documented language for working documents if it has one; otherwise use the handover's language. For English, take the labels from "English labels".
3. **Map severity and verdict** per "Mapping".
4. **Fill the template.** Run `scripts/assemble.sh template.html <handover dir>/report.html` from the `html-visuals` skill to inline the shared CSS; then edit the copy per "Content". Remove every template comment and every optional block you leave unused.
5. **Check the counts.** Each finding of the handover appears exactly once in the list and once as a section. The counts in the head, the severity bar, the legend and the list agree. `grep -c '{{' report.html` returns 0.
6. **Render and look.** Open the page in a browser, or screenshot it with a headless browser if one is available. The page shows only the first finding, so also render a temporary copy with `.detail section { display:block }` appended to its CSS, check every section in it, then delete the copy and its screenshot. Fix overflowing, overlapping or cut-off elements and render again until both are clean. If you cannot render it, say so in the return.
7. **Return** the path of `report.html` and three sentences: verdict, the most important finding, what the reader does next.

## Mapping

| Handover | Report | Class |
|---|---|---|
| P0, or a finding that blocks the merge | Kritisch | `sev-crit` |
| P1, or a finding to fix before the merge | Wichtig | `sev-high` |
| P2 | Mittel | `sev-med` |
| P3 | Nit | `sev-low` |

Other scales (Hoch/Mittel/Niedrig, high/medium/low) map by merge consequence: blocks the merge → Kritisch, fix before the merge → Wichtig. Open questions, side notes and optional advice are not findings: they go into "Hinweise" and stay out of all counts.

The verdict and the head's stats describe the state at review time; the stricter of these two wins:

- **Nicht mergen** (`v-stop`): an open Kritisch finding, or reviewer verdict BLOCK.
- **Kleine Korrekturen nötig** (`v-fix`): an open Wichtig finding, an open Mittel finding the handover wants fixed before merge, or reviewer verdict FIX-THEN-SHIP — and each fix is local and a few lines. Otherwise **Korrekturen nötig**, same class.
- **Bereit zum Mergen** (`v-go`): everything else.

When the state has changed since the review, the `vnote` beside the verdict says so: the fixing commit and the verdict now, or that the MR has been merged or its head moved, with the reviewed commit, and that later changes were not checked. A finding fixed later carries both badges, `offen bei Review` and `behoben in <commit>`; every other finding, nits included, carries `offen`.

## Content

**Head.** One chip each for MR/PR, ticket and branch; a review without MR gets the chip "Branch, noch kein MR". The lead's first sentence says what the MR achieves, the next one or two what has to happen before the merge. The stats colour by meaning, not by category: a count of 0 is grey, a dot is green when the value is good.

- *Befunde*: dot green without open Kritisch or Wichtig findings, yellow with Wichtig, red with Kritisch.
- *Deployment-Impact*: what changes on rollout — runtime code, DB migration, configuration, API contract, CI only, docs only.
- *Risiko bei Übersehenem*: what breaks if the review missed something, how far it reaches, and whether a revert undoes it. One-way doors (data migrations, deleted data, published contracts, messages sent to other systems) make it "nicht umkehrbar".
- At most one stat specific to this MR: a measured number that is the MR's purpose (pipeline time for a pipeline MR, latency for a performance MR). Diff size is never a stat.

**Worum es geht.** Plain language plus one picture that fits the change, chosen and drawn per the `html-visuals` skill's `blocks.md`. This section explains the change; findings live only under "Befunde".

**Befunde.**

- Kritisch and Wichtig, and the findings of the highest severity present, get the full section: Was passiert, Warum, Beleg (with how certain the finding is), Vorschlag.
- Other Mittel findings get two or three sentences with the proposal.
- A nit gets one sentence; in the list, nits stay collapsed.
- Paths in the meta line are repo-relative; shorten deep ones with `…/` in the middle.
- "Geprüft und in Ordnung" lists what the handover checked and discarded, "Tests und Checks" what ran and with what result.

**Text.**

- Titles state the observable consequence ("MR-Widget zeigt alte, grüne Testergebnisse"), not the mechanism.
- Report vocabulary only: the severity names and verdicts above. The handover's own codes (P0–P3, SHIP, bucket names, finding numbers) stay in the handover.
- A number states what it counts and where it comes from.
- No emojis.

## English labels

| German | English |
|---|---|
| Bereit zum Mergen / Kleine Korrekturen nötig / Korrekturen nötig / Nicht mergen | Ready to merge / Small fixes needed / Fixes needed / Do not merge |
| Kritisch / Wichtig / Mittel / Nit | Critical / Important / Medium / Nit |
| Befunde / Deployment-Impact / Risiko bei Übersehenem / Für diesen MR | Findings / Deployment impact / Risk if missed / For this MR |
| Worum es geht / Geprüft und in Ordnung / Hinweise / Tests und Checks | What this changes / Checked and fine / Notes / Tests and checks |
| Was passiert / Warum / Beleg / Vorschlag | What happens / Why / Evidence / Proposal |
| offen / offen bei Review / behoben in | open / open at review / fixed in |
| Stand bei Review / Branch, noch kein MR | State at review / Branch, no MR yet |
