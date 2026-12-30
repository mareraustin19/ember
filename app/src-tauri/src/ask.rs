//! The box next to the pet: a question, the window you were looking at, and
//! the answer. Rust owns the picture and the Claude process; the page draws.

use crate::capture::{self, Shot, View};
use crate::claude::{self, Chat, Event};
use crate::geometry::{self, Rect, BAR_SPACE, PILL_ABOVE_SPACE};
use crate::{core, set_mood, show_pet_again, vault, Mood, PET_WINDOW};
use serde::Deserialize;
use serde_json::{json, Value};
use std::sync::{Mutex, MutexGuard};
use std::time::{Duration, Instant};
use tauri::{
    AppHandle, Emitter, LogicalPosition, LogicalSize, Manager, PhysicalPosition, Position, WebviewUrl, WebviewWindow,
    WebviewWindowBuilder, WindowEvent,
};

const WINDOW: &str = "ask";
/// The box in logical pixels: its width, first height, and the most it grows to.
const WIDTH: f64 = 400.0;
const FIRST_HEIGHT: f64 = 92.0;
const MAX_HEIGHT: f64 = 480.0;
/// Transparent room around the box for its shadow: the `body` padding in ask.css.
const MARGIN: f64 = 12.0;
/// Gap between the pet and the box when the box is above the pet.
const GAP: f64 = 6.0;
/// Claude counts as stuck when nothing at all came from it for this long.
const SILENCE: Duration = Duration::from_secs(120);

/// Where the box goes, from the pet window: logical pixels from its top.
/// `bottom` is the top of the hover pill, `top` the top of the pet.
#[derive(Clone, Copy, Deserialize)]
pub struct Anchor {
    top: f64,
    bottom: f64,
}

/// The box's place on the pet's display, physical pixels except `width` and `height`.
#[derive(Clone, Copy)]
struct Place {
    x: f64,
    /// The window edge next to the pet: its top, or its bottom when `above`.
    edge: f64,
    above: bool,
    scale: f64,
    work: Rect,
    width: f64,
    height: f64,
}

/// One open box. Dropping it stops Claude and forgets the picture.
struct Session {
    /// Events from an older process are ignored.
    generation: u64,
    chat: Option<Chat>,
    view: View,
    shot: Option<Shot>,
    /// Pictures arrive from a thread: only the latest one counts.
    shot_seq: u64,
    /// When something last came from Claude, while it answers.
    busy: Option<Instant>,
}

static PLACE: Mutex<Option<Place>> = Mutex::new(None);
static SESSION: Mutex<Session> =
    Mutex::new(Session { generation: 0, chat: None, view: View::None, shot: None, shot_seq: 0, busy: None });

fn lock<T>(m: &'static Mutex<T>) -> MutexGuard<'static, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}

/// Whether the box is open. Cheap, for the cursor poll.
pub fn is_open() -> bool {
    lock(&PLACE).is_some()
}

fn placement(app: &AppHandle, at: Option<Anchor>) -> Option<Place> {
    let pet = app.get_webview_window(PET_WINDOW)?;
    let (pos, size, sf) = (pet.outer_position().ok()?, pet.outer_size().ok()?, pet.scale_factor().ok()?);
    let monitor = pet.current_monitor().ok().flatten()?;
    let scale = monitor.scale_factor();
    let wa = monitor.work_area();
    let work =
        Rect { x: wa.position.x as f64, y: wa.position.y as f64, w: wa.size.width as f64, h: wa.size.height as f64 };
    let window_h = size.height as f64 / sf;
    let at = at
        .filter(|a| a.top.is_finite() && a.bottom.is_finite())
        .unwrap_or(Anchor { top: PILL_ABOVE_SPACE, bottom: window_h - BAR_SPACE + 6.0 });
    let (top, bottom) = (at.top.clamp(0.0, window_h), at.bottom.clamp(0.0, window_h));
    let width = (WIDTH + 2.0 * MARGIN).min(work.w / scale);
    let (x, edge, above) = geometry::compose_place(
        pos.x as f64 + size.width as f64 / 2.0,
        pos.y as f64 + bottom * sf - MARGIN * scale,
        pos.y as f64 + top * sf - (GAP - MARGIN) * scale,
        work,
        width * scale,
        (MAX_HEIGHT + 2.0 * MARGIN) * scale,
    );
    Some(Place { x, edge, above, scale, work, width, height: FIRST_HEIGHT })
}

