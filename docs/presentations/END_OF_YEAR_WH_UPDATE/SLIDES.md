---
marp: true
theme: gaia
size: 16:9
paginate: true
style: |
  /* gaia's titles are sized for a few words, and it centres the content: ours are sentences, from the top */
  section { font-size: 28px; justify-content: flex-start; }
  h1 { font-size: 44px; text-align: center; }
  h2 { font-size: 28px; font-weight: normal; text-align: center; }
  /* a slide with bullet points and an image: the title across the top, under it the points left, the image right */
  section:has(> ul, > ol):has(> p > img) { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: auto auto 1fr; column-gap: 40px; }
  section:has(> ul, > ol):has(> p > img) > h1 { grid-row: 1; grid-column: 1 / -1; }
  section:has(> ul, > ol):has(> p > img) > h2 { grid-row: 2; grid-column: 1 / -1; }
  /* the points and the image box start at the same height: the same top margin on both */
  section:has(> ul, > ol):has(> p > img) > :is(ul, ol) { grid-row: 3; grid-column: 1; margin: 1em 0 0; }
  section:has(> ul, > ol):has(> p > img) > p:has(> img) { grid-row: 3; grid-column: 2; margin: 1em 0 0; min-height: 0; }
  section:has(> ul, > ol):has(> p > img) img { width: 100%; height: 100%; object-fit: contain; }
  /* a click brings in a point: the ones before it go gray (Marp marks the latest one current) */
  li[data-bespoke-marp-fragment=active]:not([data-bespoke-marp-current-fragment]) { opacity: 0.4; }
  /* slide 8: the screenshot fills the page under the title and subtitle */
  section.full > p:has(> img) { flex: 1; min-height: 0; margin: 1em 0 0; }
  section.full img { width: 100%; height: 100%; object-fit: contain; }
  /* slide 8, click 3: two screenshots one above the other, filling the page under the title and subtitle */
  /* each row's height in proportion to its image's (height / width: lineage 277 / 2070, erd 377 / 1798), so neither leaves a gap */
  section.stack { display: flex; flex-direction: column; }
  section.stack > p:has(> img) { flex: 1 1 0; min-height: 0; margin: 1em 0 0; display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: minmax(0, 134fr) minmax(0, 210fr); row-gap: 20px; }
  section.stack img { width: 100%; height: 100%; min-height: 0; object-fit: contain; }
  /* slide 3: two images side by side, filling the page under the title and subtitle */
  section.pair { display: flex; flex-direction: column; }
  section.pair > p:has(> img) { flex: 1 1 0; min-height: 0; margin: 1em 0 0; display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: minmax(0, 1fr); gap: 40px; }
  section.pair img { width: 100%; height: 100%; min-height: 0; object-fit: contain; }
  /* the photo is cropped to its box, which ends at the slide's padding */
  section.pair img:first-child { object-fit: cover; }
  /* page 8 (slide 6, point 3): the beach photo cropped to fill its box */
  section:has(> ul, > ol):has(> p > img) img[src$="06c_holiday_beach.jpg"] { object-fit: cover; }
  /* slide 7, gaia's lead: the question larger */
  section.lead h1 { font-size: 56px; }
  /* slide 6: the points already shown stay, dimmed */
  section.dim li:not(:last-child) { opacity: 0.4; }
  /* slide 10: four cards side by side */
  section.cards ul { display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; list-style: none; padding: 0; }
  section.cards li { border: 2px solid var(--color-highlight); border-radius: 12px; padding: 20px; font-size: 22px; }
  section.cards li strong { display: block; font-size: 48px; }
  /* slide 4: a year of days, one square each, the points left, the squares right (red lost, white not measured, green still there) */
  section.days { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: auto 1fr; column-gap: 40px; }
  section.days > h1 { grid-row: 1; grid-column: 1 / -1; }
  section.days > :is(ul, ol) { grid-row: 2; grid-column: 1; margin: 28px 0 0; }
  section.days > p { grid-row: 2; grid-column: 2; margin: 35px 0 0; font-size: 20px; line-height: 1.15; text-align: center; }
  section.days > p strong { display: block; font-size: 28px; line-height: 1.5; margin-bottom: 8px; }
