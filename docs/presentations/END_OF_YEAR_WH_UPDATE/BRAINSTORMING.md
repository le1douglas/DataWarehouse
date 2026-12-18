# Presentation plan: why Q-Farms needs its own data warehouse

The arc: what the talk has to do, beat by beat. It doesn't say how many slides there are. The deck, `docs/presentations/END_OF_YEAR_WH_UPDATE/SLIDES.md` (a Marp file: the copy of each slide, its visual and its speaker notes) is built on top of this, and slides can be added or removed there without changing the arc. If our view of the story changes, we change it here first.

## Context
- **Audience**: one executive, not technical. What gets through to him is **how his own working life gets better**: less work, less worry, no chasing people, time for the things he'd rather do. Compliance and data ownership only as supporting points.
- **He has felt the pain himself**: the mother team out of sync, daily manual Excel, a round skipped yesterday, the Snapchat lockout (a side example, not the hook).
- **Situation**: the proof of concept is built (drip and drain, GroSens, checked at the door, ending in the daily Excel sheet). It was built alone, so he doesn't yet know what it is or why it matters.
- **Goals**: he leaves knowing
  1. what the last months produced, and why it matters
  2. that this is **not a drip-and-drain tool** but a trusted foundation that can take every operational dataset and save time across the company
  3. and he says yes to: **protected time, help removing the Nijmko blocker, and moving now on Grodan's API.**
- **Format**: short, 10 to 12 minutes. The Excel sheet appears once, as proof. The value (data quality, process, peace of mind) is told as a story, not shown in a demo.

## The one sentence (everything serves this)
> "Today every round starts almost from zero, because what we learn lives in scattered files and a few people's heads. The warehouse keeps all of it, trustworthy, so we can repeat what works, people know what to do, and it quietly takes work off your plate."

