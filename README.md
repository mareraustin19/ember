# Ember

A small phoenix that sits on your Mac's screen and answers questions about whatever you are looking at.

Press **Control + Option + Space**, or click the pet. A box opens with a small picture of the window you were in. Type or dictate a question and press Enter; the answer appears next to the pet. Ask follow-ups for as long as the box is open. **Esc** closes it.

## What it can and cannot do

- It answers general questions, searches the web, and reads your Obsidian vault. It finds the vault by itself.
- It cannot change, send or delete anything. It cannot read files outside the vault, or hidden files inside it, where Obsidian plugins keep their keys. Every build tests these limits against the real Claude Code.
- One risk remains: it can both read your notes and search the web, so a web page with hidden instructions could try to get words from your notes into a search. Turn **Read my notes** off if that matters for what you keep there.
- The picture of your window goes to Claude only when you press Enter. The x next to it leaves it out. The files are deleted from your Mac straight away.
- **Hand to Claude** opens a new chat in the Claude app with the conversation filled in, for anything that needs doing. Nothing is sent until you press Enter there.

## Install

1. Install [Claude Code](https://claude.com/claude-code) and sign in once. Ember uses your Claude plan.
2. Download `Ember.zip` from this repository's Releases page, open it, and drag Ember into Applications.
3. Open Ember. macOS blocks it the first time, because the app has no paid Apple certificate. Go to System Settings > Privacy & Security and choose **Open Anyway**.
4. Ask something, choose **Allow** in the box, turn on Ember under Screen Recording, and reopen Ember.

macOS may ask for Screen Recording again after you install a new version.

## Settings

Right-click the pet: turn the window picture or your notes off, change the pet or its size, start it at login, or quit. To change the shortcut, edit `shortcut` in `~/Library/Application Support/com.mareraustin19.ember/settings.json` and reopen Ember.

If something goes wrong, look in `~/Library/Logs/com.mareraustin19.ember`. Errors go there, never your questions or answers.

## Where things are

| Path | What it is |
|---|---|
| `app/src/ask.*` | The question box: page, style and behaviour |
| `app/src/main.js` | The pet: animation, dragging, clicks |
| `app/src-tauri/src/claude.rs` | Talks to Claude Code, and the limits on what it may do |
| `app/src-tauri/src/capture.rs` | The picture of the window |
| `app/src-tauri/src/ask.rs` | Ties the box, the picture and Claude together |
| `tools/make_ember.py` | Draws the phoenix and the icons |

Tests: `node --test tests/*.mjs` and `cargo test` in `app/src-tauri`. For the privacy limits, start `tests/fake_api.py` and run the last test step in `.github/workflows/build.yml`.

Build it on a Mac with Rust and Node: `cd app && npm ci && npx tauri build --bundles app`.

## Credits

Built on [Deskchap](https://github.com/lukamaga/deskchap) by Lukash Magalinski, under the [MIT License](LICENSE). The pets Tama, Pip, Puff, Byte and Smoky are his too, under CC BY 4.0 (see each folder in `pets/`). Ember is new.
