"""Unit tests for phonecam."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from phonecam.adb_utils import AdbDevice, AdbError, parse_adb_devices, select_device
from phonecam.runner import (
    StreamConfig,
    build_scrcpy_command,
    get_stream_state,
    start_stream,
    stop_stream,
)
from phonecam.system_setup import (
    UserPreferences,
    build_pkexec_setup_command,
    check_system_readiness,
    load_preferences,
    save_preferences,
)
from phonecam.v4l2_utils import find_loopback_device, list_video_devices


def test_parse_adb_devices():
    sample = (
        "List of devices attached\n"
        "ZY22JXYZ123\tdevice usb:1-9 product:eqs model:motorola_edge_70_pro device:eqs\n"
        "ABC999\tunauthorized usb:1-3\n"
        "\n"
    )
    devices = parse_adb_devices(sample)
    assert devices == [
        AdbDevice(serial="ZY22JXYZ123", state="device", model="motorola edge 70 pro"),
        AdbDevice(serial="ABC999", state="unauthorized", model=None),
    ]


def test_select_device_single_ready():
    with patch(
        "phonecam.adb_utils.list_adb_devices",
        return_value=[AdbDevice(serial="SER1", state="device", model="Pixel")],
    ):
        dev = select_device()
        assert dev.serial == "SER1"


def test_select_device_unauthorized_raises():
    with patch(
        "phonecam.adb_utils.list_adb_devices",
        return_value=[AdbDevice(serial="SER1", state="unauthorized")],
    ):
        with pytest.raises(AdbError, match="unauthorized"):
            select_device()


def test_select_device_multiple_requires_serial():
    with patch(
        "phonecam.adb_utils.list_adb_devices",
        return_value=[
            AdbDevice(serial="SER1", state="device", model="Phone A"),
            AdbDevice(serial="SER2", state="device", model="Phone B"),
        ],
    ):
        with pytest.raises(AdbError, match="Multiple phones connected"):
            select_device()
        assert select_device(serial="SER2").serial == "SER2"


def test_v4l2_auto_detect(tmp_path: Path):
    v0 = tmp_path / "video0"
    v0.mkdir()
    (v0 / "name").write_text("HP True Vision FHD Camera", encoding="utf-8")

    v10 = tmp_path / "video10"
    v10.mkdir()
    (v10 / "name").write_text("Phone Webcam", encoding="utf-8")
    (v10 / "format").write_text("YU12", encoding="utf-8")

    devices = list_video_devices(sys_dir=tmp_path)
    assert len(devices) == 2
    assert devices[0].is_loopback is False
    assert devices[1].path == "/dev/video10"
    assert devices[1].is_loopback is True

    chosen = find_loopback_device(sys_dir=tmp_path)
    assert chosen.path == "/dev/video10"


def test_v4l2_missing_loopback_raises(tmp_path: Path):
    v0 = tmp_path / "video0"
    v0.mkdir()
    (v0 / "name").write_text("HP True Vision FHD Camera", encoding="utf-8")

    with pytest.raises(RuntimeError, match="No v4l2loopback virtual camera found"):
        find_loopback_device(sys_dir=tmp_path)


def test_build_scrcpy_command():
    cfg = StreamConfig(
        serial="SER1",
        device="/dev/video10",
        facing="front",
        size="1280x720",
        fps=60,
        bitrate="10M",
        orientation="90",
        audio=False,
        preview=False,
    )
    cmd = build_scrcpy_command(cfg, scrcpy_bin="/usr/bin/scrcpy")
    assert cmd == [
        "/usr/bin/scrcpy",
        "--serial=SER1",
        "--video-source=camera",
        "--camera-facing=front",
        "--camera-size=1280x720",
        "--camera-fps=60",
        "--video-bit-rate=10M",
        "--v4l2-sink=/dev/video10",
        "--capture-orientation=90",
        "--no-audio",
        "--no-window",
    ]


def test_stream_lifecycle(tmp_path: Path):
    cfg = StreamConfig(serial="SER1", device="/dev/video10")
    mock_proc = MagicMock()
    mock_proc.pid = 424242
    mock_proc.poll.return_value = None

    with (
        patch("phonecam.runner.ensure_scrcpy_installed", return_value="/usr/bin/scrcpy"),
        patch("phonecam.runner.subprocess.Popen", return_value=mock_proc),
        patch("phonecam.runner._is_pid_running", side_effect=[True, True, False]),
        patch("phonecam.runner.os.kill") as mock_kill,
    ):
        state = start_stream(cfg, state_dir=tmp_path, startup_wait_s=0.0)
        assert state.pid == 424242
        assert (tmp_path / "state.json").exists()

        loaded = get_stream_state(state_dir=tmp_path)
        assert loaded is not None
        assert loaded.device == "/dev/video10"

        stopped = stop_stream(state_dir=tmp_path)
        assert stopped is True
        mock_kill.assert_called_once()
        assert not (tmp_path / "state.json").exists()


def test_stale_state_cleaned(tmp_path: Path):
    (tmp_path / "state.json").write_text(
        json.dumps({"pid": 999999, "serial": "SER1", "device": "/dev/video10"}),
        encoding="utf-8",
    )
    with patch("phonecam.runner._is_pid_running", return_value=False):
        assert get_stream_state(state_dir=tmp_path) is None
    assert not (tmp_path / "state.json").exists()


def test_preferences_roundtrip(tmp_path: Path):
    prefs = UserPreferences(
        facing="back",
        size="1280x720",
        fps=60,
        orientation="90",
        preview=True,
    )
    save_preferences(prefs, config_dir=tmp_path)
    loaded = load_preferences(config_dir=tmp_path)
    assert loaded == prefs


def test_check_system_readiness(tmp_path: Path):
    v10 = tmp_path / "video10"
    v10.mkdir()
    (v10 / "name").write_text("Phone Webcam", encoding="utf-8")
    (v10 / "format").write_text("YU12", encoding="utf-8")

    with patch("phonecam.system_setup.shutil.which", side_effect=["/usr/bin/adb", "/usr/bin/scrcpy"]):
        status = check_system_readiness(sys_dir=tmp_path)
        assert status.is_ready is True
        assert status.loopback_device == "/dev/video10"


def test_build_pkexec_setup_command():
    with patch("phonecam.system_setup.shutil.which", return_value="/usr/bin/pkexec"):
        cmd = build_pkexec_setup_command(install_packages=True, persist_module=True)
        assert cmd[0] == "/usr/bin/pkexec"
        assert cmd[1:3] == ["bash", "-c"]
        assert "apt-get install -y scrcpy v4l2loopback-dkms adb" in cmd[3]
        assert "exclusive_caps=1" in cmd[3]
