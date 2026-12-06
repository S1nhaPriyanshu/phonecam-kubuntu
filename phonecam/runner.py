"""Process management for running scrcpy camera streams in the background."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time


DEFAULT_STATE_DIR = Path(
    os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")
) / "phonecam"


@dataclass(frozen=True)
class StreamConfig:
    """Configuration for a scrcpy camera stream."""

    serial: str
    device: str
    facing: str = "back"
    size: str = "1920x1080"
    fps: int = 30
    bitrate: str = "8M"
    orientation: str | None = None
    audio: bool = False
    preview: bool = False


@dataclass(frozen=True)
class StreamState:
    """Persisted state of a running phonecam stream."""

    pid: int
    serial: str
    device: str
    facing: str
    size: str
    fps: int


def ensure_scrcpy_installed() -> str:
    """Return the path to `scrcpy` or raise RuntimeError if missing."""
    scrcpy_path = shutil.which("scrcpy")
    if not scrcpy_path:
        raise RuntimeError(
            "`scrcpy` is not installed or not in PATH. "
            "Run ./setup.sh or: sudo apt install scrcpy"
        )
    return scrcpy_path


def build_scrcpy_command(config: StreamConfig, scrcpy_bin: str = "scrcpy") -> list[str]:
    """Build the `scrcpy` CLI command for camera-to-v4l2 streaming."""
    cmd = [
        scrcpy_bin,
        f"--serial={config.serial}",
        "--video-source=camera",
        f"--camera-facing={config.facing}",
        f"--camera-size={config.size}",
        f"--camera-fps={config.fps}",
        f"--video-bit-rate={config.bitrate}",
        f"--v4l2-sink={config.device}",
    ]
    if config.orientation:
        cmd.append(f"--capture-orientation={config.orientation}")
    if not config.audio:
        cmd.append("--no-audio")
    if not config.preview:
        cmd.append("--no-window")
    return cmd


def _is_pid_running(pid: int) -> bool:
    """Return True if a process with `pid` is alive and not a zombie."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    stat_path = Path(f"/proc/{pid}/stat")
    if stat_path.exists():
        try:
            content = stat_path.read_text(encoding="utf-8")
            state = content.rsplit(")", 1)[-1].strip().split()[0]
            if state == "Z":
                return False
        except (OSError, IndexError):
            pass
    return True


def _state_file(state_dir: Path) -> Path:
    return state_dir / "state.json"


def _log_file(state_dir: Path) -> Path:
    return state_dir / "phonecam.log"


def get_stream_state(state_dir: Path = DEFAULT_STATE_DIR) -> StreamState | None:
    """Return the active StreamState if running, cleaning up stale state files."""
    sf = _state_file(state_dir)
    if not sf.exists():
        return None
    try:
        data = json.loads(sf.read_text(encoding="utf-8"))
        state = StreamState(
            pid=int(data["pid"]),
            serial=str(data["serial"]),
            device=str(data["device"]),
            facing=str(data.get("facing", "back")),
            size=str(data.get("size", "1920x1080")),
            fps=int(data.get("fps", 30)),
        )
    except (OSError, ValueError, KeyError, TypeError):
        sf.unlink(missing_ok=True)
        return None

    if not _is_pid_running(state.pid):
        sf.unlink(missing_ok=True)
        return None
    return state


def start_stream(
    config: StreamConfig,
    state_dir: Path = DEFAULT_STATE_DIR,
    startup_wait_s: float = 0.8,
) -> StreamState:
    """Launch `scrcpy` in the background and persist its state."""
    existing = get_stream_state(state_dir=state_dir)
    if existing is not None:
        raise RuntimeError(
            f"phonecam is already running (PID {existing.pid} on {existing.device}). "
            "Run `phonecam stop` first."
        )

    scrcpy_bin = ensure_scrcpy_installed()
    cmd = build_scrcpy_command(config, scrcpy_bin=scrcpy_bin)

    state_dir.mkdir(parents=True, exist_ok=True)
    log_path = _log_file(state_dir)

    with log_path.open("w", encoding="utf-8") as log_fp:
        proc = subprocess.Popen(
            cmd,
            stdout=log_fp,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )

    if startup_wait_s > 0:
        time.sleep(startup_wait_s)
        rc = proc.poll()
        if rc is not None:
            log_tail = ""
            if log_path.exists():
                lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
                log_tail = "\n".join(lines[-10:])
            raise RuntimeError(
                f"scrcpy exited immediately (code {rc}).\n{log_tail}".strip()
            )

    state = StreamState(
        pid=proc.pid,
        serial=config.serial,
        device=config.device,
        facing=config.facing,
        size=config.size,
        fps=config.fps,
    )
    _state_file(state_dir).write_text(
        json.dumps(
            {
                "pid": state.pid,
                "serial": state.serial,
                "device": state.device,
                "facing": state.facing,
                "size": state.size,
                "fps": state.fps,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return state


def stop_stream(state_dir: Path = DEFAULT_STATE_DIR, timeout_s: float = 3.0) -> bool:
    """Stop the running `scrcpy` stream. Returns True if a process was stopped."""
    state = get_stream_state(state_dir=state_dir)
    if state is None:
        return False

    try:
        os.kill(state.pid, signal.SIGTERM)
    except ProcessLookupError:
        _state_file(state_dir).unlink(missing_ok=True)
        return False

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if not _is_pid_running(state.pid):
            break
        time.sleep(0.1)
    else:
        try:
            os.kill(state.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    _state_file(state_dir).unlink(missing_ok=True)
    return True
