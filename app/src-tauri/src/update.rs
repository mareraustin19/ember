//! "Check for updates": fetches the app from this repository's release and
//! swaps it in. It runs only when you choose it in the menu.
//!
//! Trust comes from HTTPS to GitHub, as when you download it by hand. The
//! signature check only finds a damaged download, because Ember has no Apple
//! certificate that would say who built it.

use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use tauri::AppHandle;

const RELEASE: &str = "https://github.com/mareraustin19/ember/releases/download/mac";
const PAGE: &str = "https://github.com/mareraustin19/ember/releases/tag/mac";

/// Runs a system tool and returns what it printed.
fn run(cmd: &mut Command) -> Result<String, String> {
    let name = cmd.get_program().to_string_lossy().into_owned();
    let out = cmd.stdin(Stdio::null()).output().map_err(|e| format!("{name}: {e}"))?;
    if !out.status.success() {
        return Err(format!("{name}: {}", String::from_utf8_lossy(&out.stderr).trim()));
    }
    Ok(String::from_utf8_lossy(&out.stdout).trim().to_string())
}

fn fetch(file: &str, seconds: &str) -> Command {
    let mut c = Command::new("/usr/bin/curl");
    c.args(["-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", seconds]);
    c.arg(format!("{RELEASE}/{file}"));
    c
}

fn parse(version: &str) -> Option<[u32; 3]> {
    let parts = version.trim().split('.').map(|p| p.parse().ok()).collect::<Option<Vec<u32>>>()?;
    parts.try_into().ok()
}

fn newer(candidate: &str, current: &str) -> bool {
    matches!((parse(candidate), parse(current)), (Some(a), Some(b)) if a > b)
}

/// The `.app` folder this program runs from.
fn bundle() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    exe.ancestors().find(|p| p.extension().is_some_and(|e| e == "app")).map(Path::to_path_buf)
}

/// Unpacks `zip` into `work` and puts its app where `bundle` is. `work` must be on
/// the same disk. The old app goes back when the new one cannot take its place.
fn install(zip: &Path, work: &Path, bundle: &Path, current: &str) -> Result<(), String> {
    run(Command::new("/usr/bin/ditto").args(["-x", "-k"]).arg(zip).arg(work))?;
    let new = work.join("Ember.app");
    run(Command::new("/usr/bin/codesign").args(["--verify", "--deep", "--strict"]).arg(&new))?;
    let version = run(Command::new("/usr/bin/defaults")
        .arg("read")
        .arg(new.join("Contents/Info"))
        .arg("CFBundleShortVersionString"))?;
    if !newer(&version, current) {
        return Err(format!("the download is version {version}, not newer than {current}"));
    }
    let old = work.join("old.app");
    std::fs::rename(bundle, &old).map_err(|e| format!("cannot move the old version: {e}"))?;
    std::fs::rename(&new, bundle).map_err(|e| {
        let back = std::fs::rename(&old, bundle);
        format!("cannot move the new version into place: {e} (old version put back: {})", back.is_ok())
    })
}

