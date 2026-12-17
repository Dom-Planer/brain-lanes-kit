# Gmail for your agents (read and draft only)

Goal: your lanes can read and search your email and write drafts. They never send, reply, forward or delete.
You send every email yourself.

## Gmail (Claude connector)
1. Claude > Settings > Connectors > Gmail > Connect. Sign in with your own Google account.
2. Open the connector's tool permissions. Allow only: **read, search, create draft**.
3. Set everything else to **Blocked** (or Always ask if blocking is not offered): send, reply, forward,
   delete, filters, labels. In Auto or Bypass mode an unblocked send tool can send without asking.
4. Test in a lane session: "List my 5 newest emails. Read only."

## Never
- Paste a password or token into chat or a file in this repo.
- Add a write scope or a send permission "just to try". Drafts and lists only until you decide
  otherwise, per lane.
