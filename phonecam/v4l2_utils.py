"""V4L2 loopback virtual camera discovery helpers."""

from dataclasses import dataclass
from pathlib import Path


SYS_V4L2_DIR = Path("/sys/class/video4linux")


@dataclass(frozen=True)
class VideoDevice:
    """Represents a V4L2 video device node."""

    path: str
    name: str
    is_loopback: bool


def _is_loopback_name(name: str) -> bool:
    lowered = name.lower()
    return (
        "v4l2loopback" in lowered
        or "phone webcam" in lowered
        or "loopback" in lowered
        or "dummy video device" in lowered
    )


def list_video_devices(sys_dir: Path = SYS_V4L2_DIR) -> list[VideoDevice]:
    """List available `/dev/video*` devices and identify v4l2loopback nodes."""
    if not sys_dir.exists():
        return []

    devices: list[VideoDevice] = []
    entries = sorted(
        sys_dir.iterdir(),
        key=lambda p: (
            int(p.name.removeprefix("video"))
            if p.name.startswith("video") and p.name.removeprefix("video").isdigit()
            else 9999,
            p.name,
        ),
    )
    for entry in entries:
        if not entry.name.startswith("video"):
            continue
        name_file = entry / "name"
        name = name_file.read_text(encoding="utf-8").strip() if name_file.exists() else ""
        # v4l2loopback exposes a `format` or `buffers` sysfs attribute, or matches label
        has_loopback_attr = (entry / "format").exists() or (entry / "buffers").exists()
        is_loopback = has_loopback_attr or _is_loopback_name(name)
        devices.append(
            VideoDevice(
                path=f"/dev/{entry.name}",
                name=name or "Unknown video device",
                is_loopback=is_loopback,
            )
        )
    return devices


def find_loopback_device(
    requested_device: str | None = None,
    sys_dir: Path = SYS_V4L2_DIR,
) -> VideoDevice:
    """Return the requested or auto-detected v4l2loopback device.

    Raises RuntimeError if no suitable loopback device is available.
    """
    devices = list_video_devices(sys_dir=sys_dir)
    if requested_device:
        for dev in devices:
            if dev.path == requested_device:
                return dev
        if Path(requested_device).exists():
            return VideoDevice(
                path=requested_device,
                name="Custom video device",
                is_loopback=True,
            )
        raise RuntimeError(
            f"Video device '{requested_device}' does not exist. "
            "Run `phonecam devices` to see available devices."
        )

    loopbacks = [d for d in devices if d.is_loopback]
    if not loopbacks:
        raise RuntimeError(
            "No v4l2loopback virtual camera found. Load the kernel module first:\n"
            '  sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label="Phone Webcam"'
        )
    return loopbacks[0]