/// Opens the app again once the process `pid` has ended.
fn open_after(pid: u32, bundle: &Path) -> Result<(), String> {
    Command::new("/bin/sh")
        .args(["-c", r#"while kill -0 "$1" 2>/dev/null; do sleep 0.2; done; exec /usr/bin/open "$2""#, "sh"])
        .arg(pid.to_string())
        .arg(bundle)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .map(drop)
        .map_err(|e| e.to_string())
}

/// `Ok(true)` when a new version is in place, `Ok(false)` when there is none.
/// The error is a title and a sentence for the user.
fn update(current: &str) -> Result<bool, (&'static str, &'static str)> {
    let latest = run(&mut fetch("latest.txt", "20")).ok().filter(|v| parse(v).is_some()).ok_or((
        "Couldn't check for updates",
        "Ember couldn't reach GitHub. Check your internet connection and try again.",
    ))?;
    if !newer(&latest, current) {
        return Ok(false);
    }
    let failed = |e: String| {
        log::error!("update: {e}");
        let _ = Command::new("/usr/bin/open").arg(PAGE).status();
        ("Couldn't install the update", "Your version still works. Download Ember.zip from the page that just opened.")
    };
    let app = bundle().ok_or_else(|| failed("not running from an app".into()))?;
    // Next to the app, so that moving it into place cannot stop halfway.
    let work = app.with_file_name(format!(".Ember-update-{}", std::process::id()));
    std::fs::create_dir(&work).map_err(|e| failed(format!("{}: {e}", work.display())))?;
    let zip = work.join("Ember.zip");
    let done = run(fetch("Ember.zip", "300").arg("-o").arg(&zip))
        .and_then(|_| install(&zip, &work, &app, current))
        .and_then(|()| open_after(std::process::id(), &app));
    // Never when the old version is still in there because it could not go back.
    if app.exists() {
        let _ = std::fs::remove_dir_all(&work);
    }
    done.map(|()| true).map_err(failed)
}

/// Checks, and when there is a new version installs it and restarts Ember.
pub fn check(app: &AppHandle) {
    static BUSY: AtomicBool = AtomicBool::new(false);
    if BUSY.swap(true, Ordering::SeqCst) {
        return;
    }
    let app = app.clone();
    std::thread::spawn(move || {
        let current = app.package_info().version.to_string();
        crate::set_mood(&app, crate::Mood::Thinking);
        let result = update(&current);
        crate::set_mood(&app, crate::Mood::Idle);
        match result {
            Ok(true) => return app.exit(0),
            Ok(false) => tell(&app, "Ember is up to date", format!("You have version {current}.")),
            Err((title, text)) => tell(&app, title, text.into()),
        }
        BUSY.store(false, Ordering::SeqCst);
    });
}

#[cfg(target_os = "macos")]
fn tell(app: &AppHandle, title: &'static str, text: String) {
    let _ = app.run_on_main_thread(move || {
        use objc2_foundation::NSString;
        let Some(main) = objc2::MainThreadMarker::new() else { return };
        // Ember has no Dock icon, so without this the message opens behind other windows.
        #[allow(deprecated)] // `activate` needs macOS 14
        objc2_app_kit::NSApplication::sharedApplication(main).activateIgnoringOtherApps(true);
        let alert = objc2_app_kit::NSAlert::new(main);
        alert.setMessageText(&NSString::from_str(title));
        alert.setInformativeText(&NSString::from_str(&text));
        alert.runModal();
    });
}

#[cfg(not(target_os = "macos"))]
fn tell(_: &AppHandle, title: &'static str, text: String) {
    log::warn!("{title}: {text}");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn versions_compare_as_numbers() {
        assert!(newer("0.2.10", "0.2.9"));
        assert!(newer("0.2.1\n", "0.1.0"));
        assert!(!newer("0.2.9", "0.2.9"));
        assert!(!newer("0.1.9", "0.2.0"));
        for bad in ["", "0.2", "0.2.x", "<html>", "0.2.1.4"] {
            assert!(!newer(bad, "0.1.0"), "{bad}");
        }
    }

    /// The build runs this on a Mac, with the app it just made:
    /// EMBER_ZIP is that download, EMBER_APP a copy to replace.
    #[test]
    #[ignore = "needs a built app"]
    fn update_replaces_and_reopens_the_app() {
        let zip = PathBuf::from(std::env::var("EMBER_ZIP").unwrap());
        let app = PathBuf::from(std::env::var("EMBER_APP").unwrap());
        let work = app.with_file_name(".Ember-update-test");
        let marker = app.join("Contents/old");
        std::fs::write(&marker, "").unwrap();

        std::fs::create_dir(&work).unwrap();
        assert!(install(&zip, &work, &app, "999.0.0").unwrap_err().contains("not newer"));
        assert!(marker.exists(), "the old app stays when the download is refused");
        std::fs::remove_dir_all(&work).unwrap();

        std::fs::create_dir(&work).unwrap();
        install(&zip, &work, &app, "0.0.1").unwrap();
        assert!(app.exists() && !marker.exists(), "the new app took its place");
        std::fs::remove_dir_all(&work).unwrap();

        let mut quitting = Command::new("/bin/sleep").arg("1").spawn().unwrap();
        open_after(quitting.id(), &app).unwrap();
        quitting.wait().unwrap();
    }
}