/// The window's top-left corner and logical size for `p`.
fn frame(p: &Place) -> (PhysicalPosition<f64>, LogicalSize<f64>) {
    let h = ((p.height + 2.0 * MARGIN) * p.scale).min(p.work.h);
    let y = geometry::compose_top(p.edge, p.above, h, p.work);
    (PhysicalPosition::new(p.x, y), LogicalSize::new(p.width, h / p.scale))
}

/// tao on macOS converts a physical position with the window's own scale, not
/// the scale of the pet's display, so it gets a logical one there.
fn position(p: PhysicalPosition<f64>, scale: f64) -> Position {
    if cfg!(target_os = "macos") {
        LogicalPosition::new(p.x / scale, p.y / scale).into()
    } else {
        PhysicalPosition::new(p.x.round() as i32, p.y.round() as i32).into()
    }
}

fn apply(w: &WebviewWindow, p: &Place) {
    let (at, size) = frame(p);
    let _ = w.set_size(size);
    let _ = w.set_position(position(at, p.scale));
}

/// Opens the box, or brings the open one forward with a fresh picture. The
/// window in front is found first, before the box can cover or replace it.
pub fn open(app: &AppHandle, dictate: bool, at: Option<Anchor>) {
    let target = capture::front_window();
    front::remember();
    show_pet_again(app);
    let app = app.clone();
    // Off the main thread: starting Claude reads folders and starts a program.
    std::thread::spawn(move || {
        take_picture(&app, target);
        prepare(&app);
        open_window(&app, dictate, at);
    });
}

/// The keyboard shortcut: opens the box, brings it forward, or closes it when
/// you are already in it.
pub fn shortcut(app: &AppHandle) {
    match app.get_webview_window(WINDOW) {
        Some(w) if w.is_focused().unwrap_or(false) => {
            let _ = w.close();
        }
        _ => open(app, false, None),
    }
}

/// Takes the picture on a thread of its own, so the box never waits for it.
fn take_picture(app: &AppHandle, target: Option<capture::Target>) {
    let wanted = core(app).lock().settings.see_window;
    let allowed = capture::allowed();
    let seq = {
        let mut s = lock(&SESSION);
        s.shot_seq += 1;
        s.shot = None;
        s.view = match (&target, wanted) {
            (None, _) | (_, false) => View::None,
            _ if !allowed => View::Denied,
            _ => View::Pending,
        };
        if s.view != View::Pending {
            drop(s);
            let _ = app.emit_to(WINDOW, "ask-shot", ());
            return;
        }
        s.shot_seq
    };
    let Some(target) = target else { return };
    let app = app.clone();
    std::thread::spawn(move || {
        let result = capture::take(&target);
        {
            let mut s = lock(&SESSION);
            if s.shot_seq != seq {
                return;
            }
            match result {
                Ok(shot) => {
                    s.view = View::Ready { app: shot.app.clone(), thumb: shot.thumb.clone() };
                    s.shot = Some(shot);
                }
                Err(e) => {
                    log::error!("picture: {e}");
                    s.view = View::None;
                }
            }
        }
        let _ = app.emit_to(WINDOW, "ask-shot", ());
    });
}

/// Starts Claude unless it already runs, so it is ready before you press Enter.
fn prepare(app: &AppHandle) -> Option<String> {
    let mut s = lock(&SESSION);
    if s.chat.is_some() {
        return None;
    }
    s.generation += 1;
    let generation = s.generation;
    let (home, use_vault) = {
        let shared = core(app);
        let c = shared.lock();
        (c.home.clone(), c.settings.read_vault)
    };
    let Some(program) = claude::find(&home) else {
        return Some(
            "Claude Code is not installed on this computer. Get it at claude.com/claude-code, then ask again.".into(),
        );
    };
    let vault = use_vault.then(|| vault::find(&home)).flatten();
    // Without a vault: an empty folder of its own, so there is nothing to read.
    let folder = match &vault {
        Some(v) => v.clone(),
        None => match app.path().app_cache_dir().map(|d| d.join("empty")) {
            Ok(d) if std::fs::create_dir_all(&d).is_ok() => d,
            _ => return Some("Cannot make a working folder.".into()),
        },
    };
    let a = app.clone();
    match Chat::start(&program, &folder, vault.is_some(), move |e| on_event(&a, generation, e)) {
        Ok(chat) => {
            s.chat = Some(chat);
            None
        }
        Err(e) => Some(e),
    }
}