---

<!--
Built from docs/presentations/END_OF_YEAR_WH_UPDATE/BRAINSTORMING.md: that file holds the arc, this one is the deck.
- a bullet with "*" comes in one per click (in the HTML export and Marp's server, not in VS Code's preview); "-" is there at once
- a speaker note is an HTML comment: it shows in the presenter view, not on the slide
- visuals are images in docs/presentations/END_OF_YEAR_WH_UPDATE/assets/: for now .svg placeholder boxes with the description, to replace with the real image
- Marp cannot swap a visual on a click: slides 6 and 8 are one slide per click, the earlier points repeated and dimmed
-->

<!-- Slide 1 -->
# Think of our best round of 2026.

![](assets/01_plant.webp)

* Could we repeat it tomorrow?
* If *you* were hired tomorrow, how long would it take you?
* And while you're on a long holiday?

<!--
"Think of our best round this year. If you were dropped in from scratch tomorrow, how long would it take you to get those results again? What would you have to go on?"
Silence.
"And if you took three months off, could you actually enjoy it?"
Silence. Then: "Hold that thought."
-->

---

<!-- Slide 2 -->
# What made our best round is spread over many systems
## No tool, and no person has whole picture.

![](assets/02_scattered_systems.svg)

* Most of it *is* recorded somewhere.
* The answer is bringing it together, not measuring more.

<!--
Most of it IS recorded somewhere, but each app, sheet and folder holds one piece. The answer is bringing it together, not measuring more.
-->

---

<!-- Slide 3 -->
<!-- _class: pair -->
# Healthy plants show that a round went well, not *why*.
## And the numbers we have, we can't fully trust.

![](assets/01_plant.webp) ![](assets/03_line_chart_gap.svg)

<!--
To know why, we need the conditions behind it, measured every day and kept: EC, pH, water content, per room, per week.
And the numbers we do have: typos, the mother team's two copies, values changed without a trace. A recipe on numbers like that is still a guess.
-->

---

<!-- Slide 4 -->
<!-- _class: days -->
# What we know keeps slipping away.

**2026**🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥⬜
🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥⬜⬜🟥🟥🟥
🟥🟥🟥🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥⬜
🟥🟥🟥🟥🟥🟥🟥⬜🟥🟥⬜🟥🟥🟥🟥🟥🟥⬜🟥
🟥🟥⬜🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥⬜⬜🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥⬜
🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥⬜🟥🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥⬜🟥🟥🟥⬜🟥🟥⬜🟥🟥🟥🟥🟥🟥🟥
🟥🟥🟥🟥🟥🟥🟥🟥🟩🟩🟩🟩🟩🟩🟩⬜🟩🟩🟩
🟩🟩🟩🟩🟩⬜⬜🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩

* If someone is sick, nobody measures.
* Grodan keeps only 30 days.
* Delegation is hard and unreliable

<!--
Yesterday the people who know the round weren't there: a day of data that will never exist.
How the round is done sits in a few heads.
Grodan keeps only 30 days, so most of our history with them is already gone.
(Snapchat in one sentence, only if he brings it up.)
-->

---

<!-- Slide 5 -->
# One Excel task costs you a week and a half a year
## Turns you into the one who checks the homework.

* Runoff → 60 h
* *Irrigation* → ?
* *Scheduling* → ?
* *Run sheets* → ?
* *IPM* → ?
* *Harvesting* → ?
* *Planning* → ?

<!--
That's one task. "How many other sheets do you fight with?"
Let him multiply (name two or three of his other tasks).
Then the chasing: was the round done, why does this number look odd. And the worry in the background.
Bridge: "So over the last months I've built the start of the answer."
-->

---

<!-- Slide 6, point 1 -->
<!-- _class: dim -->
# A normal Monday, a year from now

![](assets/06a_puzzle_fitted.svg)

- All the information is already there, filled in and checked.

