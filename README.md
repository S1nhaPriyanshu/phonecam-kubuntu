# PhoneCam — Android USB Webcam for Kubuntu & Ubuntu

Turn any **Android 12+** phone into a plug-and-play USB webcam for **Discord, Zoom, Google Meet, OBS Studio, Chrome, and Firefox** on Kubuntu/Ubuntu Linux—with a native Qt6 desktop & KDE system tray app, a clean CLI, and **no third-party Android app required**.

---

## Why PhoneCam?

- **No Android app required:** Uses `scrcpy --video-source=camera` over USB (`adb`) and streams directly into a Linux `v4l2loopback` virtual camera.
- **USB, not Wi-Fi:** Low latency, no network setup, and charges your phone while in use.
- **Ready for Discord & Browsers:** Configures `v4l2loopback` with `exclusive_caps=1`, which Chromium/Electron apps (Discord, Chrome, Meet, Slack) require to recognize virtual cameras.
- **Desktop App + CLI:** Launch from the Kubuntu Application Launcher (**PhoneCam**), control from the system tray, or script it via `phonecam`.

---

## Requirements

- **PC:** Kubuntu / Ubuntu (22.04+ or newer) with `scrcpy` (v2.2+, `apt` installs 3.x), `adb`, and `v4l2loopback-dkms`.
- **Phone:** Android 12 or newer (required for `scrcpy` camera mirroring) with **USB debugging** enabled.
- **Cable:** A data-capable USB cable.

---

## Installation

```bash
git clone https://github.com/S1nhaPriyanshu/phonecam-kubuntu.git
cd phonecam-kubuntu
chmod +x setup.sh
./setup.sh
```

### What `setup.sh` does
1. Installs `scrcpy`, `v4l2loopback-dkms`, and `adb` via `apt`.
2. Writes `/etc/modules-load.d/v4l2loopback.conf` and `/etc/modprobe.d/v4l2loopback.conf` (`exclusive_caps=1 video_nr=10 card_label="Phone Webcam"`) and loads `v4l2loopback` immediately so it persists across reboots.
3. Creates a local Python `.venv`, installs `phonecam` and `phonecam-gui`, and symlinks them into `~/.local/bin/`.
4. Installs the **PhoneCam** launcher into `~/.local/share/applications/phonecam.desktop`.

> **Note:** Make sure `~/.local/bin` is in your `PATH` (standard on Kubuntu/Ubuntu). If `phonecam` is not found in a fresh terminal, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.bashrc` or `~/.zshrc`.

---

## Phone Setup (One-Time)

1. On your Android phone, open **Settings → About phone** and tap **Build number** 7 times to unlock Developer options.
2. Open **Settings → System → Developer options** and enable **USB debugging**.
3. Plug your phone into your PC via USB, unlock the screen, and when prompted with **"Allow USB debugging?"**, check **"Always allow from this computer"** and tap **Allow**.

---

## Usage

### Desktop App (`phonecam-gui`)
1. Open **PhoneCam** from the Kubuntu Application Launcher (or run `phonecam-gui` / `phonecam gui`).
2. Choose **Front Camera** (default) or **Back Camera**, resolution, FPS, and orientation.
3. Click **Start Webcam**.
4. Closing the window while streaming minimizes PhoneCam to the **KDE system tray**; right-click the tray icon to stop or quit.

### Using with Discord, Zoom, Google Meet & OBS
1. Start the stream in **PhoneCam** (`phonecam-gui` or `phonecam`).
2. Open your video app:
   - **Discord:** **Settings → Voice & Video → Camera** → select **Phone Webcam** (or **Dummy video device**).
   - **OBS Studio:** Add **Video Capture Device (V4L2)** → select **Phone Webcam**.
   - **Google Meet / Zoom / Browser:** Pick **Phone Webcam** in camera settings.
3. If an app was already open before `v4l2loopback` was loaded for the first time, restart that app so it refreshes its camera list.

### CLI (`phonecam`)

```bash
phonecam                             # Start front camera (1920x1080 @ 30fps)
phonecam --facing back               # Use rear camera
phonecam --size 1280x720 --fps 60    # 720p at 60 FPS
phonecam --orientation 90            # Rotate capture (0, 90, 180, 270, flip0, etc.)
phonecam --preview                   # Show a local scrcpy preview window
phonecam status                      # Check whether the stream is running
phonecam stop                        # Stop the webcam stream
phonecam devices                     # List V4L2 video devices and ADB phones
phonecam gui                         # Launch the desktop app
```

| Option | Default | Description |
| --- | --- | --- |
| `--serial` | Auto | ADB serial (`PHONECAM_SERIAL` env var also supported) |
| `--device` | Auto-detected | Virtual camera device path (`PHONECAM_DEVICE` env var also supported) |
| `--facing` | `front` | Phone camera to use: `front` or `back` |
| `--size` | `1920x1080` | Capture resolution (`1920x1080`, `1280x720`, `854x480`, etc.) |
| `--fps` | `30` | Target frame rate |
| `--bitrate` | `8M` | Video bitrate passed to `scrcpy` |
| `--orientation` | `None` | Capture orientation (`0`, `90`, `180`, `270`, `flip0`, `flip90`, `flip180`, `flip270`) |
| `--audio / --no-audio` | `--no-audio` | Forward phone microphone audio |
| `--preview / --no-preview` | `--no-preview` | Show a local `scrcpy` preview window |

---

## Troubleshooting

- **"Unauthorized" phone status:** Unlock your phone and tap **Allow** on the *"Allow USB debugging?"* dialog. If no dialog appears, unplug/replug the USB cable or toggle USB debugging off and on.
- **Discord / Chrome doesn't show the camera:** Verify `v4l2loopback` was loaded with `exclusive_caps=1`:
  ```bash
  sudo modprobe -r v4l2loopback
  sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label="Phone Webcam"
  ```
  Then restart Discord or your browser.
- **Sideways or mirrored video:** Set `--orientation 90` / `270` / `flip0` in the CLI or **Orientation** dropdown in the GUI.
- **Stream logs:** Inspect `~/.local/state/phonecam/phonecam.log` for detailed `scrcpy` output.

---

## Uninstall

```bash
phonecam stop 2>/dev/null || true
rm -f ~/.local/bin/phonecam ~/.local/bin/phonecam-gui ~/.local/share/applications/phonecam.desktop
sudo rm -f /etc/modules-load.d/v4l2loopback.conf /etc/modprobe.d/v4l2loopback.conf
```

---

## Architecture & Development

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module details and testing instructions.

```bash
.venv/bin/pytest -v
```