fn on_event(app: &AppHandle, generation: u64, e: Event) {
    let payload = {
        let mut s = lock(&SESSION);
        if s.generation != generation {
            return;
        }
        if s.busy.is_some() {
            s.busy = Some(Instant::now());
        }
        match e {
            Event::Text(t) => json!({"kind": "text", "text": t}),
            Event::Step(t) => json!({"kind": "step", "text": t}),
            Event::Done(result) => {
                let was_busy = s.busy.take().is_some();
                if result.is_err() {
                    // Start over next time: a sign-in or a restart may have fixed it.
                    s.chat = None;
                    s.generation += 1;
                }
                if !was_busy {
                    return;
                }
                match result {
                    Ok(t) => json!({"kind": "done", "text": t}),
                    Err(e) => json!({"kind": "error", "text": explain(app, &e)}),
                }
            }
        }
    };
    match payload["kind"].as_str() {
        Some("done") => set_mood(app, Mood::Answered),
        Some("error") => set_mood(app, Mood::Failed),
        _ => {}
    }
    let _ = app.emit_to(WINDOW, "ask-event", payload);
}

/// Ends an answer that stopped coming, for example when the network is gone.
fn watch(app: AppHandle, generation: u64) {
    std::thread::spawn(move || loop {
        std::thread::sleep(Duration::from_secs(5));
        let quiet = match &*lock(&SESSION) {
            Session { generation: g, busy: Some(at), .. } if *g == generation => at.elapsed(),
            _ => return,
        };
        if quiet >= SILENCE {
            log::warn!("no answer for {} s", quiet.as_secs());
            let e = "Claude stopped responding. Check your internet connection and ask again.";
            return on_event(&app, generation, Event::Done(Err(e.into())));
        }
    });
}

/// A setting changed: Claude keeps no access it had before, and no picture
/// stays when pictures were turned off. A question on its way is stopped too.
pub fn settings_changed(app: &AppHandle) {
    let was_busy = lock(&SESSION).busy.is_some();
    reset();
    if was_busy {
        set_mood(app, Mood::Idle);
        let _ = app.emit_to(
            WINDOW,
            "ask-event",
            json!({"kind": "error", "text": "Stopped, because you changed a setting."}),
        );
    }
    let _ = app.emit_to(WINDOW, "ask-shot", ());
}

/// An error in words that say what to do.
fn explain(app: &AppHandle, e: &str) -> String {
    if claude::signed_out(e) {
        let home = core(app).lock().home.clone();
        let program = claude::find(&home).map(|p| p.to_string_lossy().into_owned()).unwrap_or_else(|| "claude".into());
        return format!(
            "Claude Code is not signed in on this computer. Open Terminal, paste this line and press Enter, then ask again:\n\n`\"{program}\" auth login`"
        );
    }
    e.chars().take(400).collect()
}

/// Stops Claude and forgets the picture and the conversation.
fn reset() {
    let old = {
        let mut s = lock(&SESSION);
        s.generation += 1;
        s.shot_seq += 1;
        s.shot = None;
        s.view = View::None;
        s.busy = None;
        s.chat.take()
    };
    drop(old);
}

fn open_window(app: &AppHandle, dictate: bool, at: Option<Anchor>) {
    static OPENING: Mutex<()> = Mutex::new(());
    let _one_at_a_time = lock(&OPENING);
    let existing = app.get_webview_window(WINDOW);
    let place = placement(app, at).map(|mut p| {
        // An open box keeps its height.
        if let (Some(_), Some(old)) = (&existing, *lock(&PLACE)) {
            p.height = old.height;
        }
        p
    });
    *lock(&PLACE) = place;
    let options = json!({"dictate": dictate, "above": place.is_some_and(|p| p.above)});
    let w = match existing.clone() {
        Some(w) => w,
        None => match build(app, place, &options) {
            Ok(w) => w,
            Err(e) => {
                log::error!("cannot open the box: {e}");
                *lock(&PLACE) = None;
                reset();
                return;
            }
        },
    };
    if let Some(p) = &place {
        apply(&w, p);
    }
    let _ = w.show();
    // The app is an accessory app on macOS: activate it, then give the web view
    // the keyboard, so the text field gets the typing.
    let _ = w.set_focus();
    let _ = w.as_ref().set_focus();
    let _ = app.emit_to(PET_WINDOW, "compose", true);
    if existing.is_some() {
        let _ = app.emit_to(WINDOW, "ask-open", options);
    }
}

