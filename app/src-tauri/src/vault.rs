//! Finds your Obsidian vault from Obsidian's own list, so there is nothing to set up.

use serde_json::Value;
use std::path::{Path, PathBuf};

fn list_file(home: &Path) -> PathBuf {
    if cfg!(target_os = "macos") {
        home.join("Library/Application Support/obsidian/obsidian.json")
    } else if cfg!(windows) {
        home.join("AppData/Roaming/obsidian/obsidian.json")
    } else {
        home.join(".config/obsidian/obsidian.json")
    }
}

/// The vault that is open in Obsidian, else the one opened last.
pub fn find(home: &Path) -> Option<PathBuf> {
    let list: Value = serde_json::from_slice(&std::fs::read(list_file(home)).ok()?).ok()?;
    pick(&list).filter(|p| p.is_dir())
}

fn pick(list: &Value) -> Option<PathBuf> {
    list["vaults"]
        .as_object()?
        .values()
        .filter_map(|v| {
            Some((v["open"].as_bool().unwrap_or(false), v["ts"].as_i64().unwrap_or(0), v["path"].as_str()?))
        })
        .max()
        .map(|(_, _, path)| PathBuf::from(path))
}

pub fn name(vault: &Path) -> String {
    vault.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn the_open_vault_wins_then_the_latest() {
        let two =
            |open: bool| json!({"vaults": {"a": {"path": "/a", "ts": 1, "open": open}, "b": {"path": "/b", "ts": 2}}});
        assert_eq!(pick(&two(true)), Some("/a".into()));
        assert_eq!(pick(&two(false)), Some("/b".into()));
        assert_eq!(pick(&json!({"vaults": {}})), None);
        assert_eq!(pick(&json!({})), None);
    }
}
