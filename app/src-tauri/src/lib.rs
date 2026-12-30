//! Ember: a desktop pet you can ask. Built on Deskchap by Lukash Magalinski (MIT).
//!
//! Threads: the slow poll (pets and reduced motion, 15 s) and the cursor poll
//! (40 ms near the pet, else 100 ms). They share `Core` behind one mutex.
//! Rule: never call a Tauri window or menu API while holding that mutex, because
//! those calls may wait for the main thread, which may be waiting for the mutex.

mod ask;
mod capture;
mod claude;
mod cursor;
mod dictation;
mod geometry;
mod menu;
mod pets;
mod settings;
mod vault;

use geometry::{Rect, BAR_SPACE, BUBBLE_SPACE};
use serde::Serialize;
use serde_json::{json, Value};
use settings::Settings;
use std::path::PathBuf;
use std::sync::{Arc, Mutex, MutexGuard};
use std::time::{Duration, Instant};
use tauri::tray::TrayIconBuilder;
use tauri::{
    AppHandle, Emitter, LogicalSize, Manager, PhysicalPosition, WebviewUrl, WebviewWindow, WebviewWindowBuilder,
    WindowEvent,
};
use tauri_plugin_autostart::ManagerExt;
use tauri_plugin_global_shortcut::{GlobalShortcutExt, ShortcutState};

const PET_WINDOW: &str = "pet";
const SIZE_WINDOW: &str = "size";
const TRAY_ID: &str = "ember";

/// What the pet is doing. It is quiet unless you ask it something.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Mood {
    Idle,
    Thinking,
    Answered,
    Failed,
}

/// What the page draws. The names are rows of the sprite sheet.
#[derive(Clone, Debug, Default, PartialEq, Serialize)]
struct PetState {
    state: &'static str,
    /// Changes with every new state, so the same one twice plays again.
    token: u64,
    bubble: Option<String>,
}

/// Shared app state.
struct Core {
    home: PathBuf,
    settings: Settings,
    settings_path: PathBuf,
    pet_roots: Vec<(PathBuf, &'static str)>,
    pets: Vec<pets::PetInfo>,
    pet_errors: Vec<String>,
    pet: Option<pets::PetInfo>,
    pet_state: PetState,
    hidden: bool,
    hit_rects: Vec<Rect>,
    moves: geometry::MoveTracker,
    reduced_motion: bool,
    /// Set when the window moved or changed scale, so the cursor poll reads its
    /// position again.
    window_moved: bool,
    /// The work area as the pet window sees it, last sent to the page.
    edges: Option<geometry::Edges>,
    /// The shortcut could not be taken, another app has it.
    shortcut_taken: bool,
}

impl Core {
    fn visible(&self) -> bool {
        !self.hidden && self.pet.is_some()
    }

    fn menu_model(&self) -> menu::MenuModel {
        menu::MenuModel {
            pets: self.pets.iter().map(|p| (p.id.clone(), p.display_name.clone())).collect(),
            pet: self.pet.as_ref().map(|p| p.id.clone()),
            size: self.settings.size,
            launch_at_login: self.settings.launch_at_login,
            hidden: self.hidden,
            shortcut: (!self.shortcut_taken).then(|| self.settings.shortcut.clone()),
            see_window: self.settings.see_window,
            read_vault: self.settings.read_vault,
            vault: vault::find(&self.home).map(|v| vault::name(&v)),
        }
    }
}

#[derive(Clone)]
struct Shared(Arc<Mutex<Core>>);

impl Shared {
    fn lock(&self) -> MutexGuard<'_, Core> {
        self.0.lock().unwrap_or_else(|e| e.into_inner())
    }
}

fn core(app: &AppHandle) -> Shared {
    app.state::<Shared>().inner().clone()
}

/// Shows what the pet is doing.
fn set_mood(app: &AppHandle, mood: Mood) {
    let st = {
        let shared = core(app);
        let mut c = shared.lock();
        let (state, bubble) = match mood {
            Mood::Idle => ("idle", None),
            Mood::Thinking => ("running", None),
            Mood::Answered => ("review", None),
            Mood::Failed => ("failed", None),
        };
        c.pet_state = PetState { state, token: c.pet_state.token + 1, bubble };
        c.pet_state.clone()
    };
    let _ = app.emit("pet-state", st);
}

