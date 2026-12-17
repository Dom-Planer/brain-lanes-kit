---
id: "cmd-pre-compact"
aliases: ["cmd-pre-compact", "pre-compact"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that saves a lane session's board and state to the repo before the chat is compacted or replaced."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "Save the lane before compacting: board and state to files, commit, verify clean, and return a short starter prompt to paste afterwards."
created: "2026-12-11"
---

# /pre-compact

Long chats get compacted and the summary loses detail. So the lane's truth lives in files,
and the chat is disposable. Run this before `/compact` (Claude Code) or before starting a
new thread (Codex).

1. **Board.** Run steps 3 and 4 of /lane without a new sweep: bring `BOARD.md` and
   `STATE.md` up to date with everything this session knows. Add rules the operator gave
   in this session to the board's Notes, dated.
2. **Session record.** Append a block `## <date time> PRE-COMPACT` to this session's
   record in `sessions/active/`: what is live and how to roll it back, what is still
   running, who owns each open thing, what the operator said not to do.
3. **Commit.** Commit every file this session changed. Push if the repo has a remote.
4. **Verify.** `git status --porcelain` is empty or lists only files you can name.
   Anything that matters and sits only in chat or in a temp folder: move it to the repo.
5. **Starter.** Return one block for the operator to paste afterwards:

```text
You are the lane agent for <session name>. Read lanes/<slug>/LANE.md, STATE.md and
BOARD.md, then the newest PRE-COMPACT block in <session record path>. Keep the board
numbers. Run /lane and tell me what needs me. Any claim about the past: read the source first.
```

Never run the compaction yourself and never close the session: that is the operator's click.