## Translation table (use these words, never the technical ones)
| Technical | Say instead |
|---|---|
| data warehouse | "one place where everything we measure is kept, ours" |
| bronze, append-only | "nothing is ever lost or overwritten: whatever we want to ask later, the data is still there to answer it" |
| data tests, refused load | "a check at the door: a wrong number is sent back at once, with the exact cell to fix" |
| web app, walks | "the app guides the round, so anyone can do it" (an SOP people actually follow) |
| Airflow, pipeline | "it runs in the background" (fully true once Nijmko's part is done) |
| gold, Excel sheet | "the finished overview you open, already filled in" |
| ctl_loads, history | "we can look back and see exactly what happened in any room, on any day" |

## The arc, beat by beat
Rough share of the time: the hook a minute, the story about a third, the future the longest single beat, then scale and the ask short.

### Hook: our best round
**Job**: make him wonder, about himself, without answering yet.
- Put **him** in the scene, not someone below him. Two questions, then silence:
  - *"Think of our best round this year. If you were dropped in from scratch tomorrow, how long would it take you to get those results again? What would you have to go on?"*
  - *"And if you took three months off, could you actually enjoy it? Or would you be checking your phone, wondering whether things are going well?"*
- Asked this way, it doesn't matter whether he believes we *could* repeat it. He has to picture himself doing it, and two problems show up at once (the story unpacks them):
  1. **There is no recipe, only pieces.** What we did in the best round is spread over many systems, and nowhere is there a whole picture he could follow.
  2. **Even with a recipe, he couldn't trust it.** Healthy plants show *that* it went well, not *why*. Without the measurements behind it, a recipe is a guess that happened to work once.
- The holiday question makes it about his peace of mind, not about the people under him.
- If he answers "the team knows", that's the bridge: *"And when they're not there? Yesterday nobody measured."*
- Don't resolve it: *"Hold that thought."*
- Visual idea: one empty folder labelled "Best round 2026".

### Story: what it costs today
**Job**: three pains, each a message he agrees with, each with an example he has lived through.

**"Every round starts almost from zero"** (unpacks the hook's two problems)
- **No recipe, only pieces**: most of what happened in a good round *is* recorded somewhere, but scattered over many systems, apps, sheets and folders, each holding a piece. Nobody can see the whole picture in one place, so nobody can follow it again. (Say it this way: it's more believable than "nothing is recorded", and it explains why the answer is *bringing it together*, not measuring more.)
- **No way to know *why***: healthy plants tell us *that* it went well, not *why*. To know why, we need the conditions behind it, measured every day and kept: what the EC, pH and water content were in that room, in that week. When one goes badly, it's the same: we can't trace what changed.
- **And the numbers we do have aren't trusted enough to build on**: typos, two teams with different copies (the mother team sync), values changed afterwards without a trace. A recipe built on numbers like that is still a guess.

**"What we know keeps slipping away"** (knowledge not kept)
- **Yesterday**: the round wasn't done, because the people who know it weren't there. A day of data that will never exist.
- Tribal knowledge: how the round is done, and why, sits in a few heads, never written down. It's the same problem as the company's SOP push, for data.
- Data with vendors: Grodan keeps only 30 days, so since I started a year ago, about 11 months of GroSens history is gone (*check GroSens's start date*). Bluelab: *check its limits*. His Snapchat story fits here in one sentence, if he brings it up.
- Folders where information gets lost; sheets nobody else can open.

**"It costs you time, and you end up policing people"** (his own life)
- **The time number**: 15 minutes a day on this one Excel task ≈ 60 hours a year on working days, about **one and a half working weeks**, for one task. Then the question: *"How many other sheets do you fight with?"* Let him do the multiplying. *(Before the meeting: list his other Excel tasks, so you can name two or three.)*
- Chasing people: checking the round was done, asking why a number looks odd, correcting the same mistakes. Like a teacher checking homework.
- The background worry: is the data right, was the round done, is something drifting in a room nobody has noticed?
- Bridge to the future: *"So over the last months I've built the start of the answer."*

### The future: a normal Monday, a year from now
**Job**: he pictures his own better day, and every pain from the story is resolved by name. The longest beat.
- He opens the daily sheet and **it's already filled in**, checked. No copying, no chasing. *Show the sheet here: one screenshot or 30 seconds, then move on.*
- **Repeat what works, and know why** (closes the hook): every round's pieces, today spread over many systems, are brought together in one place. Its conditions are checked and kept, room by room and day by day. Put next to how the round turned out, they show what the good rounds had in common. That is how a recipe gets made, and why it can be trusted: it rests on reliable numbers, not on how the plants looked. Dropped in tomorrow, he'd start from that, not from zero.
  - Be honest about the timeline: the recipe isn't there yet. The warehouse is what makes it *possible*: every round we measure now is a round we can learn from. Every round we don't measure is lost for that purpose.
- **The long holiday** (closes the hook's second question): he can be away for months, because the rounds happen without him, the numbers are checked without him, and the sheet tells him in one look that all is well, if he even wants to look.
- **People know what to do**: the app guides the round, so anyone can do it and nobody has to ask. Because the work is predictable, it's easier to plan who does what and when. The knowledge lives in the system, not in one person: the SOP push made real.
- **Quiet in the background**: no wall of alarms. A wrong number is caught at the door and fixed by whoever typed it. He hears about it only when it matters. It must *feel like less work, not more*.
- **Nothing is lost**: every measurement is kept, ours, unchanged. Whatever direction the business takes, the data is there to answer questions nobody has thought of yet.
- **Let him dream**: *"No more checking homework. What would you do with those hours and that headspace?"* Pause, and let him answer himself.
- (One line, high level: being able to show what happened and when also covers us if anyone ever asks.)
- Closing line: *"This is not an idea. It's built, and it works today for two of our measurements."* (This also answers "what have you been doing".)

### Scale: bigger than drip and drain
**Job**: the point he must not miss: **what I built is the foundation, and drip and drain is just the first thing on it.**
- The hard part is done once: keeping data safe, checking it at the door, the history, the app pattern, the report. Each new dataset reuses all of it. GroSens was added on top, quickly, proving it.
- The path: drip and drain → GroSens → next: **Grodan API, harvesting, production forecasting, the hash department**. Each adds value faster than the one before.
  - Harvesting is the outcome that turns the growing measurements into a recipe: conditions and results side by side.
  - Production forecasting shows it reaches planning, not only the growing rooms.
  - The hash department shows it reaches a whole other department: one system for the company.
- Message: a trusted system that grows with whatever the company needs, and saves time beyond the growing rooms.

### The ask: what's in the way
**Job**: three specific yeses. The obstacles are outside the work itself; one ask per obstacle. Then stop talking.
1. **Time** → *protected time*: *X days per week* for the next *N* months. Part of it goes to training a second person, so this never depends on one person either.
2. **Nijmko** → *his weight behind the server request*, live by *date*. Until then it runs on my laptop and can't run in the background for everyone.
3. **Grodan** → *approval to connect their API now*. Every week we wait, another week of history is gone.
- Final line, back to the hook: *"Next year, I want you to take that long holiday, and come back to a round as good as our best."*

## Objections to prepare (not on slides)
- **"What if *you* leave?"** The strongest, because it's the same people-dependency. Answer: it's documented, built on standard free tools, and runs on our own server. And the protected time includes training a second person.
- **"We *can* repeat a good round, the team knows how."** Then: when they're away (yesterday), or when they leave? And can anyone say *exactly* what was different in week 3?
- **"So the data will tell us the recipe?"** Not on its own: it needs the conditions *and* the outcome of each round (harvest, quality) side by side. That's why the next datasets matter (scale beat), and why we should start keeping everything now.
- **"Why not just Excel?"** Excel can't refuse a wrong number, can't keep the history safe from being overwritten, and a locked or lost file is exactly today's problem.
- **"Why not buy a product?"** Then someone else holds our data again: Grodan's 30 days, Snapchat.
- **"Won't this make more work for me?"** No: checks happen at the door and are fixed by whoever entered the data. He gets a filled-in sheet, not more alerts.
- **"What does it cost?"** The software is free. The cost is time and a PC we already own.

## More examples to collect (pick what's true)
- His other Excel tasks, with rough minutes a day.
- How many days in the past year a round was skipped (yesterday is the example).
- A good round we'd like to repeat but can't explain, or a bad one we couldn't trace.
- A file overwritten, or a value changed with no trace of what it was before.
- The platform on one laptop: if it breaks, everything is gone. Another reason for the Nijmko step.

## Communication rules for the deck
- Each slide title is the conclusion as a full sentence, not a topic.
- Talk about **his** day: time, worry, chasing people, repeating success. Leave out "pipeline", "dbt", "bronze".
- His own experiences first (yesterday, the mother team, his Excel hours).
- Ask questions he answers himself (the hook, "how many other sheets?", "what would you do with the hours?"): conclusions he reaches himself stick.
- The Excel sheet is shown once, as proof. The value is in the story.
- End on the ask, not on a "Questions?" slide.

## Prep before building the slides (verification)
- [ ] Numbers: his Excel time (15 min a day on this task, plus his others); the GroSens start date; rounds skipped in the past year.
- [ ] Check Bluelab's export and history limits.
- [ ] Decide the time ask (days per week, months) and the Nijmko target date.
- [ ] List the systems a round's pieces are spread over today (apps, sheets, folders): a count, or their logos side by side, makes "scattered over many systems" visible in the story.
- [ ] One screenshot of the daily Excel sheet.
- [ ] Rehearse in 10 minutes, then test each beat: after the hook, does he want to hear more? After the future, is he picturing his own Monday? After scale, does he see it as company-wide? After the ask, does he know exactly what to say yes to?
