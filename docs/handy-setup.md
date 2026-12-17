# Talk instead of type: Handy setup

Handy turns speech into text in any app. It is free, open source (MIT) and runs fully on
your Mac: nothing you say leaves the computer, and it works offline. Talking to your lane
agents is faster than typing and gives them more context.

Source: https://github.com/cjpais/Handy (official releases only).

## 1. Install (5 minutes)

1. Download the newest `Handy_<version>_aarch64.dmg` (Apple silicon Mac) from
   https://github.com/cjpais/Handy/releases, open it, drag Handy into Applications.
2. Open Handy. Allow Microphone and Accessibility when macOS asks (Accessibility lets it
   paste the text where your cursor is).
3. Speech model: pick the recommended **Parakeet Unified English 0.6B** (697 MB). Fast,
   words appear as you talk. Qwen3-ASR 1.7B is a bit more accurate but slower.

## 2. Settings that work well

General
- Transcribe Shortcut: **fn** (hold to talk, let go to paste). If your Mac will not take fn
  alone, use fn + Down arrow.
- Shortcut Behavior: Auto. Cancel Shortcut: Escape.
- Preferred Languages: English.
- Microphone: your Mac's built-in microphone. Output Device: your Mac's speakers.
- Mute While Recording: on. Audio Feedback: on, volume about 20%.

Advanced, App
- Start Hidden: off. Launch on Startup: on. Show Tray Icon: on.
- Overlay: **Minimal** (a small pill; Live shows the words as you speak, which some find
  distracting). Position: Bottom.
- Unload Model: after 5 minutes (frees memory when idle; set Never if the first word after
  a break feels slow).
- Experimental Features: off.

Advanced, Output
- Paste Method: Clipboard (Cmd+V). Clipboard Handling: Don't Modify Clipboard.
- Auto Submit: **off**. On, it presses Enter after pasting, which sends half-finished
  messages.

Advanced, Transcription
- Voice Activity Detection: on. Long Audio Chunking: on. Remove Filler Words: on.
- Append Trailing Space: **on** (otherwise two dictations glue together: "goodSo").
- Custom Words: see section 3.

Advanced, History
- History Limit: 100000 (keeps every dictation as text; if it pastes in the wrong place,
  copy it from History).
- Auto-Delete Recordings: After 2 weeks (keeps the text, drops old audio).

## 3. Custom words

Custom Words teach Handy names and jargon it would otherwise misspell. Start with these,
then let your Brain lane agent add your own (step below).

AI and this brain:
Claude, Claude Code, Codex, Anthropic, OpenAI, GitHub, Handy, Parakeet, lane, Obsidian.

Then ask your Brain lane agent:

```text
Read my lanes, my apps' code and my notes. List the names, brands, suppliers, product
lines, tools and trade terms I use that a speech model would misspell. Show me the list.
When I say yes, quit Handy, add them to "custom_words" in
~/Library/Application Support/com.pais.handy/settings_store.json (keep the file valid
JSON, keep a backup copy next to it), and reopen Handy.
```

Handy has no command line, but its settings are that one JSON file, so an agent can change
any setting the same way: quit Handy, edit, reopen. Check the setting stuck after reopening.

## 4. Habits

- Click where the text should go, hold fn, talk, let go.
- Wrong place? It is in History with the audio.
- Offline works. Updates and model downloads need internet.
- Backups: your dictations live in ~/Library/Application Support/com.pais.handy/. Include
  that folder in whatever backup you run.
