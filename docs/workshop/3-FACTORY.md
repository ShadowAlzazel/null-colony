---
summary: Set up a repo so a machine, not a feeling, decides what is done.
tags: factory, checks
group: Major
date: 2026-12-29
icon: check
---

# Software Factory Guide

How to set up a repo so agents (or people) can tell "done" from "not done" without judgment calls. Written from building `ShadowAlzazel/anime-rig` in December 2026, with later lessons from building Null-Concierge on December 29, 2026.

## The idea in one paragraph

A software factory is a repo where agents write most of the code and **verification decides what lands**. Following Lauren (@poteto), ignore the buzzword and build the layers of checks underneath it. Every rule a machine can enforce moves out of prose and into a lint or a test. Whatever prose is left is real judgment. The factory that works is the one you build around your own code.

## The layers, most automatic first

1. **Codebase shape**: folder layout, file naming, tests next to the code they test.
2. **Static analysis**: formatter, linter, strict type checks.
3. **Tests**: unit tests, plus tests against the real third-party code you depend on.
4. **Formal methods**: proofs or model checking, where they're worth it (often "not started", and saying so is fine).
5. **Runtime verification**: validators that run on real inputs and assets, and browser smoke tests.
6. **Feedback loop**: clear PASS/FAIL, with a fast check for working and pre-commit, and a full check before the PR and in CI.
7. **Agent judgment**: last, and only for what's left.

## Setup order

Build the checks **before** feature code. Then every mistake made while building features gets caught immediately, instead of being found later by eye.

0. **Research the dependencies first.** Read the real docs and source of the core library before scaffolding, since its conventions shape your rules. Never invent an API.
1. **The scaffold**: language, framework, strict types.
2. **The single check command** (`npm run check` or equivalent). It runs these steps in order and stops at the first failure:
   - format check
   - lint
   - type check (fail on warnings)
   - tests
   - custom repo rules

   It prints a summary like `RESULT: PASS - all 5 steps passed. Definition of done is met.` or `RESULT: FAIL - step "x" failed. NOT DONE.` Later steps are marked SKIP after a failure.
3. **Custom repo rules**: a small script with **one file per rule**, a **registry**, and a **test for each rule**. The rules we started with:
   - `test-colocation`: every source module has a test file or an allowlist entry with a written reason. It also fails on stale allowlist entries.
   - `todo-issue-tag`: TODOs need an issue tag, like `TODO(#12)`.
   - `no-console-log`: no debug logging in source.
   - `no-unexplained-suppression`: no `@ts-ignore`; every suppression needs a written reason.
   - `rule-hygiene`: every rule file is registered and tested.
   - `agents-md-sync`: AGENTS.md names exactly the rules and scripts that exist.
   - Domain rules: in anime-rig, every character PSD must pass the layer validator and have a CREDITS.md.
   - A rule to add next: no clock-dependent checks (see below).
4. **AGENTS.md**, kept short:
   - a table that maps each rule to the check that enforces it
   - a separate short "judgment" section for what can't be checked
   - the line: *Definition of done: `npm run check` passes.*
5. **A pre-commit hook** running the fast check (format, lint, rules, and tests near the change), plus a **CI workflow** running the full check and the build.
6. **Break it on purpose**: add a `console.log`, an untagged TODO, an untested file, and a misspelled rule name in AGENTS.md. Confirm each one fails. A check you've never seen fail isn't proven.
7. **Only now** build the features.

### No clock-dependent checks

**A check that depends on the clock isn't a check.** The same code should give the same result in the morning and in the evening, on any machine.

In Null-Concierge, tickets recorded when they finished in UTC, but the burndown report chose its days with the machine's local `date.today()`. The check passed in UTC and failed every evening after 4 PM Pacific, when UTC had already moved to the next day. No layer caught it beforehand. Two burndown tests failed during an evening run on Pacific time and exposed it. The reports were wrong too: a ticket just finished could be missing from today's burndown. Changing only the tests would have hidden that.

Null-Concierge PR #76 fixed the code so that sprints, burndown and throughput all count UTC days.

- **Store and compare in one time zone.** Default to UTC. In Python, use `datetime.now(timezone.utc)` instead of `date.today()` or a bare `datetime.now()`.
- **Pass time in.** Give the code the time or the current date as an argument, and let tests freeze it, especially just before and just after midnight UTC.
- **Write a rule for it if you can.** Look for local-clock calls in the code and in the tests, and require a written reason for any exception.
- **Run the tests under two far-apart time zones in `scripts/check.sh` itself.** Our CI runs only by hand, and every release runs the check, so that is where the second zone is sure to run:

```bash
status=0
TZ=UTC python -m unittest || status=1
TZ=Pacific/Kiritimati python -m unittest || status=1
exit "$status"
```