fn build(app: &AppHandle, place: Option<Place>, options: &Value) -> tauri::Result<WebviewWindow> {
    let builder = WebviewWindowBuilder::new(app, WINDOW, WebviewUrl::App("ask.html".into()))
        .title("Ask Ember")
        .resizable(false)
        .minimizable(false)
        .maximizable(false)
        .decorations(false)
        .transparent(true)
        .shadow(false)
        .always_on_top(true)
        .visible_on_all_workspaces(true)
        .skip_taskbar(true)
        .focused(true)
        .initialization_script(format!("window.__EMBER_ASK__ = {options};"));
    let builder = match place {
        Some(p) => {
            let (at, size) = frame(&p);
            builder.inner_size(size.width, size.height).position(at.x / p.scale, at.y / p.scale)
        }
        None => builder.inner_size(WIDTH + 2.0 * MARGIN, FIRST_HEIGHT + 2.0 * MARGIN).center(),
    };
    let w = builder.build()?;
    let a = app.clone();
    w.on_window_event(move |e| match e {
        // Back from another app: that app gets the keyboard back on close.
        WindowEvent::Focused(true) => front::remember(),
        WindowEvent::Destroyed => {
            *lock(&PLACE) = None;
            reset();
            set_mood(&a, Mood::Idle);
            let _ = a.emit_to(PET_WINDOW, "compose", false);
            front::restore();
        }
        _ => {}
    });
    Ok(w)
}

/// Opens the box from the pet or its pill. `place` says where they are.
#[tauri::command]
pub fn open_ask(app: AppHandle, dictate: bool, place: Option<Anchor>) {
    open(&app, dictate, place);
}

/// The picture's state, for the chip.
#[tauri::command]
pub fn ask_shot() -> View {
    lock(&SESSION).view.clone()
}

/// Leaves the picture out of the next question.
#[tauri::command]
pub fn ask_drop_shot() {
    let mut s = lock(&SESSION);
    s.shot_seq += 1;
    s.shot = None;
    s.view = View::None;
}

/// Lets macOS ask for Screen Recording, and opens the settings page for it.
#[tauri::command]
pub fn ask_allow_shots() {
    capture::request();
    #[cfg(target_os = "macos")]
    let _ = std::process::Command::new("/usr/bin/open")
        .arg("x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture")
        .status();
}

/// Sends the question, with the picture when there is one, and says whether one
/// went along. It goes once: follow-ups have it in the conversation.
#[tauri::command]
pub async fn ask_send(app: AppHandle, text: String) -> Result<bool, String> {
    let text = text.trim();
    if text.is_empty() {
        return Err("Type a question first.".into());
    }
    // Closed while the question was on its way: nothing may start for it.
    if app.get_webview_window(WINDOW).is_none() {
        return Err("The box is closed.".into());
    }
    // Twice at most: a process that waited a long time may be gone by now.
    for _ in 0..2 {
        if let Some(e) = prepare(&app) {
            return Err(e);
        }
        let mut s = lock(&SESSION);
        if s.busy.is_some() {
            return Err("Still answering.".into());
        }
        let Session { chat: Some(chat), shot, .. } = &mut *s else { continue };
        if !chat.ask(text, shot.as_ref().map(|p| p.full.as_str())) {
            s.chat = None;
            s.generation += 1;
            continue;
        }
        let sent = s.shot.take().is_some();
        // A picture that is still being taken is too late for this question.
        s.shot_seq += 1;
        s.view = View::None;
        s.busy = Some(Instant::now());
        let generation = s.generation;
        drop(s);
        set_mood(&app, Mood::Thinking);
        // Closed or stopped just now: the pet must not think forever.
        if lock(&SESSION).generation != generation {
            set_mood(&app, Mood::Idle);
        }
        watch(app, generation);
        return Ok(sent);
    }
    Err("Claude Code stops as soon as it starts. Open Terminal and run claude to see why.".into())
}

/// Stops the answer. The conversation starts over with the next question.
#[tauri::command]
pub async fn ask_stop(app: AppHandle) {
    reset();
    set_mood(&app, Mood::Idle);
    prepare(&app);
}

#[tauri::command]
pub fn ask_copy(text: String) -> Result<(), String> {
    arboard::Clipboard::new().and_then(|mut c| c.set_text(text)).map_err(|e| format!("Cannot copy: {e}"))
}

/// An app that can take over: its link for a new message, and how many
/// characters of text that link takes.
struct Handoff {
    link: &'static str,
    max: usize,
    missing: &'static str,
}

/// Both links only fill in the message. Grok Bot gives it to the primary bot.
/// https://docs.grok.com/grok-bot/deep-links
fn handoff_to(name: &str) -> Option<Handoff> {
    Some(match name {
        "claude" => Handoff {
            link: "claude://claude.ai/new?q=",
            max: 14_000,
            missing: "Cannot open the Claude app. Is it installed?",
        },
        "ziz" => Handoff {
            link: "grokbot://app/v1/prompt?text=",
            max: 1_000,
            missing: "Cannot open Grok Bot. Is it installed?",
        },
        _ => return None,
    })
}

