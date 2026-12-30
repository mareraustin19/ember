//! A picture of the window you were just looking at. macOS only: elsewhere
//! there is never a picture, and questions go without one.

use base64::Engine;
use serde::Serialize;

/// The window in front, found before the pet's own box opens.
#[derive(Clone, Debug, PartialEq)]
pub struct Target {
    pub id: u32,
    /// The app's name, for the chip next to the thumbnail.
    pub app: String,
}

#[derive(Clone, Debug)]
pub struct Shot {
    pub app: String,
    /// JPEG, base64: what goes to Claude.
    pub full: String,
    /// A small JPEG as a `data:` URL, for the chip.
    pub thumb: String,
}

/// What the box shows about the picture.
#[derive(Clone, Debug, Serialize, PartialEq)]
#[serde(rename_all = "camelCase", tag = "kind")]
pub enum View {
    /// Being taken.
    Pending,
    Ready {
        app: String,
        thumb: String,
    },
    /// macOS has not allowed Screen Recording yet.
    Denied,
    /// No window, turned off, or not on a Mac.
    None,
}

fn encode(bytes: &[u8]) -> String {
    base64::engine::general_purpose::STANDARD.encode(bytes)
}

#[cfg(target_os = "macos")]
mod mac {
    use super::{encode, Shot, Target};
    use objc2_core_foundation::{CFDictionary, CFNumber, CFRetained, CFString, CFType};
    use objc2_core_graphics::{
        kCGNullWindowID, kCGWindowBounds, kCGWindowLayer, kCGWindowNumber, kCGWindowOwnerName, kCGWindowOwnerPID,
        CGPreflightScreenCaptureAccess, CGRequestScreenCaptureAccess, CGWindowListCopyWindowInfo, CGWindowListOption,
    };
    use std::path::PathBuf;
    use std::process::{Command, Stdio};
    use std::sync::atomic::{AtomicU64, Ordering};

    type Info = CFDictionary<CFString, CFType>;

    fn number(d: &Info, key: &CFString) -> Option<i64> {
        d.get(key)?.downcast::<CFNumber>().ok()?.as_i64()
    }

    /// Windows come front to back. Layer 0 is ordinary app windows, so the menu
    /// bar, the Dock and the pet itself (always on top) are never picked.
    pub fn front_window() -> Option<Target> {
        let options = CGWindowListOption::OptionOnScreenOnly | CGWindowListOption::ExcludeDesktopElements;
        let list = CGWindowListCopyWindowInfo(options, kCGNullWindowID)?;
        // SAFETY: the function is documented to return dictionaries with string keys.
        let list = unsafe { list.cast_unchecked::<Info>() };
        let me = i64::from(std::process::id());
        // SAFETY: constant strings owned by the system.
        let (layer, pid, id, name, bounds) =
            unsafe { (kCGWindowLayer, kCGWindowOwnerPID, kCGWindowNumber, kCGWindowOwnerName, kCGWindowBounds) };
        list.iter().find_map(|d: CFRetained<Info>| {
            if number(&d, layer)? != 0 || number(&d, pid)? == me {
                return None;
            }
            // Helper windows a few pixels big are not what you are reading.
            let b = d.get(bounds)?.downcast::<CFDictionary>().ok()?;
            // SAFETY: a window's bounds are a dictionary of numbers by name.
            let b = unsafe { b.cast_unchecked::<CFString, CFNumber>() };
            let side = |k: &str| b.get(&CFString::from_str(k)).and_then(|n| n.as_f64()).unwrap_or(0.0);
            if side("Width") < 120.0 || side("Height") < 80.0 {
                return None;
            }
            let app = d.get(name).and_then(|n| n.downcast::<CFString>().ok()).map(|n| n.to_string());
            Some(Target { id: u32::try_from(number(&d, id)?).ok()?, app: app.unwrap_or_default() })
        })
    }

    pub fn allowed() -> bool {
        CGPreflightScreenCaptureAccess()
    }

    pub fn request() {
        CGRequestScreenCaptureAccess();
    }

    /// Removes the picture files however `take` ends.
    struct Files([PathBuf; 2]);

    impl Drop for Files {
        fn drop(&mut self) {
            for f in &self.0 {
                let _ = std::fs::remove_file(f);
            }
        }
    }

    fn run(program: &str, args: &[&str]) -> Result<(), String> {
        let st = Command::new(program)
            .args(args)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .map_err(|e| format!("{program}: {e}"))?;
        st.success().then_some(()).ok_or_else(|| format!("{program} failed"))
    }

    pub fn take(t: &Target) -> Result<Shot, String> {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let stem = format!("ember-{}-{}", std::process::id(), NEXT.fetch_add(1, Ordering::Relaxed));
        // The user's own private temporary folder on macOS.
        let dir = std::env::temp_dir();
        let files = Files([dir.join(format!("{stem}.jpg")), dir.join(format!("{stem}-s.jpg"))]);
        let (full, small) = (files.0[0].to_string_lossy(), files.0[1].to_string_lossy());
        // -x: no sound, -o: no window shadow, -l: this window even when others cover it.
        run("/usr/sbin/screencapture", &["-x", "-o", "-t", "jpg", &format!("-l{}", t.id), &full])?;
        run("/usr/bin/sips", &["-Z", "240", &full, "--out", &small])?;
        // 1568 px is the longest side Claude reads without shrinking the picture itself.
        run("/usr/bin/sips", &["-Z", "1568", &full])?;
        let read = |p: &PathBuf| std::fs::read(p).map(|b| encode(&b)).map_err(|e| e.to_string());
        Ok(Shot {
            app: t.app.clone(),
            full: read(&files.0[0])?,
            thumb: format!("data:image/jpeg;base64,{}", read(&files.0[1])?),
        })
    }
}

#[cfg(target_os = "macos")]
pub use mac::{allowed, front_window, request, take};

#[cfg(not(target_os = "macos"))]
mod other {
    use super::{encode, Shot, Target};

    /// `EMBER_TEST_SHOT` is a JPEG that stands in for the screen, so the whole
    /// path can be tested without a Mac.
    fn test_shot() -> Option<Vec<u8>> {
        std::fs::read(std::env::var_os("EMBER_TEST_SHOT")?).ok()
    }

    pub fn front_window() -> Option<Target> {
        test_shot().map(|_| Target { id: 1, app: "Safari".into() })
    }

    pub fn allowed() -> bool {
        true
    }

    pub fn request() {}

    pub fn take(t: &Target) -> Result<Shot, String> {
        let full = encode(&test_shot().ok_or("no picture on this system")?);
        Ok(Shot { app: t.app.clone(), thumb: format!("data:image/jpeg;base64,{full}"), full })
    }
}

#[cfg(not(target_os = "macos"))]
pub use other::{allowed, front_window, request, take};
