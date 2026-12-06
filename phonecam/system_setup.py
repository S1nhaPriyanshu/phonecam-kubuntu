"""System readiness checks, pkexec setup, and user preferences for Kubuntu."""

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess

from phonecam.v4l2_utils import SYS_V4L2_DIR, list_video_devices

DEFAULT_CONFIG_DIR = Path(
    os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")
) / "phonecam"


@dataclass(frozen=True)
class SystemStatus:
    """Represents whether required tools and v4l2loopback are ready."""

    has_adb: bool
    has_scrcpy: bool
    loopback_device: str | None

    @property
    def is_ready(self) -> bool:
        return self.has_adb and self.has_scrcpy and self.loopback_device is not None


@dataclass
class UserPreferences:
    """Persisted GUI/CLI webcam preferences."""

    facing: str = "front"
    size: str = "1920x1080"
    fps: int = 30
    orientation: str | None = None
    preview: bool = False


def check_system_readiness(sys_dir: Path = SYS_V4L2_DIR) -> SystemStatus:
    """Check whether adb, scrcpy, and a v4l2loopback device are available."""
    has_adb = shutil.which("adb") is not None
    has_scrcpy = shutil.which("scrcpy") is not None
    loopbacks = [d for d in list_video_devices(sys_dir=sys_dir) if d.is_loopback]
    loopback_device = loopbacks[0].path if loopbacks else None
    return SystemStatus(
        has_adb=has_adb,
        has_scrcpy=has_scrcpy,
        loopback_device=loopback_device,
    )


def build_pkexec_setup_command(
    install_packages: bool = True,
    persist_module: bool = True,
) -> list[str]:
    """Build a pkexec command to install dependencies and load v4l2loopback."""
    steps: list[str] = []
    if install_packages:
        steps.append("apt-get update && apt-get install -y scrcpy v4l2loopback-dkms adb")
    if persist_module:
        steps.append('echo "v4l2loopback" > /etc/modules-load.d/v4l2loopback.conf')
        steps.append(
            "echo 'options v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Webcam\"' "
            "> /etc/modprobe.d/v4l2loopback.conf"
        )
    steps.append("modprobe -r v4l2loopback 2>/dev/null || true")
    steps.append(
        'modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label="Phone Webcam"'
    )
    script = " && ".join(steps)
    pkexec_bin = shutil.which("pkexec") or "pkexec"
    return [pkexec_bin, "bash", "-c", script]


def run_pkexec_setup(status: SystemStatus) -> tuple[bool, str]:
    """Run graphical privilege elevation to install missing deps and load v4l2loopback."""
    need_packages = not (status.has_adb and status.has_scrcpy)
    cmd = build_pkexec_setup_command(install_packages=need_packages, persist_module=True)
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode == 0:
        return True, "System setup completed successfully."
    msg = result.stderr.strip() or result.stdout.strip() or f"Exited with code {result.returncode}"
    return False, msg


def load_preferences(config_dir: Path = DEFAULT_CONFIG_DIR) -> UserPreferences:
    """Load saved UserPreferences, returning defaults if missing or invalid."""
    cfg_file = config_dir / "config.json"
    if not cfg_file.exists():
        return UserPreferences()
    try:
        data = json.loads(cfg_file.read_text(encoding="utf-8"))
        facing = data.get("facing", "front")
        if facing not in {"front", "back"}:
            facing = "front"
        return UserPreferences(
            facing=facing,
            size=str(data.get("size", "1920x1080")),
            fps=int(data.get("fps", 30)),
            orientation=data.get("orientation") or None,
            preview=bool(data.get("preview", False)),
        )
    except (OSError, ValueError, TypeError):
        return UserPreferences()


def save_preferences(
    prefs: UserPreferences,
    config_dir: Path = DEFAULT_CONFIG_DIR,
) -> None:
    """Persist UserPreferences to disk."""
    config_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = config_dir / "config.json"
    cfg_file.write_text(json.dumps(asdict(prefs), indent=2), encoding="utf-8")