Use your repo's own test command. Kiritimati is UTC+14, so its date often differs from the date in UTC. Run both even if the first fails, so you see whether they disagree. Two time zones won't catch every clock problem. The frozen-time test is still needed for the boundaries.

## Runtime verification (layer 5)

`curl` only proves that a server returns files. Start the app with sample data and open it in a headless browser, such as Playwright. The smoke check should:

- **Open the changed pages** and wait for the page to render. Fail if the page is blank: no visible text, or a canvas with nothing drawn on it.
- **Fail on console errors** and on uncaught errors in the page. Attach these listeners before opening the page, or you'll miss errors that happen while it loads.
- **Fail on 404s**, for the page itself and for anything it loads, like scripts, styles, images and API calls. Report the missing address so it's easy to fix.
- **Save screenshots only when needed:** one when a check fails, to show what broke, and ones for the PR description when the change is visible.

This replaces checking pages with screenshots taken by hand. Take screenshots for the PR description only when the change is visible to a user, and take only the ones that show the change. A backend, database or test change needs no screenshots; say in the PR that no browser was needed.

A small Playwright example of what to collect, for a page that renders text:

```js
const failures = [];
page.on("console", (msg) => {
  if (msg.type() === "error") failures.push(msg.text());
});
page.on("pageerror", (err) => failures.push(err.message));
page.on("response", (res) => {
  if (res.status() === 404) failures.push("404 " + res.url());
});

await page.goto(url);
const content = page.locator("main");
await content.waitFor({ state: "visible" }).catch(() => {});
if (!(await content.isVisible()) || !(await content.innerText()).trim()) {
  failures.push("blank page");
}
```

Use the element that holds your page's main content in place of `main`; for a canvas app, check the canvas pixels. If `failures` isn't empty, save a screenshot, print the failures and exit with an error.

On December 29, 2026, each Null-Concierge job that changed the interface opened a browser and took screenshots by hand. A script makes the same checks every time and gives a PASS or a FAIL. Prove the script once by serving a blank page, adding a console error, and breaking the address of a script.

A smoke check shows that the page renders. It doesn't show that a drag with a real mouse feels right or that the colors look good. Say which of those still needs a person.

## Feedback loop (layer 6)

One check script can offer two tiers. Both print a clear PASS or FAIL.

| Tier | What runs | When |
| --- | --- | --- |
| **Fast check** | Format, lint, custom rules, and tests near the change | While working, and in pre-commit |
| **Full check** | Every step, every test, and the build where there is one | Once before opening the PR, and in CI |

Null-Concierge's pre-commit hook runs `scripts/check.sh --fast`, which covers format, lint and rules. That fast check skips all tests, so run the nearby tests yourself:

```bash
scripts/check.sh --fast
python -m unittest tests.test_reports
```

Tests near the change are the test for the file you edited and the tests for the code that calls it most directly. null-colony's own `scripts/check.sh` has no fast option; you can run one test file instead:

```bash
python -m unittest nullcolony.test_workshop
```

**Agents run the full check once at the end, not after every edit.** Put the exact RESULT line in the PR. If the full check fails, fix the problem with the fast check, then run the full check again. If you merge in newer code from `dev` and it touches your change, run the full check again before the PR is merged.

If your repo runs CI only by hand, as null-colony does, the full check before the PR carries more weight, and the release must still run it.

## What it actually caught

### anime-rig

- **A stale allowlist entry.** Format, lint, types and tests all passed, but the rules step failed: a file was marked "needs no test" after it had gained one. No other layer would have noticed.
- **A stray backslash** in a closing `</script>` tag. Lint, the type check and the formatter all flagged it right away, before anyone saw a blank page.
- **A validator misconfiguration.** The layer validator reported every sample layer as empty, which revealed that the PSD reader wasn't returning pixel data.
- **Its own docs.** The build write-up itself failed the format step until it was formatted.
- **Tripwires that never fired**, like the test running the real LivLiv importer and the check that the sample matches its generator. These don't catch anything today. They guard future changes.

### Null-Concierge (December 29, 2026)

- **Missed until an evening run: the time zone bug.** The setup checks didn't notice that the burndown mixed local dates with UTC ticket times. Two burndown tests failed when the check ran on Pacific time in the evening; in UTC, they passed. PR #76 added a test that freezes the clock around a UTC week boundary.
- **Caught late: NCC-43 was already fixed.** The existing checks passed, but passing doesn't say whether a ticket is still needed. The agent found the earlier fix only after it started on the ticket. The new proof test did its job: it passed on the current code and failed with the old code put back. Finding the earlier fix sooner would have saved the setup of a separate job.

Be honest when a check caught nothing. Don't inflate it.

