#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[1/4] Installing system packages (scrcpy, v4l2loopback-dkms, adb)..."
sudo apt update
sudo apt install -y scrcpy v4l2loopback-dkms adb

echo "[2/4] Configuring and loading v4l2loopback kernel module..."
echo "v4l2loopback" | sudo tee /etc/modules-load.d/v4l2loopback.conf >/dev/null
echo 'options v4l2loopback exclusive_caps=1 video_nr=10 card_label="Phone Webcam"' \
    | sudo tee /etc/modprobe.d/v4l2loopback.conf >/dev/null
sudo modprobe -r v4l2loopback 2>/dev/null || true
sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label="Phone Webcam"

echo "[3/4] Setting up Python virtual environment and installing phonecam..."
cd "$PROJECT_DIR"
if command -v uv >/dev/null 2>&1; then
    uv venv .venv --allow-existing
    uv pip install --python .venv/bin/python -e ".[dev]"
else
    python3 -m venv .venv
    .venv/bin/pip install -e ".[dev]"
fi

mkdir -p "$HOME/.local/bin"
ln -sf "$PROJECT_DIR/.venv/bin/phonecam" "$HOME/.local/bin/phonecam"
ln -sf "$PROJECT_DIR/.venv/bin/phonecam-gui" "$HOME/.local/bin/phonecam-gui"

echo "[4/4] Installing desktop launcher..."
mkdir -p "$HOME/.local/share/applications"
sed "s|^Exec=phonecam-gui$|Exec=$HOME/.local/bin/phonecam-gui|" \
    "$PROJECT_DIR/packaging/phonecam.desktop" \
    > "$HOME/.local/share/applications/phonecam.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo ""
echo "Setup complete!"
echo "Launch 'PhoneCam' from your Kubuntu Application Launcher, or run:"
echo "  phonecam-gui   (desktop app)"
echo "  phonecam       (CLI)"
