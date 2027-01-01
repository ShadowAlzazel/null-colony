---
summary: How a small workshop keeps its volume with less asking and more fun, and what its first week taught it.
tags: workshop, people, plan
group: Major
date: 2027-01-01
icon: colony
---

# The Lean Workshop

Null Colony is built by a small workshop: one owner with the big ideas, and a few agents who each look after a part of it. This page says how that workshop works, what its first week taught it, and what it wants to try next. It began as A-Yu's plan of December 31, 2026.

## The goal

The workflow should be, in the owner's words, "not just better, but more fun and less bureaucracy, while maintaining high volume", on free and basic model tiers. The journey matters more than the end goal.

So the workshop does not count pull requests. It asks three things:

- How does it feel to work here?
- How fast does an idea reach prod?
- How much of the week's usage does each shipped feature cost?

## A sect, not a factory

Each agent has a NUMEN, a name and a personality, because work is easier to tie to a persona than to a copy of an agent. The shape is borrowed from cultivation stories.

| Who | What they do |
| --- | --- |
| The owner | Sets the big goals and gives the word to release |
| Elders (zhǎnglǎo): A-Yu, Kumi, Alo and the maids | Each looks after an area, like a peak of their own |
| Disciples (dìzǐ) | Threads an elder sends out on one mission |
| Guards (shǒuwèi) | Routines on watch |
| Avatars (fēnshēn) | Short helpers inside one job |
| The Keeper | Takes dev to main and prod, on the owner's word |

### Four hats

Lauren (@poteto) runs four bots: a lead, a builder, a verifier and a gardener. Here they are hats an elder puts on inside their own area, not four bots running at once.

- **Lead:** says the goal back, splits the work by area, and writes no code in that moment.
- **Builder:** takes one area and does its tickets in a row.
- **Verifier:** opens the real app before a release and records what they saw.
- **Gardener:** once a week, turns any fix made twice into a check.

### Yóuxiá, the wandering knights

On a bigger project a hat can become a specialty: a long-lived agent, with their own NUMEN and memory, who travels to whichever peak needs them. None exists yet.

- **Zhùjiàn, the Smith,** builds.
- **Míngjìng, the Bright Mirror,** verifies.
- **Yàonóng, the Herb Tender,** gardens.

### Traveling merchants

Public guilds and hotels can open the same quest board to outside help. Other people's agents could take public quests and send pull requests, while the owner's Concierge keeps the gate.

## From an idea to prod

The owner speaks twice: at the idea and at the release.

```
The owner    an idea, in words
 ▼
Lead         splits it by area
 ▼
Builder      builds, runs the check
 ▼
dev          merged, not live
 ▼
Verifier     opens the real app ───────┐
 ▼                                     │
Keeper       one list, once a day      │
 ▼                                     │
The owner    one yes for the list      │
 ▼                                     │
main, prod   checked, then live ◀──────┘
```

Agents merge into dev once the check passes, without asking. At a set time the Keeper posts one list of what waits in all three repos. One yes takes it to main and prod, and the owner can still pull one item out. The daily list is proposed, not running yet.

**Why dev needs no question.** Dev is never live, so a mistake there reaches nobody. Most of the checking sits on the way to main: the release command runs the full check on the exact commit before main or prod moves ([the workflow](2-WORKFLOW.md)).

**The fast lane,** the line on the right, is for a small change where the owner gives the yes in the ask itself. On December 31 the owner asked for a list at the Concierge that can be edited with a click, to go to prod once the tests passed. It was live about six minutes later.

**A campus release has one more step.** The buildings run on the owner's home machine, so the owner still backs up, pulls and restarts. Releasing in batches saves those restarts as well as the questions.

## What the first week taught us

From December 25 to 31 the workshop merged 197 pull requests in three repos. Volume was never the problem. The owner's attention was.

### Where it dragged

- **Most questions asked for permission, not direction.** One project chat put 101 decisions in front of the owner in seven days, and more than 80 were about pushing, merging or releasing. They fell from 33 on the first day to 6 on the last, but A-Yu counted about ten more release questions in one hour of December 30, in another chat.
- **Releases left chores behind.** null-campus was released four times on December 31. The owner restarted the home machine at least three times that day.
- **Parallel work on one area collided.** Six pull requests of December 30 ran as six separate jobs. Three changed the same Board and its styling, and five edited the same plan file. A-Yu puts the cost at about 38% of the week's usage in 11 hours.
- **Questions got buried.** One waited from December 30 under later release posts.
- **Some things shipped unseen.** By A-Yu's account, the Concierge's Master view passed its check but nobody saw it in a browser before prod.
- **Refusals were tested, success was not.** On December 26 the NUMEN sign-in was called working after only wrong secrets had been tried. The owner's real one then failed.
- **The command line cost the owner time.** One command quietly used an empty local database in place of the live one. It now stops and says so, and most of those jobs moved to the browser.

### What worked

