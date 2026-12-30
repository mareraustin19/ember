//! `settings.json` in the app config folder.

use serde::{Deserialize, Serialize};
use std::path::Path;

pub const MIN_SIZE: u32 = 48;
pub const MAX_SIZE: u32 = 320;
pub const DEFAULT_SIZE: u32 = 144;
/// The default before Ziz, whose finer pixels look uneven at that size.
const OLD_DEFAULT_SIZE: u32 = 120;
/// Control+Option+Space on a Mac. Change it in settings.json.
const DEFAULT_SHORTCUT: &str = "Ctrl+Alt+Space";

/// Window position: the centre of the pet sprite in physical screen pixels.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Position {
    pub x: i32,
    pub y: i32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct Settings {
    /// Pet id. Empty means automatic.
    pub pet: String,
    pub size: u32,
    pub position: Option<Position>,
    pub launch_at_login: bool,
    pub shortcut: String,
    /// Attach a picture of the window in front to a question.
    pub see_window: bool,
    /// Let Claude read the Obsidian vault.
    pub read_vault: bool,
}

impl Default for Settings {
    fn default() -> Self {
        Settings {
            pet: String::new(),
            size: DEFAULT_SIZE,
            position: None,
            launch_at_login: false,
            shortcut: DEFAULT_SHORTCUT.into(),
            see_window: true,
            read_vault: true,
        }
    }
}

impl Settings {
    /// Repairs values that a hand-edited file could break.
    fn sanitize(mut self) -> Settings {
        if self.size == OLD_DEFAULT_SIZE {
            self.size = DEFAULT_SIZE;
        }
        self.size = self.size.clamp(MIN_SIZE, MAX_SIZE);
        if self.shortcut.trim().is_empty() {
            self.shortcut = DEFAULT_SHORTCUT.into();
        }
        self
    }
}

pub fn load(path: &Path) -> Settings {
    std::fs::read_to_string(path)
        .ok()
        .and_then(|t| serde_json::from_str::<Settings>(&t).ok())
        .unwrap_or_default()
        .sanitize()
}

/// Writes through a temporary file so a crash never leaves half a file.
pub fn save(path: &Path, settings: &Settings) -> std::io::Result<()> {
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir)?;
    }
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, serde_json::to_vec_pretty(settings)?)?;
    std::fs::rename(&tmp, path)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn load_and_save_round_trip() {
        let dir = std::env::temp_dir().join(format!("ember-settings-{}", std::process::id()));
        let path = dir.join("settings.json");
        assert_eq!(load(&path), Settings::default());
        let s = Settings { position: Some(Position { x: 10, y: -20 }), read_vault: false, ..Default::default() };
        save(&path, &s).unwrap();
        assert_eq!(load(&path), s);
        std::fs::write(&path, r#"{"size": 5000, "shortcut": " "}"#).unwrap();
        assert_eq!(load(&path), Settings { size: MAX_SIZE, ..Default::default() });
        std::fs::write(&path, r#"{"size": 120}"#).unwrap();
        assert_eq!(load(&path).size, DEFAULT_SIZE);
        std::fs::write(&path, "{broken").unwrap();
        assert_eq!(load(&path), Settings::default());
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
