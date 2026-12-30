---
summary: Set up a repo so a machine, not a feeling, decides what is done.
tags: factory, checks
group: Major
date: 2026-12-15
icon: check
---

# Software Factory Guide

How to set up a repo so agents (or people) can tell "done" from "not done" without judgment calls. Written from building `ShadowAlzazel/anime-rig` in December 2026.

## The idea in one paragraph

A software factory is a repo where agents write most of the code and **verification decides what lands**. Following Lauren (@poteto), ignore the buzzword and build the layers of checks underneath it. Every rule a machine can enforce moves out of prose and into a lint or a test. Whatever prose is left is real judgment. The factory that works is the one you build around your own code.

## The layers, most automatic first

1. **Codebase shape**: folder layout, file naming, tests next to the code they test.
2. **Static analysis**: formatter, linter, strict type checks.
3. **Tests**: unit tests, plus tests against the real third-party code you depend on.
4. **Formal methods**: proofs or model checking, where they're worth it (often "not started", and saying so is fine).
5. **Runtime verification**: validators that run on real inputs and assets, and browser smoke tests.
6. **Feedback loop**: one command, fast, clear PASS/FAIL, run in pre-commit and CI.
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
4. **AGENTS.md**, kept short:
   - a table that maps each rule to the check that enforces it
   - a separate short "judgment" section for what can't be checked
   - the line: *Definition of done: `npm run check` passes.*
5. **A pre-commit hook** running the fast subset (format, lint, rules), plus a **CI workflow** running the full check and the build.
6. **Break it on purpose**: add a `console.log`, an untagged TODO, an untested file, and a misspelled rule name in AGENTS.md. Confirm each one fails. A check you've never seen fail isn't proven.
7. **Only now** build the features.

## What it actually caught (anime-rig)

- **A stale allowlist entry.** Format, lint, types and tests all passed, but the rules step failed: a file was marked "needs no test" after it had gained one. No other layer would have noticed.
- **A stray backslash** in a closing `</script>` tag. Lint, the type check and the formatter all flagged it right away, before anyone saw a blank page.
- **A validator misconfiguration.** The layer validator reported every sample layer as empty, which revealed that the PSD reader wasn't returning pixel data.
- **Its own docs.** The build write-up itself failed the format step until it was formatted.
- **Tripwires that never fired**, like the test running the real LivLiv importer and the check that the sample matches its generator. These don't catch anything today. They guard future changes.

Be honest when a check caught nothing. Don't inflate it.

## Where it didn't help (fill these gaps next)

- **Rendering.** No check opened a browser. `curl` only proves files are served. A human-style look in a real browser was the only proof the demo rendered. Next rule: a headless browser smoke test that fails on a blank canvas, console errors or 404s.
- Hardware paths like camera and mic were untested.
- Bundle size only warned. Make it a budget that fails.
- Formal methods weren't started, and runtime verification was partial. Say so in the README.

## Working with an agent in a factory repo

1. Read AGENTS.md.
2. Make the change, with its test.
3. Run the check command, and fix whatever it names.
4. Repeat until it prints PASS. That is "done", not a feeling.
5. If you keep repeating a rule in reviews or prompts, turn it into a new rule file with a test, and add it to AGENTS.md (the sync rule will remind you).

## Adding a new rule

1. Create `scripts/rules/rules/<name>.ts` exporting `{ id, description, check(ctx) }`, which returns a list of violations.
2. Write `<name>.test.ts` with one passing and one failing fixture.
3. Register it in `scripts/rules/registry.ts`.
4. Add a row for it to the AGENTS.md table.
5. Run the check. `rule-hygiene` and `agents-md-sync` fail if you skipped step 2, 3 or 4.

## Git and publishing notes from this run

- Push from a non-main branch, open a PR, and let the owner merge. Never force-push.
- Scan the full history for secrets before making a repo public.
- Tokens without the `workflow` scope can't push `.github/workflows/*`. Plan for that when first publishing.
- After publishing, clone fresh with no login and run install, check and build. That's the real test that a stranger can use it.

## Reference

- Example repo: https://github.com/ShadowAlzazel/anime-rig (see `AGENTS.md`, `scripts/check.ts`, `scripts/rules/`, `docs/HOW-IT-WAS-BUILT.md`)
