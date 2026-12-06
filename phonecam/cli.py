"""Typer CLI entry point for phonecam."""

import typer
from rich.console import Console
from rich.table import Table

from phonecam.adb_utils import AdbError, list_adb_devices, select_device
from phonecam.runner import (
    DEFAULT_STATE_DIR,
    StreamConfig,
    get_stream_state,
    start_stream,
    stop_stream,
)
from phonecam.v4l2_utils import find_loopback_device, list_video_devices

out = Console()
err = Console(stderr=True)

app = typer.Typer(
    help=(
        "Use your Android phone as a USB webcam on Linux via scrcpy + v4l2loopback.\n\n"
        "Run `phonecam` with no subcommand to start streaming."
    ),
    rich_markup_mode="rich",
    add_completion=False,
    invoke_without_command=True,
    no_args_is_help=False,
)


@app.callback()
def main(
    ctx: typer.Context,
    serial: str | None = typer.Option(
        None,
        "--serial",
        envvar="PHONECAM_SERIAL",
        help="ADB serial of the phone (only needed if multiple phones are connected).",
    ),
    device: str | None = typer.Option(
        None,
        "--device",
        envvar="PHONECAM_DEVICE",
        help="Virtual camera device path (auto-detects v4l2loopback if omitted).",
    ),
    facing: str = typer.Option(
        "front",
        "--facing",
        help="Phone camera to use: 'front' or 'back'.",
    ),
    size: str = typer.Option(
        "1920x1080",
        "--size",
        help="Camera resolution, e.g. 1920x1080 or 1280x720.",
    ),
    fps: int = typer.Option(
        30,
        "--fps",
        help="Target frames per second.",
    ),
    bitrate: str = typer.Option(
        "8M",
        "--bitrate",
        help="Video bitrate passed to scrcpy (e.g. 8M, 12M).",
    ),
    orientation: str | None = typer.Option(
        None,
        "--orientation",
        help="Capture orientation: 0, 90, 180, 270, flip0, flip90, flip180, flip270.",
    ),
    audio: bool = typer.Option(
        False,
        "--audio/--no-audio",
        help="Enable or disable audio forwarding.",
    ),
    preview: bool = typer.Option(
        False,
        "--preview/--no-preview",
        help="Show a local scrcpy preview window in addition to the virtual camera.",
    ),
) -> None:
    """Start the phone webcam stream when no subcommand is given."""
    if ctx.invoked_subcommand is not None:
        return

    if facing not in {"front", "back"}:
        err.print("[red]Error:[/red] --facing must be 'front' or 'back'.")
        raise typer.Exit(code=2)

    try:
        adb_device = select_device(serial=serial)
        v4l2_device = find_loopback_device(requested_device=device)
        config = StreamConfig(
            serial=adb_device.serial,
            device=v4l2_device.path,
            facing=facing,
            size=size,
            fps=fps,
            bitrate=bitrate,
            orientation=orientation,
            audio=audio,
            preview=preview,
        )
        state = start_stream(config)
    except (AdbError, RuntimeError) as exc:
        err.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    label = adb_device.model or adb_device.serial
    out.print(
        f"[green]Phone camera is on[/green] ({label}, {state.facing} @ {state.size} {state.fps}fps)."
    )
    out.print(
        f"Pick [bold]{v4l2_device.name}[/bold] ([cyan]{v4l2_device.path}[/cyan]) in your video app."
    )
    out.print("Stop it anytime with: [bold]phonecam stop[/bold]")


@app.command()
def stop() -> None:
    """Stop the running phone webcam stream."""
    if stop_stream():
        out.print("[green]Phone camera stopped.[/green]")
    else:
        out.print("Phone camera is not running.")


@app.command()
def status() -> None:
    """Show whether the phone webcam stream is currently running."""
    state = get_stream_state()
    if state is None:
        out.print("Phone camera is [yellow]stopped[/yellow].")
        return

    out.print(
        f"Phone camera is [green]running[/green] "
        f"(PID {state.pid}, phone {state.serial}, {state.facing} @ {state.size} {state.fps}fps -> {state.device})."
    )
    out.print(f"Logs: {DEFAULT_STATE_DIR / 'phonecam.log'}")


@app.command()
def devices() -> None:
    """List connected Android phones and V4L2 video devices."""
    video_table = Table(title="V4L2 Video Devices")
    video_table.add_column("Device", style="cyan")
    video_table.add_column("Name")
    video_table.add_column("Loopback", style="green")
    for vdev in list_video_devices():
        video_table.add_row(vdev.path, vdev.name, "yes" if vdev.is_loopback else "no")
    out.print(video_table)

    adb_table = Table(title="ADB Devices")
    adb_table.add_column("Serial", style="cyan")
    adb_table.add_column("State")
    adb_table.add_column("Model")
    try:
        for adev in list_adb_devices():
            adb_table.add_row(adev.serial, adev.state, adev.model or "-")
    except AdbError as exc:
        err.print(f"[yellow]ADB warning:[/yellow] {exc}")
        return
    out.print(adb_table)


@app.command()
def gui() -> None:
    """Launch the PhoneCam desktop application."""
    from phonecam.gui import main as gui_main

    gui_main()


if __name__ == "__main__":
    app()
