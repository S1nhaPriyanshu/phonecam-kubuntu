# Architecture

PhoneCam is structured as a modular Python package (`phonecam/`) with a Typer CLI, a PyQt6 desktop/tray application, and a one-command setup script for Kubuntu/Ubuntu.

## Project Layout

```text
.
├── packaging/
│   └── phonecam.desktop       # XDG desktop entry for Kubuntu Application Launcher
├── phonecam/
│   ├── __init__.py
│   ├── adb_utils.py           # `adb devices -l` parsing & device selection
│   ├── v4l2_utils.py          # `/sys/class/video4linux` scanning & loopback detection
│   ├── runner.py              # Background `scrcpy` lifecycle, PID/state & log files
│   ├── system_setup.py        # Readiness checks, `pkexec` setup, user preferences
│   ├── cli.py                 # Typer CLI (`phonecam`)
│   └── gui.py                 # PyQt6 desktop window & KDE system tray (`phonecam-gui`)
├── tests/
│   └── test_phonecam.py       # Unit tests (mocked subprocess & sysfs fixtures)
├── docs/
│   └── ARCHITECTURE.md
├── pyproject.toml
├── setup.sh
├── LICENSE
└── README.md
```

## Runtime Data Locations

- **Preferences:** `~/.config/phonecam/config.json` (facing, resolution, FPS, orientation, preview)
- **Active stream state:** `~/.local/state/phonecam/state.json` (PID, serial, device, stream params)
- **Stream logs:** `~/.local/state/phonecam/phonecam.log`

## Module Responsibilities

- **`adb_utils.py`**: Discovers connected Android devices via `adb devices -l`, distinguishes `device`, `unauthorized`, and offline states, and surfaces actionable error messages.
- **`v4l2_utils.py`**: Scans `/sys/class/video4linux/video*/` to locate `v4l2loopback` virtual cameras without colliding with built-in laptop webcams (`/dev/video0`, `/dev/video1`).
- **`runner.py`**: Builds the `scrcpy` command (`--video-source=camera`, `--v4l2-sink=...`, `--no-audio`, `--no-window`), launches it detached in a new session, verifies it does not exit immediately, and cleans up stale PID state files.
- **`system_setup.py`**: Checks whether `adb`, `scrcpy`, and a `v4l2loopback` device are present, builds a `pkexec` command for graphical privilege elevation on Kubuntu, and persists user preferences.
- **`gui.py`**: Polls device/stream state every 2.5 seconds, displays a one-click **Setup System…** banner when dependencies are missing, and minimizes to the KDE system tray when closed while streaming.

## Running Tests

```bash
.venv/bin/pytest -v
```
