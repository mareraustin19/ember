//! Starts macOS Dictation in the focused text field. It is part of the system and free.

use tauri::WebviewWindow;

/// Starts dictation into `window`. Main thread only.
#[cfg(target_os = "macos")]
pub fn start(_window: &WebviewWindow) {
    use objc2::{sel, MainThreadMarker};
    use objc2_app_kit::NSApplication;
    let Some(mtm) = MainThreadMarker::new() else { return };
    // What Edit > Start Dictation does: send `startDictation:` to the first
    // responder, the web view with the focused text field. When Dictation is off,
    // macOS asks the user to turn it on.
    let app = NSApplication::sharedApplication(mtm);
    // SAFETY: a standard AppKit action with no sender and no target, on the main thread.
    let handled = unsafe { app.sendAction_to_from(sel!(startDictation:), None, None) };
    if !handled {
        log::error!("dictation did not start");
    }
}

#[cfg(not(target_os = "macos"))]
pub fn start(_window: &WebviewWindow) {}