/// Applies the show rule and rebuilds the tray menu. The menu toggles a check
/// mark itself when it is clicked, so rebuilding also puts the marks right.
fn refresh(app: &AppHandle) {
    let a = app.clone();
    let _ = app.run_on_main_thread(move || {
        let (want, model) = {
            let shared = core(&a);
            let c = shared.lock();
            (c.visible(), c.menu_model())
        };
        if let Some(w) = a.get_webview_window(PET_WINDOW) {
            if want {
                let _ = w.show();
                // Windows gives a shown top-level window a taskbar button again.
                #[cfg(windows)]
                let _ = w.set_skip_taskbar(true);
            } else {
                let _ = w.hide();
            }
            // The page stops its animation while the window is hidden.
            let _ = a.emit_to(PET_WINDOW, "pet-visible", want);
        }
        if let (Some(tray), Ok(menu)) = (a.tray_by_id(TRAY_ID), menu::build(&a, &model)) {
            let _ = tray.set_menu(Some(menu));
        }
    });
}

/// Finds pets again and switches the pet when the selection changed.
fn rescan_pets(app: &AppHandle) {
    let shared = core(app);
    let roots = shared.lock().pet_roots.clone();
    let (mut found, errors) = pets::discover(&roots);
    pets::add_builtin(&mut found);
    let changed = {
        let mut c = shared.lock();
        if errors != c.pet_errors {
            for e in &errors {
                eprintln!("ember: skipping pet {e}");
            }
            c.pet_errors = errors;
        }
        c.pets = found;
        let selected = pets::select(&c.pets, &c.settings.pet).cloned();
        let changed = selected != c.pet;
        c.pet = selected;
        changed
    };
    if changed {
        let _ = app.emit("pet-changed", ());
    }
}

/// Changes settings, saves them and applies what changed.
fn update_settings(app: &AppHandle, f: impl FnOnce(&mut Settings)) {
    let shared = core(app);
    let (before, after) = {
        let mut c = shared.lock();
        let before = c.settings.clone();
        f(&mut c.settings);
        (before, c.settings.clone())
    };
    if before == after {
        return;
    }
    save_settings(&shared);
    if before.pet != after.pet {
        let changed = {
            let mut c = shared.lock();
            let selected = pets::select(&c.pets, &c.settings.pet).cloned();
            let changed = selected != c.pet;
            c.pet = selected;
            changed
        };
        if changed {
            let _ = app.emit("pet-changed", ());
        }
    }
    if before.size != after.size {
        resize_window(app, before.size, after.size);
        // Only the size: the frontend rescales without loading the sprite sheet again.
        let _ = app.emit("size-changed", after.size);
    }
    refresh(app);
}

/// Saves the current settings. One save at a time, and each writes the latest
/// values, so two threads saving together cannot leave the older ones on disk.
fn save_settings(shared: &Shared) {
    static SAVING: Mutex<()> = Mutex::new(());
    let _one_at_a_time = SAVING.lock().unwrap_or_else(|e| e.into_inner());
    let (path, latest) = {
        let c = shared.lock();
        (c.settings_path.clone(), c.settings.clone())
    };
    if let Err(e) = settings::save(&path, &latest) {
        eprintln!("ember: cannot save settings: {e}");
    }
}

/// Resizes the window and keeps the pet centre where it was.
fn resize_window(app: &AppHandle, old: u32, new: u32) {
    let Some(w) = app.get_webview_window(PET_WINDOW) else { return };
    let (Ok(sf), Ok(pos)) = (w.scale_factor(), w.outer_position()) else { return };
    let (ox, oy) = geometry::center_offset(old);
    let (cx, cy) = (pos.x as f64 + ox * sf, pos.y as f64 + oy * sf);
    let (nw, nh) = geometry::window_size(new);
    let (nx, ny) = geometry::center_offset(new);
    core(app).lock().moves.programmatic(Instant::now());
    let _ = w.set_size(LogicalSize::new(nw, nh));
    let _ = w.set_position(PhysicalPosition::new((cx - nx * sf).round() as i32, (cy - ny * sf).round() as i32));
}