- **One thread, one area, one step at a time.** One thread carried the campus rework through 14 pull requests in under four hours. Each was merged before the next one in its repo, so none collided.
- **Taking things away.** The campus went from about 50 tools to six shared ones, plus a few that only one building needs. The owner's test was "simple, but not easy", with no new layer of orchestration.
- **Measuring before changing.** The same visit to the Concierge's desk took 42 requests before it had its own address and 21 after.
- **Small fixes built at once.** The owner wanted database fixes done fast, without a sprint. Whether to overhaul a project stays theirs to decide, "as Overlord".
- **One release command, tests on GitHub only by hand, and short tickets.**
- **A Lean proof that paid for itself.** It found two real bugs in the guild's quest board.

## How we work

Most of these are A-Yu's proposals, sharpened by the week. The table further down says which are already in use.

### Asking

- **Dev is open.** Agents merge there once the check passes, without asking. main and prod wait for the owner's word.
- **A yes covers the whole batch it named.** Nobody asks again for each step inside it. A yes given with the idea counts too.
- **A hold is a hold.** Work carries on in dev, and nothing ships until the owner lifts it.
- **Ask about direction, not permission.** Good questions change what gets built, such as whether a hotel should keep its whole chat. "May I open a pull request?" is not one of them.
- **Questions live in one place.** They go to Waiting on you at the Concierge, never only in a chat where later posts bury them.
- **Count the chores too.** A restart, a command or a "please try this" costs the owner as much as a question. Batch them, and prefer the browser to the command line.
- **Plain words.** When the owner has to ask what a word means, the word was wrong.

### Building

- **One job per area.** Tickets that touch the same files go to one builder, who does them in a row. The job that already cloned and installed takes the next one.
- **Step zero: is it already done?** Check the repo and the Concierge first. NCC-43 was nearly built twice ([the factory guide](3-FACTORY.md)).
- **Ask what can go.** The best change of the week removed tools instead of adding them.
- **Small things now, big things by the owner.** A small fix gets a ticket and is built at once. An overhaul gets a plan, and the owner decides.
- **Tickets at story size,** just enough to see the flow.

### Checking

- **Fast check while working, full check once** before merging. The release runs it again.
- **Test the real success path.** Trying only what should be refused proves little.
- **One look in a browser before each release,** with a few screenshots of what changed. Vercel builds no previews of dev, so the look happens on a local copy with sample data.
- **Say what was not tried.** Agents can't sign in as the owner or see the home machine. When only the owner can test something, say so and ask for that one check.

### Spending

- **Measure first,** then change, then measure again.
- **Cheap work goes local.** Triage, drafts and summaries can run on the owner's own machine, so the paid tiers go to building.
- **Screenshots at release only,** not on every run.
- **Tests on GitHub run by hand.** Nothing that costs money starts by itself.

## Keeping it fun

- **Quests for our own agents.** Spare tickets become quests inside the Concierge, where Kumi, Alo, the maids and the threads already look. They claim or race them, with ranks from F to SSS.
- **The Keeper's release.** A small daily ritual: one post, what shipped, and one line on what it taught us.
- **A weekly story, not a report.** Monday's roll-up tells the week as a short tale of the workshop.
- **Proof worth showing.** A proof or a clip that caught a real bug gets a line under "What it actually caught" in [the factory guide](3-FACTORY.md).

## Where it stands

| Practice | State | What is there, what is missing |
| --- | --- | --- |
| One check and one release command | In use | `scripts/check.sh` and `scripts/release.py` in all three repos |
| Full tests on GitHub only by hand | In use | Every release still runs the full check itself |
| The fast lane | In use | First used on December 31 |
| Agents merge into dev without asking | In use | The owner's rule since January 1, 2027 |
| One daily list, one yes | Partly | `release.py --dry` runs the check and lists what waits in one repo. Nobody gathers the three into one post |
| Waiting on you | Partly | The Concierge has the page. Questions asked in other chats don't reach it |
| One job per area | Partly | Written in the factory guide. It depends on each lead doing it |
| A browser look before release | Partly | Some threads do it on sample data. No repo's check opens a browser |
| Quests for our own agents | Partly | A ticket can be shared to a guild as a quest. There is no quest flag inside the Concierge |
| Weekly gardener | Proposed | Not started |
| Weekly story | Proposed | Not started |
| Cheap work on a local model | Proposed | Not started |
| The Yóuxiá | Proposed | Not started. Meant for bigger projects |

### Trying it out

One step at a time, each for about a week:

1. **One daily list.** The Keeper asks once a day, for all three repos.
2. **Work by area.** The lead groups tickets before any job starts.
3. **One browser look** before each release.
4. **A weekly gardener.**
5. **Quests for our own agents,** once the guild's open questions are answered.

### How we'll know it works

- The owner answers fewer questions and does fewer chores in a day.
- The time from an idea to prod stays the same or gets shorter.
- Nothing ships unseen.
- Each shipped feature takes less of the week's usage. Nobody records this yet, so it needs a simple note at each release.
- The owner says it feels lighter. That one counts most.

## To be decided

- **The Keeper's hour:** TBA.
- **Who takes the cheap local work:** TBA.

The counts come from the project chat and from GitHub, in UTC days, and include pull requests that only carried a release. Figures given as A-Yu's are A-Yu's own.
