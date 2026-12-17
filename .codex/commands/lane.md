---
id: "cmd-lane"
aliases: ["cmd-lane", "lane"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that rebuilds a lane's task board from its real sources and reports what needs the operator."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "Rebuild this lane's open-task board from the real sources, save it as BOARD.md next to the lane card, and report Needs you, Waiting on others, I'm on it, Done. Read-only toward the outside world."
created: "2026-12-11"
---

# /lane [slug]

The day-to-day command of a lane agent. Run it when a session wakes up, after a compaction,
or whenever the operator asks "what's open". It only reads the outside world and only writes
inside `lanes/<slug>/`.

## 1. Find the lane

`ls lanes/*/LANE.md` (skip `lanes/_template/`) and pick this session's lane (the argument or the session name says
which). First thing in any lane session: if the session does not yet carry the lane's
session name and pin, set them (see `lanes/README.md`, "Name and pin"). No card for this
lane: stop and tell the operator to run /setup-lanes or to give the lane's sources and
people.

## 2. Sweep (read-only)

Go through "Where things arrive" on the card, in order: chats, inboxes, dashboards, app
output, files, call notes in `intake/`. Public web pages listed there are read with a
read-only fetch; a page that loads its content by script needs the browser, so never call it
empty from a plain fetch alone. Per source note the newest item, who it is from
and when. Never send, reply, react, mark as read, change a setting or change a price. A
source you could not read goes under "Could not read" with the reason. Never say "all
clear" over a source you did not read.

## 3. Reconcile with the board

For every row on `BOARD.md`: is it still true? Check the source before closing or opening
a row. New rows come from the sweep: someone else spoke last, a question is unanswered,
something was promised and is not shown as done, a number crossed a line the card names.
Ids are stable and never reused. Every row names its source and its owner: the operator,
this lane agent, a named person, another lane, or "unknown". Something that belongs to
another lane goes to "Waiting on others" with that lane named. Do not do another lane's
work.

About the past, search first: read the dated source before stating what was said, decided
or measured, and keep measured, said and guessed apart.

## 4. Write BOARD.md and STATE.md

Update the tables and the header lines (Updated, Last sweep, Could not read). Done rows
stay 7 days, then drop. Update `STATE.md` only with facts that changed, one line each:
fact (date, measured or said or guessed, pointer to the source). Newest wins; mark a
replaced line `SUPERSEDED <date>`. Commit: `lane <slug>: board <date>`.

## 5. Subtract

Look at each open row and ask what can be dropped, stopped or not built. Rows nobody waits
on move to "Dropped (date)" with a one-line reason. Where a smaller step does the job (an
export instead of new access, an existing tool instead of a build), write the smaller step
in the row. Dropping a board row is reversible, so do it. Cancelling, deleting or switching
off anything outside the board is a recommendation for the operator, never an action.

## 6. Report

Keep it short enough to read on a phone.

First line: "Checked N sources; newest item <time>. Board: <k> need you, <w> waiting,
<d> done." Then by row number, one line each: **Needs you** (the exact ask plus your
recommendation), **Waiting on others** (who, since when), **I'm on it** (next
deliverable), **Done** (shown once). Then what was dropped. End with the one decision
that unblocks the most, if there is one.

## Never

Send, spend, publish, delete or change a live price or setting without the operator's
yes. Close a row on a guess. Write into another lane's folder.