/// Restores the saved position, or the bottom-right corner when it is off every display.
fn place_window(app: &AppHandle) {
    let Some(w) = app.get_webview_window(PET_WINDOW) else { return };
    let monitors = app.available_monitors().unwrap_or_default();
    let Some(primary) = app.primary_monitor().ok().flatten().or_else(|| monitors.first().cloned()) else { return };
    let rect = |p: &PhysicalPosition<i32>, s: &tauri::PhysicalSize<u32>| Rect {
        x: p.x as f64,
        y: p.y as f64,
        w: s.width as f64,
        h: s.height as f64,
    };
    let rects: Vec<Rect> = monitors.iter().map(|m| rect(m.position(), m.size())).collect();
    let work = rect(&primary.work_area().position, &primary.work_area().size);
    let (size, saved) = {
        let shared = core(app);
        let c = shared.lock();
        (c.settings.size, c.settings.position.map(|p| (p.x as f64, p.y as f64)))
    };
    let (cx, cy) = geometry::restore_center(saved, &rects, work, size, primary.scale_factor());
    let monitor = monitors.iter().zip(&rects).find(|(_, r)| r.contains(cx, cy)).map_or(&primary, |(m, _)| m);
    let scale = monitor.scale_factor();
    let (cx, cy) =
        geometry::lift_into((cx, cy), rect(&monitor.work_area().position, &monitor.work_area().size), size, scale);
    let (ox, oy) = geometry::center_offset(size);
    core(app).lock().moves.programmatic(Instant::now());
    let _ = w.set_position(PhysicalPosition::new((cx - ox * scale).round() as i32, (cy - oy * scale).round() as i32));
}

fn save_position(app: &AppHandle) {
    let Some(w) = app.get_webview_window(PET_WINDOW) else { return };
    let (Ok(sf), Ok(pos)) = (w.scale_factor(), w.outer_position()) else { return };
    let size = core(app).lock().settings.size;
    let (ox, oy) = geometry::center_offset(size);
    let p =
        settings::Position { x: (pos.x as f64 + ox * sf).round() as i32, y: (pos.y as f64 + oy * sf).round() as i32 };
    update_settings(app, |s| s.position = Some(p));
}

fn toggle_login(app: &AppHandle) {
    let enable = !core(app).lock().settings.launch_at_login;
    let auto = app.autolaunch();
    let result = if enable { auto.enable() } else { auto.disable() };
    match result {
        Ok(()) => update_settings(app, |s| s.launch_at_login = enable),
        Err(e) => eprintln!("ember: launch at login: {e}"),
    }
}

fn on_menu(app: &AppHandle, id: &str) {
    use menu::Action;
    match menu::parse_id(id) {
        Some(Action::Ask) => ask::open(app, false, None),
        Some(Action::Pet(id)) => update_settings(app, |s| s.pet = id),
        Some(Action::Size(n)) => {
            update_settings(app, |s| s.size = n.clamp(settings::MIN_SIZE, settings::MAX_SIZE));
        }
        Some(Action::CustomSize) => {
            // Built off the main thread: creating a window inside a menu handler can
            // deadlock on Windows.
            let a = app.clone();
            std::thread::spawn(move || open_size_window(&a));
        }
        Some(Action::ToggleWindow) => update_settings(app, |s| s.see_window = !s.see_window),
        Some(Action::ToggleVault) => update_settings(app, |s| s.read_vault = !s.read_vault),
        Some(Action::ToggleLogin) => toggle_login(app),
        Some(Action::Hide) => core(app).lock().hidden = true,
        Some(Action::Show) => core(app).lock().hidden = false,
        Some(Action::Quit) => app.exit(0),
        None => return,
    }
    refresh(app);
}

/// Looks for new pets and the system's reduced motion setting.
fn slow_loop(app: AppHandle) {
    loop {
        std::thread::sleep(Duration::from_secs(15));
        rescan_pets(&app);
        let reduced = system_reduced_motion();
        let changed = std::mem::replace(&mut core(&app).lock().reduced_motion, reduced) != reduced;
        if changed {
            let _ = app.emit("reduced-motion", reduced);
        }
    }
}

