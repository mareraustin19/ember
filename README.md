# Ember

A small animated pet that sits on your Mac's screen and answers questions about whatever you are looking at.

Press **Control + Option + Space**, or click the pet. A box opens with a small picture of the window you were in. Type or dictate a question and press Enter; the answer appears next to the pet. Ask follow-ups for as long as the box is open. **Esc** closes it.

## What it can and cannot do

- It answers general questions, searches the web, and reads your Obsidian vault. It finds the vault by itself.
- It cannot change, send or delete anything. It cannot read files outside the vault, or hidden files inside it, where Obsidian plugins keep their keys. Every build tests these limits against the real Claude Code.
- One risk remains: it can both read your notes and search the web, so a web page with hidden instructions could try to get words from your notes into a search. Turn **Read my notes** off if that matters for what you keep there.
- The picture of your window goes to Claude only when you press Enter. The x next to it leaves it out. The files are deleted from your Mac straight away.
- For anything that needs doing, type it and choose **Hand to Ziz** (or press Command + Return) or **Hand to Claude**. That opens Grok Bot or the Claude app with your request and the last answer filled in. Nothing is sent until you send it there.
- A message for Ziz goes to your primary bot in Grok Bot, and holds 1,000 characters. A longer answer is cut short; your request never is.

## The pets

Right-click and choose **Pet**. Ziz the phoenix is the default. Scraps the Tasmanian devil, Hoot the great horned owl and Austin, from the pixel version of him on his website, have the same tricks: an entrance, listening, thinking, a cheer when the answer arrives, naps after four quiet minutes, and something to do in between. With Reduce Motion on, they all keep still.

## Install

1. Install [Claude Code](https://claude.com/claude-code) and sign in once. Ember uses your Claude plan.
2. Download `Ember.zip` from this repository's Releases page, open it, and drag Ember into Applications.
3. Open Ember. macOS blocks it the first time, because the app has no paid Apple certificate. Go to System Settings > Privacy & Security and choose **Open Anyway**.
4. Ask something, choose **Allow** in the box, turn on Ember under Screen Recording, and reopen Ember.

To update, right-click the pet and choose **Check for updates**. Ember downloads the newest version from this repository, checks it, swaps it in and restarts. macOS may ask for Screen Recording again after an update. If it says Ember is on but the picture is missing, remove Ember from that list with the minus button and allow it again.

## Settings

Right-click the pet: turn the window picture or your notes off, change the pet or its size, start it at login, check for updates, or quit. To change the shortcut, edit `shortcut` in `~/Library/Application Support/com.mareraustin19.ember/settings.json` and reopen Ember.

If something goes wrong, look in `~/Library/Logs/com.mareraustin19.ember`. Errors go there, never your questions or answers.

## Where things are

| Path | What it is |
|---|---|
| `app/src/ask.*` | The question box: page, style and behaviour |
| `app/src/main.js` | The pet: animation, dragging, clicks |
| `app/src-tauri/src/claude.rs` | Talks to Claude Code, and the limits on what it may do |
| `app/src-tauri/src/capture.rs` | The picture of the window |
| `app/src-tauri/src/ask.rs` | Ties the box, the picture and Claude together |
| `app/src-tauri/src/update.rs` | Downloads and installs a new version when you ask |
| `tools/make_ziz.py`, `make_scraps.py`, `make_hoot.py`, `make_austin.py`, `make_tray.py` | Draw the pets, and the app and menu bar icons |
| `tools/pixels.py` | The pixel-art kit they share |

A pet is a folder with `pet.json` and a sprite sheet in the Codex pet format. `extraRows` names rows after the standard eleven: `rise`, `sleep`, `preen`, `special`, `deliver` and, for a third pastime, `snack`. Your own pets go in `~/.ember/pets`.

Tests: `node --test tests/*.mjs` and `cargo test` in `app/src-tauri`. For the privacy limits, start `tests/fake_api.py` and run the last test step in `.github/workflows/build.yml`.

Build it on a Mac with Rust and Node: `cd app && npm ci && npx tauri build --bundles app`.

## Credits

Built on [Deskchap](https://github.com/lukamaga/deskchap) by Lukash Magalinski, under the [MIT License](LICENSE). The pets are new.
