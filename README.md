# PhoneCam — Android USB Webcam for Kubuntu & Ubuntu

Turn any Android 12+ phone into a plug-and-play USB webcam for **Discord, Zoom, Google Meet, OBS, Chrome, and Firefox** on Kubuntu/Ubuntu Linux—with a native Qt6 desktop & tray app, a clean CLI, and **no third-party Android app required**.

## Features

- **Zero phone app needed:** Uses `scrcpy --video-source=camera` over USB (`adb`) + `v4l2loopback`.
- **Works in Discord, Zoom, Meet, OBS & Browsers:** Configures `v4l2loopback` with `exclusive_caps=1` so Electron/Chromium apps detect it immediately.
- **Desktop App + KDE System Tray (`phonecam-gui`):** Front/Back camera toggle (defaults to **Front**), resolution (`1080p`, `720p`, `480p`), FPS (`30`/`60`), orientation, preview window, and one-click graphical `pkexec` system setup.
- **CLI (`phonecam`):** Start/stop/status/devices commands for terminal users.

## Quick Install (Any Kubuntu / Ubuntu Device)

```bash
git clone https://github.com/S1nhaPriyanshu/phonecam-kubuntu.git
cd phonecam-kubuntu
chmod +x setup.sh
./setup.sh
```

`setup.sh` will:
1. Install `scrcpy`, `v4l2loopback-dkms`, and `adb`.
2. Load `v4l2loopback` (`exclusive_caps=1`, `video_nr=10`, `card_label="Phone Webcam"`) and persist it across reboots.
3. Create a local Python `.venv`, install `phonecam` and `phonecam-gui`, and symlink them into `~/.local/bin/`.
4. Add **PhoneCam** to your Kubuntu Application Launcher.

## Usage

### Desktop App
1. Enable **USB debugging** on your Android phone (**Settings → Developer options**), plug it in via USB, and tap **Allow** on the USB debugging prompt.
2. Open **PhoneCam** from the Kubuntu Application Launcher (or run `phonecam-gui`).
3. Click **Start Webcam**.
4. In **Discord** (**Settings → Voice & Video → Camera**), **Zoom**, **Google Meet**, or **OBS**, select **Phone Webcam**.

### CLI
```bash
phonecam                 # Start front camera in the background
phonecam --facing back   # Use back camera
phonecam --size 1280x720 --fps 60
phonecam status          # Check stream status
phonecam stop            # Stop the webcam
phonecam devices         # List connected phones and V4L2 devices
phonecam gui             # Open the desktop app
```

## Troubleshooting

- **"Unauthorized" phone status:** Unlock your phone and tap **Allow** on the *"Allow USB debugging?"* popup (check *"Always allow from this computer"*).
- **Discord or browser doesn't list the camera:** Ensure `v4l2loopback` was loaded with `exclusive_caps=1` (run `./setup.sh` or click **Setup System…** in the app), and restart Discord/browser if it was opened before loading the module.
- **No `phonecam` command found:** Ensure `~/.local/bin` is in your `PATH`.

## Development

```bash
.venv/bin/pytest -v
```