## Where it didn't help (fill these gaps next)

- **Rendering.** In anime-rig, no check opened a browser. A human-style look in a real browser was the only proof the demo rendered. Next: the headless UI smoke check described under runtime verification, failing on a blank page or canvas, console errors or 404s.
- **Time zones.** No layer in Null-Concierge caught the mixed local and UTC dates before an evening run did. Add the two-zone run to the full check.
- Hardware paths like camera and mic were untested.
- Bundle size only warned. Make it a budget that fails.
- Formal methods weren't started, and runtime verification was partial. Say so in the README.

## Working with an agent in a factory repo

0. **Check whether it's already done.** Fetch the target branch first. Read its log, read `docs/PLAN.md`, and look at recent merges on that branch. Tickets can stay open after another change fixes them.

   If it's already done, don't build it again. The only work left is the proof the ticket asks for, if that proof is missing. If the proof also exists, point to it and write no code.

   NCC-43 in Null-Concierge asked for a project's chat to stop reading more database rows as its threads grew. The fix had already merged in PR #67, and `docs/PLAN.md` recorded it. The remaining work was one test against a real Turso server. Once the pages were full, adding 60 more finished tickets added no rows read: the newest page and the page back stayed at 162 rows. Before the fix, they grew to 385 and 425. With the old code put back, the test failed.
1. Read AGENTS.md.
2. Make the change, with its test. Use the fast check while you work.
3. Run the full check command once, at the end. If it fails, fix what it names and run it again.
4. Open the PR when it prints PASS. That is "done", not a feeling.
5. If you keep repeating a rule in reviews or prompts, turn it into a new rule file with a test, and add it to AGENTS.md (the sync rule will remind you).

For step 0, this is enough to start:

```bash
git fetch origin
git log --oneline -20 origin/dev
git log --oneline -10 origin/dev -- path/to/file
gh pr list --state merged --base dev --limit 20
```

Search the log and `docs/PLAN.md` for the ticket number and for the name of the function or page. Read the current code too. A commit message can claim more than the code does.

## Many agents at once

Group tickets by the files and the area they touch before handing them out. Read each ticket and look up the likely files in `docs/ANATOMY.md`. Use the area, not just the ticket titles.

- **One worker per area.** That worker does its tickets in a row, sharing one clone, one environment, and what it has already read. Each ticket can still get its own commit or PR if that makes review easier.
- **Parallel only across separate areas.** Two workers shouldn't change the same files at the same time. If two areas turn out to share a file, give both tickets to one worker.
- **Example:** on December 29, 2026, three Null-Concierge tickets (NCC-46, NCC-47 and NCC-48) all changed the Board and its styling. Each had its own worker, and each worker cloned the repo, set up its environment and read the code from scratch. Those three belong to one worker.

Sharing cuts repeated setup, repeated reading and repeated full checks. It saves effort and usage. The cost is that the worker finishes its tickets one after another.

**Branches.** Cut each branch from `dev` and open PRs against `dev`. A release keeper moves `dev` to `main` and releases it: [the workflow](2-WORKFLOW.md). An agent merges its own PR into `dev` once the full check prints PASS, without asking: `dev` is never live, and the full check runs again on the way to `main`. Agents don't move `main` or prod; that waits for the owner's word. If `dev` moves ahead, merge it into your branch:

```bash
git fetch origin
git merge origin/dev
```

Never rebase, and never force-push. A merge keeps the commits other people and agents have already seen, and a normal push adds to them.

**PRs.** Each agent says plainly in its PR what it designed and what it checked. Separate your own design decisions from what the ticket already specified. Name the commands and their results, say whether a browser was opened, and list what you didn't check. Another agent or the reviewer should be able to see this without reading the whole chat.

## Adding a new rule

1. Create `scripts/rules/rules/<name>.ts` exporting `{ id, description, check(ctx) }`, which returns a list of violations.
2. Write `<name>.test.ts` with one passing and one failing fixture.
3. Register it in `scripts/rules/registry.ts`.
4. Add a row for it to the AGENTS.md table.
5. Run the check. `rule-hygiene` and `agents-md-sync` fail if you skipped step 2, 3 or 4.

## Git and publishing notes from this run

- Push from your own branch, open a PR against `dev`, and merge it once the full check prints PASS. Never rebase or force-push.
- Scan the full history for secrets before making a repo public.
- Tokens without the `workflow` scope can't push `.github/workflows/*`. Plan for that when first publishing.
- After publishing, clone fresh with no login and run install, check and build. That's the real test that a stranger can use it.

## Reference

- Example repo: https://github.com/ShadowAlzazel/anime-rig (see `AGENTS.md`, `scripts/check.ts`, `scripts/rules/`, `docs/HOW-IT-WAS-BUILT.md`)
