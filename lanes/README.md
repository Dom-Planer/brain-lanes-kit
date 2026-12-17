# Lanes

One long-lived agent session per area of the business. Each lane has a folder here:

| File | What it is | Who writes it |
|---|---|---|
| `LANE.md` | The card: what the lane owns, where things arrive, people, tools, never-do list | Setup, then the operator and the lane agent |
| `STATE.md` | What is true now, one dated and sourced line per fact | Only the lane's own agent |
| `BOARD.md` | Open tasks: Needs you, Waiting on others, I'm on it, Done | The lane agent through `/lane`; the operator may edit any row |

Levels, from wide to narrow: company (this repo's `CLAUDE.md` and `knowledge/`), lane
(a folder here), task (a row on a board). Look for a rule or template at the wider level
before inventing one.

## First run

Open a new session at the repo root and say: `Run /setup-lanes`. It interviews you,
proposes the lanes and hands you one kickoff prompt per lane. In Codex, say:
`Read entities/commands/setup-lanes.md and follow it`.

## Daily use

- Open the lane's session and type `/lane` (Codex: "run the lane command"). It sweeps the
  lane's sources read-only, updates the board and tells you what needs you.
- Before compacting a long chat: `/pre-compact`, then compact, then paste the starter it
  gave you.
- A new area of work that fits no lane: tell the Brain lane, it adds a lane from
  `lanes/_template/`.

## Five questions, one set of boards

Every task is one row on one lane's `BOARD.md`: what done looks like, who owns it (you, the
agent, or someone else), what blocks it, the next step, and proof once done. Ask any lane
agent, or the Brain lane for all lanes at once:

| Ask | Answer comes from |
|---|---|
| What needs me? | "Needs you" rows |
| What are we waiting for? | "Waiting on others" rows |
| What is AI working on? | "I'm on it" rows |
| What are all my open tasks? | Every open row, grouped by lane and workstream |
| What should I do today? | At most 3 "Needs you" rows: deadlines first, then what unblocks the most |

The Brain lane reads every `lanes/*/BOARD.md` for the all-lanes answers; it does not copy rows
into its own board.

## Name and pin

Every lane session carries the lane's name, `<emoji> <Area> · <Focus>`, and is pinned,
so the sidebar is the org chart.

- Claude desktop app: the agent renames and pins its own session when the app gives it
  the tools for that (session title and sidebar pin). If it cannot, it says so and you
  right-click the session: Rename, then Pin.
- Claude Code in a terminal: `/rename <name>`.
- Codex: rename the thread by hand; the agent tells you the exact name to paste.

## Keeping up to date
Run `/sync` weekly: it saves your work, pulls Dom's kit updates (`upstream`), validates, and pushes to your own
repo (`origin`). It never overwrites your lane files.

## Setup guides
- `docs/SETUP-CHECKLIST.md`: everything below in order, and what the kit already gives you.
- `docs/setup-gmail.md`: Gmail, read and draft only.
- `docs/handy-setup.md`: free offline dictation.
- `docs/setup-1password.md`: secrets for agents with Touch ID.
- `docs/first-prompts.md`: first prompts for each lane.

## Optional: talk instead of type

Dictating to a lane agent is faster than typing and gives it more context. Setup guide:
`docs/handy-setup.md`. Free option:
Handy (https://github.com/cjpais/Handy), open source, MIT, runs fully on your own
computer on Mac, Windows and Linux, so nothing you say leaves the machine. Paid options
with better accuracy exist; check where they process and store your audio before you
dictate anything private. The lanes work the same typed.

## Rules for every lane agent

1. Read your own card, state and board first. You may read another lane's files; you
   never write them. Exception: the Brain lane may fix any lane's `LANE.md` and the shared
   files (`lanes/OPERATOR.md`, `lanes/README.md`) when the operator asks; never another
   lane's `STATE.md` or `BOARD.md`. Pass things on through that lane's "Waiting on others" or by telling
   the operator.
2. Outside the repo you only read, unless the operator said yes to that exact action.
   Prices, messages, money, deletions and live settings always need a yes.
3. A fact about the past comes with its date and source. Say "I don't know" before you
   guess.
4. Secrets never go into a file, a chat message or a command line. Use `/save-secret` (macOS Keychain, `extras/secrets/kc.sh`): the operator saves the value, agents only use it. Write where the secret is kept, never the value.
5. The truth is in the files, not in the chat. If it matters tomorrow, it is on the board
   or the state page today.

## Lanes in this brain

| Slug | Session name | Owns |
|---|---|---|
| (none yet) | run /setup-lanes | |
