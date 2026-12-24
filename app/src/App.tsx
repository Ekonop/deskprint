import { useCallback, useEffect, useMemo, useState } from "react";
import { invoke } from "@tauri-apps/api/core";

type AnyMap = Record<string, any>;

const ACCENTS: Record<string, [string, string]> = {
  violet: ["#6e7bff", "#9d6bff"],
  blue: ["#2f9bff", "#38c8d8"],
  green: ["#1fc97a", "#7dd956"],
  orange: ["#ff8a3d", "#ffb03d"],
  pink: ["#ff5c9e", "#c95cff"],
};

function relativeTime(iso: string): string {
  const t = Date.parse(iso);
  if (isNaN(t)) return "";
  const mins = Math.max(0, Math.round((Date.now() - t) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
}

function humanSize(n: number): string {
  let v = n || 0;
  for (const u of ["B", "KB", "MB", "GB"]) {
    if (v < 1024 || u === "GB")
      return u === "B" ? `${v.toFixed(0)} B` : `${v.toFixed(1)} ${u}`;
    v /= 1024;
  }
  return `${n} B`;
}

export default function App() {
  const [data, setData] = useState<AnyMap>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [push, setPush] = useState(true);
  const [settings, setSettings] = useState(false);
  const [selected, setSelected] = useState(0);
  const [search, setSearch] = useState("");
  const [note, setNote] = useState("");
  const [log, setLog] = useState("Ready. Capture, diff and restore output lands here.");

  const cfg: AnyMap = data.config ?? {};
  const manifest: AnyMap = data.manifest ?? {};
  const history: AnyMap[] = data.history ?? [];
  const accent = ACCENTS[cfg.accent] ?? ACCENTS.violet;
  const drift: number = data.drift ?? 0;
  const onboarded = cfg.onboarded === true || history.length > 0;

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const d = await invoke<AnyMap>("gui_data");
      setData(d);
      setPush(d.config?.push_after_capture !== false);
    } catch (e) {
      setLog(`Could not read deskprint data:\n${e}`);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const run = useCallback(
    async (action: string, arg?: string) => {
      setBusy(true);
      setLog(`Running ${action.replace("_", " ")}…`);
      try {
        const out = await invoke<string>("engine", { action, arg });
        setLog(out || "Done.");
      } catch (e) {
        setLog(String(e));
      }
      setBusy(false);
      refresh();
    },
    [refresh],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!e.ctrlKey) return;
      if (e.key === "k") run(push ? "capture_push" : "capture");
      if (e.key === "r") refresh();
      if (e.key === ",") setSettings(true);
      if (e.key === "f") {
        e.preventDefault();
        document.getElementById("timeline-search")?.focus();
      }
      if (e.key === "Escape") setSettings(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [push, refresh, run]);

  const filtered = useMemo(
    () =>
      history.filter((h) =>
        `${h.date} ${h.hash} ${h.title} ${h.note ?? ""}`
          .toLowerCase()
          .includes(search.toLowerCase()),
      ),
    [history, search],
  );

  const pkgTotal = Object.entries(manifest.packages ?? {})
    .filter(([k]) => !k.endsWith("remotes.txt"))
    .reduce((a, [, v]) => a + (Number(v) || 0), 0);
  const pkgLine = Object.entries(manifest.packages ?? {})
    .filter(([k]) => !k.endsWith("remotes.txt"))
    .map(([k, v]) => `${k.replace(".txt", "")} ${v}`)
    .join(" · ");
  const snap = history[selected];

  if (!loading && !onboarded) return <Onboarding onDone={refresh} accent={accent} />;

  return (
    <div className="shell" style={{ ["--accent" as any]: accent[0], ["--accent2" as any]: accent[1] }}>
      <aside className="sidebar">
        <div className="brand">
          <div className="logo">
            <svg viewBox="0 0 512 512" width="26" height="26" aria-label="Deskprint">
              <g fill="none" stroke="#fff" strokeWidth="34" strokeLinecap="round">
                <path d="M206 118 h100" />
                <rect x="66" y="156" width="380" height="248" rx="36" />
                <circle cx="316" cy="280" r="64" />
              </g>
              <circle cx="316" cy="280" r="20" fill="#fff" />
              <circle cx="140" cy="218" r="16" fill="#fff" />
            </svg>
          </div>
          <div>
            <div className="brand-name">Deskprint</div>
            <div className="brand-sub">desktop, remembered</div>
          </div>
        </div>
        <div className="side-label">MACHINE</div>
        <div>{manifest.hostname ?? "—"}</div>
        <div className="dim">{manifest.distro ?? ""}</div>
        <div className="side-label">REMOTE</div>
        <div className="row">
          <span className={`dot ${cfg.remote ? "green" : "amber"}`} />
          {cfg.remote ? "Connected" : "Local only"}
        </div>
        {cfg.remote && <div className="faint small">{String(cfg.remote).replace("git@github.com:", "")}</div>}
        <div className="spacer" />
        <button className="ghost wide" onClick={() => setSettings(true)}>Settings</button>
        <div className="auto-card">
          <div className="row between">
            <span>Auto-snapshot</span>
            <Toggle
              checked={(cfg.schedule_hours ?? 6) !== 0}
              onChange={(on) => run("schedule", on ? "6" : "0")}
            />
          </div>
          <div className="dim small">
            {(cfg.schedule_hours ?? 6) === 0
              ? "Off. Capture manually anytime."
              : `Every ${cfg.schedule_hours ?? 6} hours, pushed to git.`}
          </div>
          {data.next_run && <div className="faint small">Next: {data.next_run}</div>}
        </div>
      </aside>

      {settings ? (
        <Settings
          data={data}
          accent={accent}
          onClose={() => setSettings(false)}
          onSaved={async () => {
            setSettings(false);
            refresh();
          }}
          run={run}
        />
      ) : (
        <main className="main">
          <div className="row">
            <span className={`dot big ${drift > 0 ? "amber" : "green"}`} />
            <h1>
              {loading
                ? "Checking your desktop…"
                : drift > 0
                  ? "Changes since last snapshot"
                  : "Your desktop is backed up"}
            </h1>
            <div className="spacer" />
            <button className="ghost" onClick={refresh} disabled={busy}>Refresh</button>
            <button
              className="primary"
              disabled={busy}
              onClick={() => run(push ? "capture_push" : "capture")}
            >
              {busy ? "Working…" : "Capture now"}
            </button>
          </div>
          <div className="dim">
            {manifest.captured_at
              ? `Last snapshot ${relativeTime(manifest.captured_at)} · kernel ${manifest.kernel ?? ""}${drift > 0 ? ` · ${drift} config files drifted` : ""}`
              : "No snapshot yet — capture your first one."}
          </div>

          <div className="stats">
            <Stat value={manifest.config_files ?? 0} label="config files" />
            <Stat value={pkgTotal} label="packages" />
            <Stat value={humanSize(manifest.size_bytes ?? 0)} label="snapshot size" />
            <Stat value={humanSize(data.storage?.git_history ?? 0)} label="history on disk" />
            <Stat value={history.length} label="snapshots" />
            <label className="row dim">
              <input type="checkbox" checked={push} onChange={(e) => setPush(e.target.checked)} />
              push after capture
            </label>
          </div>

          <div className="content">
            <section className="timeline">
              <div className="side-label">TIMELINE</div>
              <input
                id="timeline-search"
                className="field"
                placeholder="Search snapshots, notes, dates…  (Ctrl+F)"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              <div className="snap-list">
                {filtered.length === 0 && (
                  <div className="empty">
                    {history.length === 0
                      ? "No snapshots yet. Capture your first one."
                      : "No snapshots match your search."}
                  </div>
                )}
                {filtered.map((h) => {
                  const idx = history.indexOf(h);
                  return (
                    <button
                      key={h.hash}
                      className={`snap ${idx === selected ? "selected" : ""}`}
                      onClick={() => setSelected(idx)}
                    >
                      <div className="row between">
                        <strong>{h.date}</strong>
                        <span className="faint small">{h.hash}</span>
                      </div>
                      <div className="dim small">
                        {humanSize(h.size_bytes)} · {h.config_files} configs · {h.packages} pkgs
                      </div>
                      <div className={h.note ? "small" : "faint small ellipsis"}>
                        {h.pinned ? "📌 " : ""}
                        {h.note || h.title}
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>

            <section className="detail">
              <div className="side-label">SNAPSHOT</div>
              <div className="card">
                <div>{manifest.hostname} · {manifest.distro}</div>
                <p className="dim detail-text">
                  {snap
                    ? `Size ${humanSize(snap.size_bytes)}${snap.capture_seconds != null ? ` · captured in ${snap.capture_seconds}s` : ""}${snap.warnings > 0 ? ` · ${snap.warnings} warnings` : ""}\n${snap.config_files} config files · ${snap.packages} packages\nPackages: ${pkgLine}\n${manifest.user_services ?? 0} user services · ${manifest.system_services ?? 0} system services`
                    : "No snapshot selected."}
                </p>
                {selected === 0 && data.latest_changes && (
                  <div className="chips">
                    {(data.latest_changes.packages_added?.length ?? 0) > 0 && (
                      <span className="chip green-chip">
                        +{data.latest_changes.packages_added.length} pkgs
                      </span>
                    )}
                    {(data.latest_changes.packages_removed?.length ?? 0) > 0 && (
                      <span className="chip red-chip">
                        −{data.latest_changes.packages_removed.length} pkgs
                      </span>
                    )}
                    {((data.latest_changes.files_modified?.length ?? 0) +
                      (data.latest_changes.files_added?.length ?? 0) +
                      (data.latest_changes.files_deleted?.length ?? 0)) > 0 && (
                      <span className="chip">
                        {(data.latest_changes.files_modified?.length ?? 0) +
                          (data.latest_changes.files_added?.length ?? 0) +
                          (data.latest_changes.files_deleted?.length ?? 0)}{" "}
                        files changed vs previous
                      </span>
                    )}
                  </div>
                )}
                <StorageBars storage={data.storage ?? {}} />
                <div className="actions">
                  <button className="ghost" disabled={busy} onClick={() => run("diff")}>What changed?</button>
                  <button className="ghost" disabled={busy || !snap} onClick={() => run("pin", snap.hash)}>
                    {snap?.pinned ? "Unpin" : "Pin"}
                  </button>
                  <button className="ghost" disabled={busy} onClick={() => run("verify")}>Verify</button>
                  <button className="ghost" disabled={busy} onClick={() => run("changes")}>Changes vs previous</button>
                  <button className="ghost" disabled={busy} onClick={() => run("restore_plan")}>Restore plan</button>
                  <button
                    className="ghost amber-text"
                    disabled={busy}
                    onClick={async () => {
                      if (confirm("Restore this desktop? Packages install and config is restored with backups. A terminal opens for sudo."))
                        setLog(await invoke<string>("restore_terminal"));
                    }}
                  >
                    Restore…
                  </button>
                </div>
              </div>
              <div className="row" style={{ marginTop: 12 }}>
                <input
                  className="field grow"
                  placeholder="Add a note to this snapshot…"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
                <button
                  className="ghost"
                  disabled={busy || !snap}
                  onClick={async () => {
                    await run("note", `${snap.hash}\n${note}`);
                    setNote("");
                  }}
                >
                  Save note
                </button>
              </div>
              <div className="side-label" style={{ marginTop: 16 }}>LOG</div>
              <pre className="log">{log}</pre>
            </section>
          </div>
        </main>
      )}
    </div>
  );
}

function Stat({ value, label }: { value: any; label: string }) {
  return (
    <div className="stat">
      <div className="stat-value">{value}</div>
      <div className="dim small">{label}</div>
    </div>
  );
}

function Toggle({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button className={`toggle ${checked ? "on" : ""}`} onClick={() => onChange(!checked)}>
      <span className="knob" />
    </button>
  );
}

function Settings({ data, accent, onClose, onSaved, run }: any) {
  const [cfg, setCfg] = useState<AnyMap>({ ...(data.config ?? {}) });
  const [extra, setExtra] = useState<string>(data.extra_paths ?? "");
  const set = (k: string, v: any) => setCfg((c) => ({ ...c, [k]: v }));
  const hours = [0, 1, 3, 6, 12, 24];
  const hourLabels = ["Off", "1h", "3h", "6h", "12h", "Daily"];

  const save = async () => {
    await invoke("save_settings", {
      configJson: JSON.stringify({ ...cfg, onboarded: true }, null, 2),
      extraPaths: extra,
    });
    onSaved();
  };

  const toggleRow = (label: string, hint: string, key: string) => (
    <div className="row between setting-row">
      <div>
        <div>{label}</div>
        <div className="dim small">{hint}</div>
      </div>
      <Toggle checked={cfg[key] === true} onChange={(v) => set(key, v)} />
    </div>
  );

  return (
    <main className="main settings">
      <div className="row">
        <div className="grow">
          <h1>Settings</h1>
          <div className="dim">Everything here is wired through the engine</div>
        </div>
        <button className="ghost" onClick={onClose}>Cancel</button>
        <button className="primary" onClick={save}>Save settings</button>
      </div>
      <div className="settings-scroll">
        <div className="side-label">SYNC</div>
        <div className="card">
          <div>Git remote (private repo)</div>
          <input
            className="field"
            style={{ marginTop: 8 }}
            placeholder="git@github.com:you/deskprint-snapshot.git"
            value={cfg.remote ?? ""}
            onChange={(e) => set("remote", e.target.value)}
          />
          <div style={{ marginTop: 16 }}>Auto-snapshot interval</div>
          <div className="row" style={{ marginTop: 9 }}>
            {hours.map((h, i) => (
              <button
                key={h}
                className={`seg ${cfg.schedule_hours === h ? "active" : ""}`}
                onClick={() => set("schedule_hours", h)}
              >
                {hourLabels[i]}
              </button>
            ))}
          </div>
          {toggleRow("Push after capture by default", "Snapshots go to your private repo automatically", "push_after_capture")}
        </div>

        <div className="side-label">CAPTURE</div>
        <div className="card">
          {toggleRow("Desktop screenshot", "Save desktop.png with each snapshot", "capture_screenshot")}
          {toggleRow("Curated /etc files", "pacman.conf, fstab, hosts and friends", "include_etc")}
          {toggleRow("Plasmoid / widget code", "Your custom Plasma widgets", "include_plasmoids")}
          <div className="row between setting-row">
            <div>
              <div>Size warning</div>
              <div className="dim small">Warn above this snapshot size</div>
            </div>
            <div className="row">
              <button className="ghost" onClick={() => set("size_warn_mb", Math.max(0, (cfg.size_warn_mb ?? 25) - 5))}>−</button>
              <span style={{ width: 70, textAlign: "center" }}>{cfg.size_warn_mb ?? 25} MB</span>
              <button className="ghost" onClick={() => set("size_warn_mb", Math.min(500, (cfg.size_warn_mb ?? 25) + 5))}>+</button>
            </div>
          </div>
          <div style={{ marginTop: 10 }}>Extra paths (one per line, relative to ~)</div>
          <textarea
            className="field mono"
            style={{ marginTop: 8 }}
            rows={3}
            placeholder=".config/some-app/settings.conf"
            value={extra}
            onChange={(e) => setExtra(e.target.value)}
          />
        </div>

        <div className="side-label">NOTIFICATIONS & APP</div>
        <div className="card">
          {toggleRow("Notify after each snapshot", "Desktop notification with size and counts", "notify_on_capture")}
          {toggleRow("Start tray at login", "Deskprint lives in your system tray", "tray_autostart")}
          <div style={{ marginTop: 12 }}>Accent colour</div>
          <div className="row" style={{ marginTop: 10 }}>
            {Object.entries(ACCENTS).map(([name, colors]) => (
              <button
                key={name}
                className={`swatch ${cfg.accent === name ? "active" : ""}`}
                style={{ background: `linear-gradient(135deg, ${colors[0]}, ${colors[1]})` }}
                onClick={() => set("accent", name)}
                aria-label={name}
              />
            ))}
          </div>
          <div className="row" style={{ marginTop: 16 }}>
            <button className="ghost" onClick={() => { onClose(); run("doctor"); }}>Run doctor</button>
            <button className="ghost" onClick={async () => alert(await invoke<string>("export_settings"))}>
              Export settings
            </button>
          </div>
        </div>
        <div className="faint small" style={{ marginTop: 18 }}>
          Ctrl+K capture · Ctrl+R refresh · Ctrl+, settings · accent preview {accent[0]}
        </div>
      </div>
    </main>
  );
}

function Onboarding({ onDone, accent }: any) {
  const [mode, setMode] = useState("github");
  const [schedule, setSchedule] = useState(true);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [repo, setRepo] = useState("~/deskprint-snapshot");
  const [value, setValue] = useState("deskprint-snapshot");

  const setup = async () => {
    setBusy(true);
    setStatus("Setting up…");
    try {
      const out = await invoke<string>("setup", { repo, mode, value, schedule });
      setStatus(out);
      onDone();
    } catch (e) {
      setStatus(String(e));
    }
    setBusy(false);
  };

  return (
    <div className="onboarding" style={{ ["--accent" as any]: accent[0], ["--accent2" as any]: accent[1] }}>
      <h1>Welcome to Deskprint</h1>
      <p className="dim">
        Snapshot your desktop — packages, KDE config, tray apps — into git, and
        rebuild it anywhere. Two minutes to set up.
      </p>
      <div style={{ marginTop: 22 }}>Snapshot folder</div>
      <input className="field" style={{ marginTop: 8 }} value={repo} onChange={(e) => setRepo(e.target.value)} />
      <div style={{ marginTop: 20 }}>Where should snapshots go?</div>
      {[
        ["github", "Create a private GitHub repo (recommended)", "Uses your gh login. Never public."],
        ["remote", "Use an existing git remote", ""],
        ["local", "Local only for now", "Add a remote later in Settings."],
      ].map(([m, title, sub]) => (
        <label key={m} className="row radio-row">
          <input type="radio" checked={mode === m} onChange={() => setMode(m)} />
          <span>
            {title}
            {sub && <div className="dim small">{sub}</div>}
          </span>
        </label>
      ))}
      {mode !== "local" && (
        <input
          className="field"
          style={{ marginLeft: 28, width: "calc(100% - 28px)" }}
          placeholder={mode === "github" ? "Repository name" : "git@github.com:you/deskprint-snapshot.git"}
          value={value}
          onChange={(e) => setValue(e.target.value)}
        />
      )}
      <div className="row between" style={{ marginTop: 16 }}>
        <span>Auto-snapshot every 6 hours</span>
        <Toggle checked={schedule} onChange={setSchedule} />
      </div>
      <button className="primary wide" style={{ marginTop: 20 }} disabled={busy} onClick={setup}>
        {busy ? "Setting up…" : "Set up & take first snapshot"}
      </button>
      {status && <pre className="log" style={{ marginTop: 16 }}>{status}</pre>}
    </div>
  );
}


function StorageBars({ storage }: { storage: Record<string, number> }) {
  const entries = Object.entries(storage).filter(([, v]) => v > 0);
  const total = entries.reduce((a, [, v]) => a + v, 0) || 1;
  if (entries.length === 0) return null;
  return (
    <div className="storage">
      <div className="storage-bar">
        {entries.map(([k, v], i) => (
          <div
            key={k}
            className={`storage-seg seg-${i % 5}`}
            style={{ width: `${(v / total) * 100}%` }}
            title={`${k}: ${humanSize(v)}`}
          />
        ))}
      </div>
      <div className="faint small">
        {entries.map(([k, v]) => `${k} ${humanSize(v)}`).join(" · ")}
      </div>
    </div>
  );
}