/// macOS keeps "Reduce motion" in the universal access defaults. The webview's
/// `prefers-reduced-motion` usually reflects it too; this is a second source.
fn system_reduced_motion() -> bool {
    #[cfg(target_os = "macos")]
    {
        std::process::Command::new("defaults")
            .args(["read", "com.apple.universalaccess", "reduceMotion"])
            .output()
            .map(|o| String::from_utf8_lossy(&o.stdout).trim() == "1")
            .unwrap_or(false)
    }
    #[cfg(not(target_os = "macos"))]
    {
        false
    }
}

/// Click-through, look-direction cursor data and the end of drags. Polls fast
/// near the pet, during a drag and while the box is open, else slowly
/// (`cursor.rs`). A poll calls the main thread only when something changed.
/// `w` is the pet window, passed in once: looking a window up clones an event
/// loop proxy, which on macOS adds a source to the main run loop.
fn cursor_loop(app: AppHandle, w: WebviewWindow) {
    let mut ignoring: Option<bool> = None;
    let mut last_cursor_emit = Instant::now();
    let mut last_cursor = (f64::NAN, f64::NAN);
    // The cursor over the hit rects, for the bar under the pet.
    let mut last_hover: Option<(f64, f64)> = None;
    // Window position and scale, and when they were read. Read again after the
    // window moved or changed scale, and every 2 s.
    let mut geom: Option<(PhysicalPosition<i32>, f64, Instant)> = None;
    // Where the work-area edges were last worked out for, so the hover pill
    // stays on screen. Not during a drag: the pill is hidden then.
    let mut edges_at: Option<(PhysicalPosition<i32>, f64)> = None;
    let mut wait = cursor::SLOW;
    loop {
        std::thread::sleep(wait);
        wait = cursor::SLOW;
        let now = Instant::now();
        let (visible, rects, look, dragging, drag_ended, moved, size) = {
            let shared = core(&app);
            let mut c = shared.lock();
            let ended = c.moves.take_ended(now);
            // Look directions only matter while the pet is idle.
            let look = c.pet.as_ref().is_some_and(|p| p.version == 2) && c.pet_state.state == "idle";
            let moved = std::mem::take(&mut c.window_moved);
            (c.visible(), c.hit_rects.clone(), look, c.moves.dragging(now), ended, moved, c.settings.size)
        };
        if drag_ended {
            let _ = app.emit("drag-end", ());
            save_position(&app);
            // Where it was dropped: read the position again now.
            geom = None;
        }
        if !visible {
            ignoring = None;
            geom = None;
            edges_at = None;
            if last_hover.take().is_some() {
                let _ = app.emit_to(PET_WINDOW, "hover", Value::Null);
            }
            continue;
        }
        if moved || geom.is_none_or(|(_, _, at)| now.duration_since(at) >= Duration::from_secs(2)) {
            let (Ok(pos), Ok(sf)) = (w.outer_position(), w.scale_factor()) else { continue };
            geom = Some((pos, sf, now));
        }
        let Some((pos, sf, _)) = geom else { continue };
        if !dragging && edges_at != Some((pos, sf)) {
            edges_at = Some((pos, sf));
            if let Ok(Some(m)) = w.current_monitor() {
                let (wp, ws) = (m.work_area().position, m.work_area().size);
                let work = Rect { x: wp.x as f64, y: wp.y as f64, w: ws.width as f64, h: ws.height as f64 };
                let e = geometry::edges((pos.x as f64, pos.y as f64), sf, work);
                let changed = core(&app).lock().edges.replace(e) != Some(e);
                if changed {
                    let _ = app.emit_to(PET_WINDOW, "edges", e);
                }
            }
        }
        let Some((cx, cy)) = cursor::logical(&app, sf) else { continue };
        // Window-relative logical pixels, like the hit rects.
        let x = cx - pos.x as f64 / sf;
        let y = cy - pos.y as f64 / sf;
        if dragging || ask::is_open() || cursor::near(x, y, geometry::window_size(size)) {
            wait = cursor::FAST;
        }
        let over = geometry::hit(&rects, x, y);
        // Never switch to click-through in the middle of a drag.
        let inside = dragging || over;
        if ignoring != Some(!inside) {
            let _ = w.set_ignore_cursor_events(!inside);
            ignoring = Some(!inside);
        }
        // The webview may not see the mouse in a window that is not focused, so
        // the bar follows the cursor from here.
        let hover = (over && !dragging).then_some((x, y));
        if hover != last_hover {
            last_hover = hover;
            let _ = app.emit_to(PET_WINDOW, "hover", hover.map(|(x, y)| json!({"x": x, "y": y})));
        }
        if look && now.duration_since(last_cursor_emit) >= Duration::from_millis(100) && (x, y) != last_cursor {
            last_cursor_emit = now;
            last_cursor = (x, y);
            let _ = app.emit("cursor", json!({"x": x, "y": y}));
        }
    }
}

