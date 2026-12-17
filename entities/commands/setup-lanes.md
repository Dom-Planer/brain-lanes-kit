---
id: "cmd-setup-lanes"
aliases: ["cmd-setup-lanes", "setup-lanes"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that interviews the operator once and sets up one named agent session per lane of the business."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "First-run interview: learn the business, propose lanes, write each lane card, state page and board, and hand back one kickoff prompt per lane agent."
created: "2026-12-11"
---

# /setup-lanes

Run this once, in a fresh session at the repo root, in Claude Code or Codex. It turns this
brain into a set of lanes: one long-lived agent session per area of the business, each with
a name, an emoji, its own card, its own state page and its own task board.

Why lanes: one chat that does everything forgets and mixes things up. A lane agent only
reads its own branch of the brain, so it stays sharp, and the operator always knows which
session to open for which job.

## 0. Register first

Before writing any file, register this session under `sessions/active/` as the setup
session (operator: the name you are given; surface and provider: what you actually run
on). Name the file `sessions/active/YYYY-MM-DD-setup-lanes.md` (today's date) and start
from `sessions/templates/session-record-template.md`. This session becomes the Brain lane,
which is long-lived, so its record stays active and is not closed out.

Then switch on the commit guard before the first commit: `git config core.hooksPath extras/git-hooks`.
The operator never types commands: you run them and say in one line what they did.

## 1. Interview (ask, do not guess)

Ask in small batches, 2 to 3 questions at a time, and wait for answers. Accept pasted notes,
screenshots or voice dictation. Stop asking as soon as you can draw the lanes.

1. Name, what the business sells, where, and roughly how big (products, orders, team).
2. The departments or jobs that repeat every week. For each: what comes in, what goes out,
   who else is involved (staff, suppliers, platforms, customers).
3. Tools and data per job: apps the operator built, spreadsheets, shop and course platforms, social accounts, inboxes,
   chat groups. Where does each live (repo path, URL, account)? Secrets are never pasted
   here: note only where they are kept.
4. Which job costs the most time, and which mistake would cost the most money. Anything an
   agent must never do on its own (change a price, send a message, spend money).
5. Which AI apps are in use: Claude Code (desktop or terminal), Codex, both.

## 2. Propose the lanes

Propose 3 to 6 lanes. A lane is an area with its own inputs, people and open tasks, not a
single task. Fewer is better: two lanes that share the same data and the same people are
one lane with two workstreams. For each lane give:

- a slug (`courses`, `content`, `shop`),
- a session name in the form `<emoji> <Area> · <Focus>`, one emoji colour per group of
  related lanes so the sidebar reads at a glance (for example `🟧 Products · Courses`,
  `🟦 Audience · Content`, `🟩 Sales · Shop`, `🧠 Brain`),
- one line on what it owns and what it must never do without a yes. Write only the
  never-do items the operator actually said; if none were said for a lane, ask, and
  until answered write `?`.

Always include one `🧠 Brain` lane: it owns this repo's structure, the lane system and
anything that fits no other lane. Let the operator rename, merge or drop lanes, then go on.

## 3. Write the files

1. `lanes/OPERATOR.md`: operator name, business in five lines, the never-do list, the AI
   apps in use, the date.
2. For each lane, copy `lanes/_template/` to `lanes/<slug>/` and fill `LANE.md` (the card)
   from the interview. Replace the `<session name>`, `<slug>` and `<date>` placeholders in
   all three files. Unknowns stay as `?`: an empty card is better than a guessed one. Leave `STATE.md` and `BOARD.md` as stubs: the
   lane's own agent fills them on its first run, because a page written by a stranger agent
   is wrong too often.
3. Replace the placeholder row of the table in `lanes/README.md` with one row per lane.
4. Write `docs/first-prompts.md`: one section per lane with a first real task in the
   operator's own words from the interview (deadlines first). Mark anything you inferred.
5. In `lanes/_template` copies, every example line in brackets or "for example" is replaced
   by what the operator said, or by `?`. No template text stays in a lane card.
6. Commit: `Lanes: first setup (<n> lanes)`.

## 4. Hand over one kickoff prompt per lane

Print one fenced block per lane for the operator to paste into a NEW session each:

```text
You are the lane agent for <session name>. Session name: <session name>.
Rename this session to exactly that name and pin it, first thing.
Then read lanes/README.md and lanes/<slug>/LANE.md, run /lane (if you have no /lane
command, read entities/commands/lane.md and follow it), and tell me what needs me.
```

If this runtime can start sessions itself (the Claude desktop app can), offer to start
them instead of printing, one per lane, with that same prompt.

## 5. Become the Brain lane

Rename this session to the Brain lane's name and pin it. If you have no tool for that,
give the operator the exact name to paste and say so; never claim it was done. By hand it is:
in the left sidebar, right-click this chat, Rename, paste the name; right-click again, Pin. Point to `docs/SETUP-CHECKLIST.md` for what comes next (dictation, 1Password, Gmail, context bar, backup). Say in three lines what was
created and what the operator does next: open each new session once, check that it has
its name and pin, answer its first questions.

## Never

- Invent a department, a person or a tool the operator did not mention.
- Put a password, token or key in any file. Note where it is kept, nothing more.
- Connect to an account, send a message or change a price during setup.
