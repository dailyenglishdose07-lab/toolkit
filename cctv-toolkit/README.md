# CCTV Toolkit — Authorized Camera Console

Cross-platform (Windows / Linux) desktop app for managing and viewing CCTV cameras
you own or are explicitly authorized to access: a live dashboard, camera inventory
with connection testing, LAN-only discovery, snapshots, and local recording.

> Scope: this build is for authorized cameras only. It does not contain credential
> attack features, brute-forcing, or internet-wide camera harvesting.

## Features

- **Live Dashboard** — multi-camera grid (configurable columns/rows), automatic
  reconnect, per-camera Snapshot (JPEG) and Record (MP4) controls.
- **Cameras** — add / edit / delete cameras, credential-encoded RTSP or HTTP URLs,
  TCP/UDP transport, per-camera "Test connection" showing resolution and FPS.
- **LAN Discovery** — ONVIF WS-Discovery (multicast) and a local `/24` RTSP port 554
  probe. Results can be added straight to the camera inventory.
- **Public Streams** — a curated list of intentionally-public streams, each
  verified reachable on 2026-12-24 from the build device. Country filter dropdown,
  a live "Re-verify all" that re-checks every entry on your machine and reports the
  real resolution and frame rate (LIVE/DEAD per row), and add-to-cameras for
  streaming. Dead entries are marked, never silently kept.
- **Internet Search** — optional Shodan search (your own API key) to find cameras
  exposed on the public internet; results can be added to the inventory. Supports
  Shodan query syntax: filter by country (`country:DE port:554`), exclude a country
  (`-country:AE port:554`), search by product (`product:Hikvision`).
- **Credential checks** — for any camera in the inventory: a built-in list of common
  factory-default logins, or a custom `user:password` list (up to 50 pairs), tested
  one pair at a time against the selected camera and stopped at the first success.
- **Settings** — snapshot/recording folders, grid size, reconnect delay, discovery
  timeout, Shodan API key, optional password/key saving.
- **Storage** — `config/cameras.json` next to the app (or next to the `.exe` when
  frozen); `snapshots/` and `recordings/` folders are created on demand.

## Requirements

- Python 3.10+ (tested syntax on 3.14; PyQt6 needs 3.9+)
- Windows 10/11 or a modern Linux desktop
- Dependencies: `PyQt6>=6.5`, `opencv-python>=4.8`, `numpy>=1.24` (see `requirements.txt`)

## Run from source

Windows (PowerShell or cmd):

```bat
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

Linux:

```bash
sudo apt install python3-venv libegl1 libxcb-cursor0 libxkbcommon-x11-0 libxcb-xinerama0
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

## Build a standalone executable (on your laptop)

PyInstaller builds for the OS it runs on, so build the Windows `.exe` on Windows
and the Linux binary on Linux.

### Windows `.exe`

Run `build_windows.bat` from the project folder (double-click or from cmd):

```bat
build_windows.bat
```

It creates `.venv`, installs `requirements.txt` plus PyInstaller, and produces:

```
dist\CCTV-Toolkit.exe
```

`CCTV-Toolkit.exe` is a single-file windowed executable. Config, snapshots, and
recordings are written beside the exe.

Manual equivalent:

```bat
py -3 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt "pyinstaller>=6.0"
pyinstaller --noconfirm --clean cctv-toolkit.spec
```

### Linux binary

```bash
chmod +x build_linux.sh
./build_linux.sh
# result: dist/CCTV-Toolkit
```

### Build the exe without a Windows machine (GitHub Actions)

If you have no Windows PC at hand, push this folder to GitHub and let GitHub's
free Windows runner build the exe:

1. Create a GitHub repository and upload the contents of this `cctv-toolkit/`
   folder as the repository (the `.github/workflows/build-windows.yml` workflow
   is already inside this folder).
2. On push to `main` (or from the Actions tab → “Build CCTV-Toolkit exe” →
   “Run workflow”), the workflow installs dependencies, runs the unit tests,
   builds with PyInstaller, and uploads `CCTV-Toolkit.exe`.
3. Download the artifact from the workflow run page — that file is the app.

This is useful when the app was developed on a phone or a Linux machine and no
Windows computer is available: PyInstaller cannot cross-compile from Linux to
Windows, so a Windows runner is required.

## Project layout

```
cctv-toolkit/
├── main.py                   entry point
├── cctv-toolkit.spec         PyInstaller one-file spec
├── build_windows.bat         Windows build script
├── build_linux.sh            Linux build script
├── requirements.txt
├── core/
│   ├── models.py             Camera, AppSettings, AppConfig
│   ├── storage.py            atomic JSON config load/save
│   ├── discovery.py          ONVIF WS-Discovery + LAN RTSP probe
│   ├── probe.py              one-frame stream test (resolution/FPS)
│   └── stream_worker.py      QThread RTSP reader, snapshot, MP4 recording
├── ui/
│   ├── theme.py              dark QSS theme + status colors
│   ├── main_window.py        sidebar + stacked pages
│   ├── dashboard_page.py     live grid and stream lifecycle
│   ├── stream_tile.py        single camera tile
│   ├── cameras_page.py       inventory table
│   ├── camera_dialog.py      add/edit dialog + connection test
│   ├── discovery_page.py     LAN discovery UI
│   └── settings_page.py      settings UI
└── tests/test_core.py        pure-Python unit tests
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Notes / known constraints

- Streaming uses OpenCV + FFmpeg; configure the camera for H.264/H.265 RTSP.
  If a camera only offers MJPEG, try its HTTP stream path.
- ONVIF discovery requires the camera and laptop on the same LAN and multicast
  not blocked by the router/firewall. Many cameras need ONVIF enabled in settings.
- Credentials in `config/cameras.json` are plain text when "Remember passwords"
  is enabled; disable it on shared machines.
- If the exe is blocked by SmartScreen, it is unsigned; choose "More info → Run anyway".
- If the Windows exe hits a missing DLL, rebuild from an up-to-date
  `opencv-python` wheel on the same Windows version you run it on.