#[tauri::command]
async fn get_pet(app: AppHandle) -> Result<Value, String> {
    let (pet, size) = {
        let shared = core(&app);
        let c = shared.lock();
        (c.pet.clone(), c.settings.size)
    };
    let Some(pet) = pet else { return Ok(Value::Null) };
    let atlas = pets::atlas_data_url(&pet)?;
    Ok(json!({"pet": pet, "atlas": atlas, "size": size, "bubbleSpace": BUBBLE_SPACE, "barSpace": BAR_SPACE}))
}

#[tauri::command]
fn get_state(app: AppHandle) -> Value {
    let shared = core(&app);
    let c = shared.lock();
    json!({"pet": c.pet_state, "reducedMotion": c.reduced_motion, "visible": c.visible(), "edges": c.edges})
}

#[tauri::command]
fn set_hit_rects(app: AppHandle, rects: Vec<Rect>) {
    core(&app).lock().hit_rects = rects.into_iter().take(8).collect();
}

/// Shows the "Pet size" window with the slider, or brings it to the front.
fn open_size_window(app: &AppHandle) {
    if let Some(w) = app.get_webview_window(SIZE_WINDOW) {
        let _ = w.show();
        let _ = w.set_focus();
        return;
    }
    let built = WebviewWindowBuilder::new(app, SIZE_WINDOW, WebviewUrl::App("size.html".into()))
        .title("Pet size")
        .inner_size(440.0, 96.0)
        .resizable(false)
        .minimizable(false)
        .maximizable(false)
        .always_on_top(true)
        .center()
        .focused(true)
        .build();
    match built {
        Ok(w) => {
            let _ = w.set_focus();
        }
        Err(e) => eprintln!("ember: cannot open the size window: {e}"),
    }
}

#[tauri::command]
fn get_size(app: AppHandle) -> Value {
    let size = core(&app).lock().settings.size;
    json!({"size": size, "min": settings::MIN_SIZE, "max": settings::MAX_SIZE, "default": settings::DEFAULT_SIZE})
}

#[tauri::command]
fn set_size(app: AppHandle, size: u32) {
    update_settings(&app, |s| s.size = size.clamp(settings::MIN_SIZE, settings::MAX_SIZE));
}

#[tauri::command]
async fn show_menu(app: AppHandle, window: tauri::Window) -> Result<(), String> {
    let model = core(&app).lock().menu_model();
    let m = menu::build(&app, &model).map_err(|e| e.to_string())?;
    window.popup_menu(&m).map_err(|e| e.to_string())
}