/// Percent-encodes everything except the unreserved characters of RFC 3986.
fn url_encode(text: &str) -> String {
    text.bytes().fold(String::with_capacity(text.len()), |mut out, b| {
        if b.is_ascii_alphanumeric() || b"-._~".contains(&b) {
            out.push(b as char);
        } else {
            out.push_str(&format!("%{b:02X}"));
        }
        out
    })
}

fn handoff_url(to: &Handoff, text: &str) -> String {
    let kept: String = text.chars().take(to.max).collect();
    format!("{}{}", to.link, url_encode(&kept))
}

/// Opens `to` ("claude" or "ziz") with `text` in its message box. Nothing is
/// sent until you press Enter there.
#[tauri::command]
pub async fn ask_hand_off(app: AppHandle, to: String, text: String) -> Result<(), String> {
    let to = handoff_to(&to).ok_or("Unknown app")?;
    let program = if cfg!(target_os = "macos") { "/usr/bin/open" } else { "xdg-open" };
    let opened = std::process::Command::new(program).arg(handoff_url(&to, &text)).status();
    if !opened.is_ok_and(|s| s.success()) {
        return Err(to.missing.into());
    }
    // The other app takes the keyboard; do not give it back to the app before.
    front::forget();
    let _ = app.emit_to(PET_WINDOW, "handed-off", ());
    Ok(())
}

/// Fits the window to the box, `height` logical pixels, keeping the edge next
/// to the pet in place.
#[tauri::command]
pub fn ask_fit(window: WebviewWindow, height: f64) {
    if window.label() != WINDOW || !height.is_finite() || height <= 0.0 {
        return;
    }
    let place = lock(&PLACE).as_mut().map(|p| {
        p.height = height.min(MAX_HEIGHT);
        *p
    });
    if let Some(p) = place {
        apply(&window, &p);
    }
}

/// Starts system dictation into the focused text field.
#[tauri::command]
pub fn start_dictation(app: AppHandle, window: WebviewWindow) {
    let _ = window.set_focus();
    let _ = app.run_on_main_thread(move || crate::dictation::start(&window));
}

/// macOS: the app that had the keyboard before the box opened gets it
/// back when the window closes.
#[cfg(target_os = "macos")]
mod front {
    use objc2::rc::Retained;
    use objc2_app_kit::{NSApplicationActivationOptions, NSRunningApplication, NSWorkspace};
    use std::sync::{Mutex, MutexGuard};

    static PREVIOUS: Mutex<Option<Retained<NSRunningApplication>>> = Mutex::new(None);

    fn previous() -> MutexGuard<'static, Option<Retained<NSRunningApplication>>> {
        PREVIOUS.lock().unwrap_or_else(|e| e.into_inner())
    }

    /// Remembers the frontmost app, on open and whenever the window gets the
    /// keyboard, so a window left open while the user worked elsewhere goes back
    /// to the app they came from last. Once Ember is frontmost, the app before
    /// it still owns the menu bar, since an accessory app does not take it. Keeps
    /// the last one when neither is another app.
    pub fn remember() {
        let me = NSRunningApplication::currentApplication();
        let ws = NSWorkspace::sharedWorkspace();
        if let Some(app) =
            [ws.frontmostApplication(), ws.menuBarOwningApplication()].into_iter().flatten().find(|a| *a != me)
        {
            *previous() = Some(app);
        }
    }

    /// Forgets the app: the window opened another one.
    pub fn forget() {
        previous().take();
    }

    /// Activates the remembered app, only while Ember is still the active app:
    /// a click into another app closes the window too, and that app keeps the keyboard.
    pub fn restore() {
        let Some(app) = previous().take() else { return };
        if NSRunningApplication::currentApplication().isActive() {
            app.activateWithOptions(NSApplicationActivationOptions::empty());
        }
    }
}

/// Only for running the app on Linux during development.
#[cfg(not(target_os = "macos"))]
mod front {
    pub fn remember() {}
    pub fn forget() {}
    pub fn restore() {}
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn handoff_links() {
        let claude = handoff_to("claude").unwrap();
        assert_eq!(handoff_url(&claude, "Save \u{e9} & go"), "claude://claude.ai/new?q=Save%20%C3%A9%20%26%20go");
        let ziz = handoff_to("ziz").unwrap();
        assert_eq!(handoff_url(&ziz, "Text Sam?"), "grokbot://app/v1/prompt?text=Text%20Sam%3F");
        assert_eq!(handoff_url(&ziz, &"a".repeat(5_000)).len(), ziz.link.len() + 1_000);
        assert!(handoff_to("other").is_none());
    }
}
