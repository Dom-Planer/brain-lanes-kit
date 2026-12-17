# 1Password for your agents

Why: your agents sometimes need a key or token. With 1Password they ask, you approve with Touch ID, the
value reaches only the command that needs it, and the agent never sees it. Apple Passwords has no command
line, so an agent cannot use it.

## You do (an agent cannot do these)
1. Go to 1password.com (type the address, do not click an ad). Download the Mac app. Create an
   **Individual** account (about $3 a month billed yearly; check the checkout page). Pay yourself.
2. Save the **Emergency Kit** PDF somewhere safe, not in Downloads and not in a folder that syncs with
   other files. It contains your account recovery key.
3. Install the browser extension (Chrome Web Store, published by 1Password).
4. Skip "Migrate your data" for now. Importing old passwords means a plain CSV on disk: do it later, alone,
   and delete the CSV right after.
5. In the app: Vaults, "+", create a vault called **Agents**.
6. Settings (Cmd+,) > Security: turn on Touch ID. Settings > Developer: turn on **Integrate with 1Password CLI**.

## Your agent does (paste this to your Brain agent)
```text
Help me finish the 1Password setup. Install the command-line tool "op" from developer.1password.com/docs/cli/get-started.
Before installing, verify the package: pkgutil --check-signature must show it is signed by AgileBits Inc. Then check op --version and op whoami.
Never create, read or print items yourself. Follow ~/brain/entities/commands/save-secret.md, section "If 1Password is installed".
For my shop token: I paste it into a new item "Shop" in the vault Agents (field: credential). You only write the reference op://Agents/Shop/credential.
```

## Rules
- A secret never goes into chat, a file in this repo, or a command line. References (op://...) are fine.
- If a value leaks anywhere, revoke it at the provider and make a new one.