fn setup(app: &mut tauri::App) -> Result<(), Box<dyn std::error::Error>> {
    #[cfg(target_os = "macos")]
    app.set_activation_policy(tauri::ActivationPolicy::Accessory);

    let handle = app.handle().clone();
    let home = app.path().home_dir()?;
    let settings_path = app.path().app_config_dir()?.join("settings.json");
    let mut loaded = settings::load(&settings_path);
    // The system is the truth for "launch at login".
    if let Ok(enabled) = app.autolaunch().is_enabled() {
        loaded.launch_at_login = enabled;
    }
    let mut pet_roots = vec![(home.join(".ember/pets"), "ember"), (home.join(".codex/pets"), "codex")];
    if let Ok(res) = app.path().resource_dir() {
        pet_roots.push((res.join("pets"), "bundled"));
    }
    let size = loaded.size;
    let shortcut = loaded.shortcut.clone();
    app.manage(Shared(Arc::new(Mutex::new(Core {
        home,
        settings: loaded,
        settings_path,
        pet_roots,
        pets: Vec::new(),
        pet_errors: Vec::new(),
        pet: None,
        pet_state: PetState { state: "idle", ..Default::default() },
        hidden: false,
        hit_rects: Vec::new(),
        moves: Default::default(),
        reduced_motion: system_reduced_motion(),
        window_moved: true,
        edges: None,
        shortcut_taken: false,
    }))));
    rescan_pets(&handle);

    let (w, h) = geometry::window_size(size);
    let win = WebviewWindowBuilder::new(app, PET_WINDOW, WebviewUrl::App("index.html".into()))
        .title("Ember")
        .inner_size(w, h)
        .resizable(false)
        .decorations(false)
        .transparent(true)
        .shadow(false)
        .always_on_top(true)
        .visible_on_all_workspaces(true)
        .skip_taskbar(true)
        .focused(false)
        .focusable(false)
        .accept_first_mouse(true)
        .visible(false)
        .build()?;
    let moved_app = handle.clone();
    win.on_window_event(move |e| match e {
        WindowEvent::Moved(p) => {
            let dir = {
                let shared = core(&moved_app);
                let mut c = shared.lock();
                c.window_moved = true;
                c.moves.on_moved(p.x, Instant::now())
            };
            if let Some(dir) = dir {
                let _ = moved_app.emit("drag-move", dir);
            }
        }
        WindowEvent::Resized(_) | WindowEvent::ScaleFactorChanged { .. } => core(&moved_app).lock().window_moved = true,
        _ => {}
    });
    place_window(&handle);

    let model = core(&handle).lock().menu_model();
    let tray_menu = menu::build(&handle, &model)?;
    let mut tray = TrayIconBuilder::with_id(TRAY_ID).menu(&tray_menu).show_menu_on_left_click(true).tooltip("Ember");
    #[cfg(target_os = "macos")]
    {
        tray = tray
            .icon(tauri::image::Image::from_bytes(include_bytes!("../icons/tray-template.png"))?)
            .icon_as_template(true);
    }
    #[cfg(not(target_os = "macos"))]
    if let Some(icon) = app.default_window_icon() {
        tray = tray.icon(icon.clone());
    }
    tray.build(app)?;

    if let Err(e) = handle.global_shortcut().register(shortcut.as_str()) {
        eprintln!("ember: shortcut {shortcut}: {e}");
        core(&handle).lock().shortcut_taken = true;
    }
    refresh(&handle);

    let a = handle.clone();
    std::thread::spawn(move || slow_loop(a));
    std::thread::spawn(move || cursor_loop(handle, win));
    Ok(())
}

/// Shows a hidden pet. Can run before setup has created the shared state.
fn show_pet_again(app: &AppHandle) {
    if let Some(shared) = app.try_state::<Shared>() {
        let was_hidden = std::mem::take(&mut shared.inner().lock().hidden);
        if was_hidden {
            refresh(app);
        }
    }
}

pub fn run() {
    tauri::Builder::default()
        // A second launch shows the pet again.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| show_pet_again(app)))
        .plugin(tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, None))
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, _, event| {
                    if event.state() == ShortcutState::Pressed {
                        ask::shortcut(app);
                    }
                })
                .build(),
        )
        .on_menu_event(|app, event| on_menu(app, event.id().as_ref()))
        .invoke_handler(tauri::generate_handler![
            get_pet,
            get_state,
            set_hit_rects,
            show_menu,
            get_size,
            set_size,
            ask::open_ask,
            ask::ask_shot,
            ask::ask_drop_shot,
            ask::ask_allow_shots,
            ask::ask_send,
            ask::ask_stop,
            ask::ask_copy,
            ask::ask_hand_off,
            ask::ask_fit,
            ask::start_dictation
        ])
        .setup(setup)
        .build(tauri::generate_context!())
        .expect("error while building Ember")
        .run(|app, event| {
            // macOS: opening Ember again from Spotlight, Finder or Launchpad while it
            // runs sends a reopen event, not a second launch. It shows the pet too.
            #[cfg(target_os = "macos")]
            if let tauri::RunEvent::Reopen { .. } = event {
                show_pet_again(app);
            }
            #[cfg(not(target_os = "macos"))]
            let _ = (app, event);
        });
}
