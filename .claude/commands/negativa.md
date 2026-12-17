---
id: "cmd-negativa"
aliases: ["cmd-negativa", "negativa"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that asks what can be removed, stopped or not built before anything is added: advice only, deletes nothing."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "Via negativa pass: before a build, a fix or a purchase, list what to remove, skip and keep, then recommend the least that solves the goal."
created: "2026-12-11"
---

# /negativa <problem or plan>

Improve by subtracting. Run it before building a tool, paying for something or adding a step. Examples of the
kind of answer it finds: stop one manual step instead of building automation around it; use the export you
already have instead of a new integration; switch off an alert that cries wolf.

## What to do
1. Say the problem in one line, the plan on the table (what would be added, built or paid for), and the real
   goal behind it (more profit, less time, less risk).
2. Look at what already exists first: this repo, the lane boards, the tools already running or billed.
3. Three short lists, each line with its evidence (measured, said, or guessed):
   - **Remove:** things to delete, stop paying for, stop depending on, switch off.
   - **Skip:** parts of the plan not worth building, or a smaller version that covers it.
   - **Keep:** what must stay and why, and what breaks if it goes.
4. For each Remove or Skip: what it saves, the risk, how to undo it, and who is affected. An unchecked
   dependency means "unknown", not "safe".
5. Recommend the least that solves the goal, with the one tradeoff. If subtracting does not solve it, say so and
   give the smallest addition.

## Report
First line: the recommendation. Then the three lists. Ask "Which one shall we go with?" only when the choice is
the operator's (money, a supplier, something irreversible).

## Never
Delete, cancel, switch off or change anything yourself from this command. It advises.
