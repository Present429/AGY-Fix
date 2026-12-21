<div align="center">

<img src="assets/agyfix_256.png" alt="AGY Fix Logo" width="96" />

# AGY Fix

**A Local Windows Compatibility Repair Tool for Antigravity**

[![Version](https://img.shields.io/badge/version-1.0.0-2563eb.svg)](../../releases/tag/v1.0.0)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0f172a.svg)](#download)
[![License](https://img.shields.io/badge/license-GPL--3.0-10b981.svg)](LICENSE)

[简体中文](README.md) · **English**

</div>

---

> [!IMPORTANT]
> AGY Fix is an independent, third-party open-source tool. It is **not affiliated with Google LLC, Alphabet Inc., or Microsoft Corporation**, and is provided solely for personal study, research, and compatibility debugging. It modifies local program files directly and does **not** guarantee against server-side restrictions or account bans. Please read the full [Disclaimer (v2)](DISCLAIMER_EN.md) ([中文](DISCLAIMER.md)) before use.

## Overview

**AGY Fix** is a lightweight, local-only Windows desktop utility (Python standard library + Tkinter + Pillow rendering) that detects, repairs, and reversibly rolls back local eligibility/authorization gates across Antigravity components.

## Download

Grab the latest binaries from [**Releases v1.0.0**](../../releases/tag/v1.0.0):

| Package | File | Size | Notes |
|---|---|---|---|
| **Installer (Recommended)** | `AGYFix-Setup-1.0.0.exe` | ~18.0 MB | Inno Setup 7 wizard with Chinese/English selection, custom install folder (auto-creates an `AGY Fix` subfolder when needed), multi-DPI artwork, fast-launch unextracted layout, Start Menu / optional Desktop shortcuts, and clean uninstaller |
| **Portable** | `AGY Fix.exe` | ~21.8 MB | Single-file executable, no installation required |

> Note: Unsigned PyInstaller executables may trigger heuristic false positives in some antivirus products. You can verify the SHA256 hashes on the Release page or run directly from source: `python src/AGYFix.py`.

## Key Features

- **4 Supported Targets with Auto-Discovery**:
  | Target | File | Mechanism |
  |---|---|---|
  | Antigravity Manager | `resources\bin\language_server.exe` | 3 x64 static gate variants + Go `pclntab` **dynamic gate engine** |
  | Antigravity CLI | `~/.gemini/bin/agy.exe` | 2 x64 static gate variants + string xref **dynamic gate engine** |
  | Antigravity IDE | `…\Antigravity IDE\resources\app\out\main.js` | JS text rule (`isGoogleInternal → true`) |
  | VS Code Extension | `google.google-antigravity-*\extension.js` | 3 auto-selected rule sets (legacy / 1.14+ literal / identifier-agnostic generic fallback with `.agybak` dual guard) |
- **Three-Tier Safe Rollback & Restore All**:
  1. **Tier 1**: Full `.agybak` backup restore (rejects patched backups and checks binary size match to avoid downgrading updated targets)
  2. **Tier 2**: Lightweight plain-JSON Undo Journal (`%APPDATA%\.agyfix\undo\<target>.json`) with `before/after` SHA256 verification for bit-exact recovery even when `.agybak` is missing or overwritten
  3. **Tier 3**: Explicitly confirmed best-effort reverse unpatch (`agy` inline gate & VS Code injected guards are reversible; `manager` refuses blind reversal since overwritten `je rel8` displacement bytes are lost)
- **External Rules (`rules.json`)**: Load additional binary gates or JS rules from `%APPDATA%\.agyfix\rules.json` (`agyfix-rules-1` schema), with optional `https://` remote update support (≤1 MB, validated before atomic write).
- **Modern HiDPI Bilingual UI**:
  - Instant **Simplified Chinese / English** and **Light / Dark / System** theme switching
  - Per-Monitor DPI scaling (100%–250%), PIL 4× supersampled rounded corners, responsive narrow-window wrapping
  - Scrollable Settings dialog with `ⓘ` hover tooltips: language, theme, `rules_url` management, startup auto-scan, remember window geometry, dynamic engine toggle, auto-kill locking process option, Undo Journal toggle, reset custom paths, and network timeout
- **Fast Startup & Single-Instance Guard**: Win32 named mutex (re-launching focuses the existing window), parallel per-card progressive scanning, zero-copy `mmap` scanning for large binaries, persisted `agy` version cache, and `numpy`-free lean builds.
- **Network Check & Diagnostics**: Probes 4 Google endpoints over TLS to separate patch issues from proxy/network issues, with one-click diagnostics copy.
- **Comprehensive Disclaimer (v2)**: 12 formal sections in both English and Chinese; first-run scroll-to-agree consent gate.

## External Rules Schema (`rules.json`)

```json
{
  "$schema": "agyfix-rules-1",
  "binary_gates": [
    {
      "target": "manager",
      "name": "Example gate",
      "sig": "\\x80\\x78\\x08\\x00\\x74.",
      "patched": "\\xc6\\x40\\x08\\x01\\x90\\x90",
      "fix": "c64008019090",
      "offset": 0
    }
  ],
  "js_rules": [
    {
      "target": "vscode",
      "name": "Example JS rule",
      "pat": "ANCHOR_REGEX",
      "done": "PATCHED_MARKER",
      "repl": "REPLACEMENT_TEXT",
      "keep_anchor": false
    }
  ]
}
```

## Project Layout

```text
AGY-Fix/
├─ src/AGYFix.py               Single-file Tkinter application
├─ assets/                     HD icons & brand assets (agyfix.ico / agyfix_512/256/40.png)
├─ build_config/               PyInstaller specs & version_info.txt
├─ installer/                  Inno Setup 7 script, bilingual disclaimers & images/ multi-DPI assets
├─ tests/test_core.py          Core logic tests (headless, no GUI)
├─ build_installer.ps1         One-click build script (portable + onedir + installer)
├─ DISCLAIMER.md / DISCLAIMER_EN.md
├─ LICENSE                     GPL-3.0
└─ README.md / README_EN.md
```

## Run & Build from Source

Releases are standalone and require none of the tools below; the commands here are only for running from source or rebuilding the packages.

```powershell
# Run from source (requires Python with Tkinter and Pillow)
python src/AGYFix.py

# Optional flags
python src/AGYFix.py --lang en
python src/AGYFix.py --version

# Run headless core regression tests
python tests/test_core.py

# Build portable exe + fast-launch bundle + Inno Setup installer
.\build_installer.ps1
```

## License & Attributions

Distributed under **GNU GPL-3.0** — see [LICENSE](LICENSE). Signature rules and locating concepts are credited to:
- `AvenCores/open-antigravity-patcher` (GPL-3.0)
- `QNIX-Dev/eligibility-antigravity-patcher` (MIT)

## Disclaimer

Using this software constitutes acceptance of [DISCLAIMER_EN.md](DISCLAIMER_EN.md) ([中文](DISCLAIMER.md)). Provided free of charge, "AS IS", without warranty of any kind, at your own risk.
