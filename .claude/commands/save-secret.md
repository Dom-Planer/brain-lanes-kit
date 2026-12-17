---
id: "cmd-save-secret"
aliases: ["cmd-save-secret", "save-secret"]
type: "Command"
namespace: "personal-operator"
lifecycle_state: "research"
summary: "Command that stores an API key or token in the macOS Keychain without any agent seeing the value, and uses it later without printing it."
confidence: 0.8
retrieval_class: "identity"
export_class: "internal"
description: "Get a new secret (API key, token, password) from the operator into the macOS Keychain, then use it through extras/secrets/kc.sh."
created: "2026-12-11"
---

# /save-secret NAME

Use this whenever a tool needs a key or token. The rule behind it: a secret never appears in chat, in a
file in this repo, in a command line or in shell history. Agents never see the value.

## 1. Pick the name
Upper snake case, e.g. `SHOP_TOKEN`. Check it is free: `bash extras/secrets/kc.sh list` (names only).

## 2. The operator saves it (the agent does NOT)
Tell the operator to open a terminal, run the line below, and paste the value when asked (nothing shows
while typing; it asks twice):

```bash
bash ~/brain/extras/secrets/kc.sh save SHOP_TOKEN
```

An agent never runs `save` and never asks for the value in chat. If a value was pasted into chat by
mistake, tell the operator to revoke it at the provider and save a new one.

## 3. Check
`bash extras/secrets/kc.sh list` shows the name. That is all an agent can see.

## 4. Use
```bash
bash extras/secrets/kc.sh run SHOP_TOKEN -- <the command that needs the token>
```
The value reaches only that one command, as an environment variable, and appears as `<concealed>` in any
output. Several secrets: `run A B=OTHER_VAR -- command`.

## If 1Password is installed (better: a Touch ID check on every use)
Check: `op --version` and `op whoami`. Then the operator, not the agent, does this once per secret:
1. In the 1Password app, create an item in the vault "Agents" (category API Credential, title e.g. `Shop`),
   paste the value into its `credential` field. Nothing is typed into chat or a terminal.
2. The agent writes only a reference, never the value: `op://Agents/Shop/credential`.
3. Use it: `op run --env-file=<file with SHOP_TOKEN=op://Agents/Shop/credential> -- <command>`.
   1Password asks for Touch ID, the value reaches only that command, and output is masked.
Keep `extras/secrets/kc.sh` as the fallback when 1Password is not available.

## Limits (say them out loud)
- It protects scripts and API calls an agent runs. A token registered with `claude mcp add --header` is
  stored by Claude itself in `~/.claude.json`: keep those tokens read-only and scoped to one base or project.
- It is the Mac login Keychain: anyone logged in as the operator with the unlocked Mac can read it.
- Revoke at the provider when a key may have leaked. Rotating beats hiding.