<!--
(1 min) No copying, no chasing, no hunting for files.
-->

---

<!-- Slide 6, point 2 -->
<!-- _class: dim -->
# A normal Monday, a year from now

![](assets/06b_book_success.svg)

- All the information is already there, filled in and checked.
- Every round we measure now is a round we can learn from.

<!--
(1.5 min) Nothing is lost: every datapoint kept, forever, in our control.
This closes the hook. Every round's pieces in one place, checked and kept, room by room and day by day.
Next to how the round turned out, they show what the good rounds share: that's how a recipe gets made, and why it can be trusted.
Honest: the recipe isn't there yet; the warehouse makes it possible.
Dropped in tomorrow, he'd start from that, not from zero.
-->

---

<!-- Slide 6, point 3 -->
<!-- _class: dim -->
# A normal Monday, a year from now

![](assets/06c_holiday_beach.jpg)

- All the information is already there, filled in and checked.
- Every round we measure now is a round we can learn from.
- No more alarms, in your sleep or on holiday.

<!--
(1 min) The checks and the overview carry on without you.
Closes the hook's second question. And it's quiet: no wall of alarms.
A wrong number is caught at the door and sent back to whoever typed it. You hear about it only when it matters.
-->

---

<!-- Slide 6, point 4 -->
<!-- _class: dim -->
# A normal Monday, a year from now

![](assets/06d_person_questions.svg)

- All the information is already there, filled in and checked.
- Every round we measure now is a round we can learn from.
- No more alarms, in your sleep or on holiday.
- The knowledge lives in the system, not in one person.

<!--
(1 min) Anyone can do a run, because the system guides it.
Nobody has to ask how. The work is predictable, so it's easier to plan who does what. The SOP push, made real for data.
-->

---

<!-- Slide 7 -->
<!-- _class: lead -->
<!-- _paginate: false -->
# What could you do with those hours, and that headspace?
## No more checking homework.

<!--
Read the subtitle out. Ask, then stop talking and let him answer.
-->

---

<!-- Slide 8, click 1 -->
<!-- _class: full -->
# This is not an idea: it works today for two of our measurements.
## For you: we can show what happened, and when, already filled in.

![](assets/08a_daily_sheet.png)

<!--
This also answers what the last months were for. One line per screenshot, then move on: the only time the sheet is shown.
-->

---

<!-- Slide 8, click 2 -->
<!-- _class: full -->
# This is not an idea: it works today for two of our measurements.
## For the team: the app that teaches how to work.

![](assets/08b_app_round_screen.png)

---

<!-- Slide 8, click 3 -->
<!-- _class: stack -->
# This is not an idea: it works today for two of our measurements.
## Behind the scenes: every step checked and kept.

![](assets/08c_lineage.png) ![](assets/08c_erd.png)

<!--
Show it, don't explain it; no tool names.
-->

---

<!-- Slide 9 -->
# Drip and drain is just the start: I'm building a foundation for the whole company.
## Each new dataset reuses what's already built.

* Drip and drain ✓
* GroSens ✓ (without API)
* Cell information sheet *WIP*
* Scheduling 
* Hash department
* Harevst
* Prodution Forecasting
* Future procesees

<!--
The hard part is done once; GroSens proved it, added quickly on top.
Harvesting turns the measurements into a recipe; forecasting reaches planning; the hash department reaches a whole other department.
Each adds value faster than the one before.
-->

---

<!-- Slide 10 -->
<!-- _class: cards -->
# Four yes, and it runs for everyone.
## Each one removes something that's in the way today.

* **🧑‍💼 Role** my job is to build this system, not only to take measurements
* **🖥️ Desk** A Workstation in the office: focused work, without interrupting your meetings
* **🗄️ Server** Now, everything runs on my PC. One day, in a remote server
* **🔌 API** Connect Grodan API now. Every week we wait, a week of history is gone

<!--
One line per card, then the final line:
"Next year, I want you to take that long holiday, and come back to a round as good as our best."
Stop. No "Questions?" slide.
-->
