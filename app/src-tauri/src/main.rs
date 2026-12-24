// Deskprint desktop shell (Tauri 2).
// The Python engine (`deskprint` CLI) owns capture/restore/settings logic;
// this backend is a thin, allowlisted bridge plus tray/window integration.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::path::PathBuf;
use std::process::Command;

use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Manager, WindowEvent,
};

fn deskprint_bin() -> PathBuf {
    if let Ok(home) = std::env::var("HOME") {
        let local = PathBuf::from(home).join(".local/bin/deskprint");
        if local.exists() {
            return local;
        }
    }
    PathBuf::from("deskprint")
}

fn run_engine(args: &[&str]) -> Result<String, String> {
    let out = Command::new(deskprint_bin())
        .args(args)
        .output()
        .map_err(|e| format!("could not run deskprint: {e}"))?;
    let text = format!(
        "{}{}",
        String::from_utf8_lossy(&out.stdout),
        String::from_utf8_lossy(&out.stderr)
    );
    if out.status.success() {
        Ok(text.trim().to_string())
    } else {
        Err(text.trim().to_string())
    }
}

/// Full UI state as JSON (config, manifest, history, drift, storage).
#[tauri::command]
fn gui_data() -> Result<serde_json::Value, String> {
    let raw = run_engine(&["gui-data"])?;
    serde_json::from_str(&raw).map_err(|e| format!("bad gui-data JSON: {e}"))
}

/// Allowlisted engine actions from the UI. No arbitrary command execution:
/// the frontend can only ask for named deskprint operations.
#[tauri::command]
fn engine(action: String, arg: Option<String>) -> Result<String, String> {
    let arg = arg.unwrap_or_default();
    let args: Vec<&str> = match action.as_str() {
        "capture" => vec!["capture"],
        "capture_push" => vec!["capture", "--push"],
        "diff" => vec!["diff"],
        "changes" => vec!["changes"],
        "verify" => vec!["verify"],
        "doctor" => vec!["doctor"],
        "restore_plan" => vec!["restore"],
        "pin" => vec!["pin", &arg],
        "note" => {
            // arg is "<hash>\n<text>"
            let (hash, text) = arg.split_once('\n').unwrap_or((&arg, ""));
            return run_engine(&["note", hash, text]);
        }
        "schedule" => vec!["schedule", "--hours", &arg],
        _ => return Err(format!("unknown action: {action}")),
    };
    run_engine(&args)
}

/// Persist settings JSON + extra paths, then apply side effects via engine.
#[tauri::command]
fn save_settings(config_json: String, extra_paths: String) -> Result<String, String> {
    let home = std::env::var("HOME").map_err(|_| "HOME not set")?;
    let dir = PathBuf::from(&home).join(".config/deskprint");
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    // Validate JSON before writing so a bad payload can't corrupt config.
    let cfg: serde_json::Value =
        serde_json::from_str(&config_json).map_err(|e| format!("bad settings: {e}"))?;
    std::fs::write(dir.join("config.json"), &config_json).map_err(|e| e.to_string())?;
    std::fs::write(dir.join("extra-paths.txt"), &extra_paths).map_err(|e| e.to_string())?;
    let autostart = cfg["tray_autostart"].as_bool().unwrap_or(false);
    let _ = run_engine(&["config", "tray_autostart", &autostart.to_string()]);
    let hours = cfg["schedule_hours"].as_i64().unwrap_or(6);
    run_engine(&["schedule", "--hours", &hours.to_string()])?;
    Ok("Settings saved.".to_string())
}

#[tauri::command]
fn export_settings() -> Result<String, String> {
    let home = std::env::var("HOME").map_err(|_| "HOME not set")?;
    let src = PathBuf::from(&home).join(".config/deskprint/config.json");
    let dest = PathBuf::from(&home).join("Documents/deskprint-settings.json");
    if let Some(parent) = dest.parent() {
        std::fs::create_dir_all(parent).map_err(|e| e.to_string())?;
    }
    std::fs::copy(&src, &dest).map_err(|e| e.to_string())?;
    Ok(format!("Settings exported: {}", dest.display()))
}

/// First-run setup through the engine (creates private repo, schedule,
/// first snapshot). Mode: github | remote | local.
#[tauri::command]
fn setup(repo: String, mode: String, value: String, schedule: bool) -> Result<String, String> {
    let mut args = vec!["setup", "--yes", "--repo", &repo];
    match mode.as_str() {
        "github" => args.extend(["--create-github", &value]),
        "remote" => args.extend(["--remote", &value]),
        _ => {}
    }
    let hours = if schedule { "6" } else { "0" };
    args.extend(["--schedule-hours", hours]);
    run_engine(&args)
}

/// Restore needs a visible sudo prompt, so it runs in a terminal.
#[tauri::command]
fn restore_terminal() -> Result<String, String> {
    let bin = deskprint_bin();
    Command::new("konsole")
        .args([
            "-e",
            "bash",
            "-c",
            &format!(
                "{} restore --apply; echo; read -p 'Press Enter to close'",
                bin.display()
            ),
        ])
        .spawn()
        .map_err(|e| format!("could not open terminal: {e}"))?;
    Ok("Restore opened in terminal.".to_string())
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            gui_data,
            engine,
            save_settings,
            export_settings,
            setup,
            restore_terminal
        ])
        .setup(|app| {
            let open = MenuItem::with_id(app, "open", "Open Deskprint", true, None::<&str>)?;
            let capture = MenuItem::with_id(app, "capture", "Capture now", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &capture, &quit])?;
            let _tray = TrayIconBuilder::new()
                .icon(
                    tauri::image::Image::from_bytes(include_bytes!("../icons/tray.png"))
                        .expect("tray icon"),
                )
                .tooltip("Deskprint — desktop, remembered")
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "open" => {
                        if let Some(w) = app.get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.set_focus();
                        }
                    }
                    "capture" => {
                        std::thread::spawn(|| {
                            let _ = run_engine(&["capture", "--push"]);
                        });
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app)?;
            Ok(())
        })
        .on_window_event(|window, event| {
            // Close hides to tray instead of quitting.
            if let WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Deskprint");
}
