//! The native menu shown on right-click and from the tray icon.

use tauri::menu::{CheckMenuItem, IsMenuItem, Menu, MenuItem, PredefinedMenuItem, Submenu};
use tauri::{AppHandle, Runtime};

/// Multiples of 48, where every pixel of the pets is the same size.
const SIZES: [(u32, &str); 4] = [(96, "Small"), (144, "Medium"), (192, "Large"), (240, "Huge")];

/// Everything the menu shows.
pub struct MenuModel {
    /// (pet id, display name)
    pub pets: Vec<(String, String)>,
    pub pet: Option<String>,
    pub size: u32,
    pub launch_at_login: bool,
    pub hidden: bool,
    /// `None` when another app has it.
    pub shortcut: Option<String>,
    pub see_window: bool,
    pub read_vault: bool,
    /// The vault's name, or `None` when Obsidian has none here.
    pub vault: Option<String>,
}

/// What a menu item id means.
#[derive(Debug, PartialEq, Eq)]
pub enum Action {
    Ask,
    Pet(String),
    Size(u32),
    CustomSize,
    ToggleWindow,
    ToggleVault,
    ToggleLogin,
    Update,
    Hide,
    Show,
    Quit,
}

pub fn parse_id(id: &str) -> Option<Action> {
    Some(match id {
        "ask" => Action::Ask,
        "size-custom" => Action::CustomSize,
        "see-window" => Action::ToggleWindow,
        "read-vault" => Action::ToggleVault,
        "login" => Action::ToggleLogin,
        "update" => Action::Update,
        "hide" => Action::Hide,
        "show" => Action::Show,
        "quit" => Action::Quit,
        _ => match id.split_once(':')? {
            ("pet", rest) => Action::Pet(rest.to_string()),
            ("size", rest) => Action::Size(rest.parse().ok()?),
            _ => return None,
        },
    })
}

pub fn build<R: Runtime>(app: &AppHandle<R>, m: &MenuModel) -> tauri::Result<Menu<R>> {
    let none: Option<&str> = None;
    let check =
        |id: &str, label: &str, enabled: bool, on: bool| CheckMenuItem::with_id(app, id, label, enabled, on, none);
    let submenu = |title: &str, items: &[CheckMenuItem<R>]| {
        let refs: Vec<&dyn IsMenuItem<R>> = items.iter().map(|i| i as &dyn IsMenuItem<R>).collect();
        Submenu::with_items(app, title, true, &refs)
    };

    let ask = MenuItem::with_id(app, "ask", "Ask something", true, m.shortcut.as_deref())?;
    let taken = MenuItem::with_id(app, "taken", "Shortcut is used by another app", false, none)?;

    let window = check("see-window", "See the window I'm in", true, m.see_window)?;
    let vault = match &m.vault {
        Some(name) => check("read-vault", &format!("Read my notes ({name})"), true, m.read_vault)?,
        None => check("read-vault", "Read my notes (no Obsidian vault found)", false, false)?,
    };

    let pets = m
        .pets
        .iter()
        .map(|(id, name)| check(&format!("pet:{id}"), name, true, m.pet.as_deref() == Some(id)))
        .collect::<tauri::Result<Vec<_>>>()?;
    let pets = submenu("Pet", &pets)?;
    let mut sizes = SIZES
        .iter()
        .map(|(n, name)| check(&format!("size:{n}"), &format!("{name} {n}"), true, m.size == *n))
        .collect::<tauri::Result<Vec<_>>>()?;
    let custom = !SIZES.iter().any(|(n, _)| *n == m.size);
    sizes.push(check("size-custom", "Custom size...", true, custom)?);
    let sizes = submenu("Size", &sizes)?;

    let login = check("login", "Launch at login", true, m.launch_at_login)?;
    let hide = if m.hidden { ("show", "Show pet") } else { ("hide", "Hide pet") };
    let hide = MenuItem::with_id(app, hide.0, hide.1, true, none)?;
    let update = MenuItem::with_id(app, "update", "Check for updates", true, none)?;
    let quit = MenuItem::with_id(app, "quit", "Quit Ember", true, none)?;
    let sep = || PredefinedMenuItem::separator(app);
    let (s1, s2, s3) = (sep()?, sep()?, sep()?);

    let mut items: Vec<&dyn IsMenuItem<R>> = vec![&ask];
    if m.shortcut.is_none() {
        items.push(&taken);
    }
    items.extend([&s1 as &dyn IsMenuItem<R>, &window, &vault, &s2, &pets, &sizes, &login, &update, &s3, &hide, &quit]);
    Menu::with_items(app, &items)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ids_round_trip() {
        assert_eq!(parse_id("ask"), Some(Action::Ask));
        assert_eq!(parse_id("pet:with:colon"), Some(Action::Pet("with:colon".into())));
        assert_eq!(parse_id("size:176"), Some(Action::Size(176)));
        assert_eq!(parse_id("size:big"), None);
        assert_eq!(parse_id("taken"), None);
    }
}
