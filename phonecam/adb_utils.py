"""ADB device discovery and selection helpers."""

from dataclasses import dataclass
import shutil
import subprocess


@dataclass(frozen=True)
class AdbDevice:
    """Represents a device reported by `adb devices`."""

    serial: str
    state: str
    model: str | None = None


class AdbError(RuntimeError):
    """Raised when ADB is unavailable or device selection fails."""


def ensure_adb_installed() -> str:
    """Return the path to `adb` or raise AdbError if missing."""
    adb_path = shutil.which("adb")
    if not adb_path:
        raise AdbError(
            "`adb` is not installed or not in PATH. "
            "Run ./setup.sh or: sudo apt install adb"
        )
    return adb_path


def parse_adb_devices(output: str) -> list[AdbDevice]:
    """Parse the stdout of `adb devices -l` into AdbDevice objects."""
    devices: list[AdbDevice] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("List of devices attached") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        model = None
        for token in parts[2:]:
            if token.startswith("model:"):
                model = token.split(":", 1)[1].replace("_", " ")
                break
        devices.append(AdbDevice(serial=serial, state=state, model=model))
    return devices


def list_adb_devices() -> list[AdbDevice]:
    """Query `adb devices -l` and return discovered devices."""
    adb_path = ensure_adb_installed()
    result = subprocess.run(
        [adb_path, "devices", "-l"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        msg = result.stderr.strip() or result.stdout.strip() or "adb devices failed"
        raise AdbError(msg)
    return parse_adb_devices(result.stdout)


def select_device(serial: str | None = None) -> AdbDevice:
    """Select an authorized ADB device or raise AdbError with a clear message."""
    devices = list_adb_devices()
    if not devices:
        raise AdbError(
            "No Android phone detected over USB. "
            "Plug in your phone and enable USB debugging in Developer options."
        )

    if serial:
        matches = [d for d in devices if d.serial == serial]
        if not matches:
            available = ", ".join(d.serial for d in devices)
            raise AdbError(
                f"Phone with serial '{serial}' not found. Connected: {available}"
            )
        target = matches[0]
    else:
        ready = [d for d in devices if d.state == "device"]
        if len(ready) == 1:
            return ready[0]
        if len(ready) > 1:
            choices = ", ".join(
                f"{d.serial} ({d.model})" if d.model else d.serial for d in ready
            )
            raise AdbError(
                f"Multiple phones connected: {choices}. "
                "Specify one with --serial <serial> or PHONECAM_SERIAL."
            )
        target = devices[0]

    if target.state == "unauthorized":
        raise AdbError(
            f"Phone '{target.serial}' is unauthorized. "
            "Unlock your phone and tap 'Allow USB debugging' on the prompt."
        )
    if target.state != "device":
        raise AdbError(
            f"Phone '{target.serial}' is in state '{target.state}'. "
            "Reconnect the USB cable and ensure USB debugging is enabled."
        )
    return target
