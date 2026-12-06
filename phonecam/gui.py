"""PyQt6 desktop and system tray application for PhoneCam on Kubuntu."""

from __future__ import annotations

import sys
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QAction, QCloseEvent, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from phonecam.adb_utils import AdbDevice, AdbError, list_adb_devices
from phonecam.runner import StreamConfig, get_stream_state, start_stream, stop_stream
from phonecam.system_setup import (
    UserPreferences,
    check_system_readiness,
    load_preferences,
    run_pkexec_setup,
    save_preferences,
)
from phonecam.v4l2_utils import find_loopback_device


class PhoneCamWindow(QMainWindow):
    """Main desktop window and tray controller for PhoneCam."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PhoneCam — Android USB Webcam")
        self.setMinimumWidth(440)
        icon = QIcon.fromTheme("camera-web")
        if not icon.isNull():
            self.setWindowIcon(icon)

        self._prefs = load_preferences()
        self._devices: list[AdbDevice] = []
        self._tray: QSystemTrayIcon | None = None
        self._tray_toggle_action: QAction | None = None

        self._build_ui()
        self._setup_tray()
        self._apply_preferences(self._prefs)

        self._timer = QTimer(self)
        self._timer.setInterval(2500)
        self._timer.timeout.connect(self.refresh_status)
        self._timer.start()
        self.refresh_status()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # System setup banner (hidden when ready)
        self.setup_banner = QFrame()
        self.setup_banner.setFrameShape(QFrame.Shape.StyledPanel)
        banner_layout = QHBoxLayout(self.setup_banner)
        self.setup_label = QLabel("System dependencies or v4l2loopback missing.")
        self.setup_label.setWordWrap(True)
        self.setup_btn = QPushButton("Setup System…")
        self.setup_btn.clicked.connect(self._on_setup_system)
        banner_layout.addWidget(self.setup_label, 1)
        banner_layout.addWidget(self.setup_btn)
        layout.addWidget(self.setup_banner)

        # Phone & status group
        status_group = QGroupBox("Phone & Virtual Camera")
        status_layout = QFormLayout(status_group)

        self.phone_combo = QComboBox()
        self.phone_hint = QLabel("Checking USB devices…")
        self.phone_hint.setWordWrap(True)
        self.v4l2_label = QLabel("Checking…")
        self.stream_label = QLabel("Stopped")

        status_layout.addRow("Android Phone:", self.phone_combo)
        status_layout.addRow("ADB Status:", self.phone_hint)
        status_layout.addRow("Virtual Camera:", self.v4l2_label)
        status_layout.addRow("Stream:", self.stream_label)
        layout.addWidget(status_group)

        # Camera settings group
        settings_group = QGroupBox("Camera Settings")
        settings_layout = QFormLayout(settings_group)

        self.facing_combo = QComboBox()
        self.facing_combo.addItem("Front Camera", "front")
        self.facing_combo.addItem("Back Camera", "back")

        self.size_combo = QComboBox()
        self.size_combo.addItems(["1920x1080", "1280x720", "854x480"])

        self.fps_combo = QComboBox()
        self.fps_combo.addItem("30 FPS", 30)
        self.fps_combo.addItem("60 FPS", 60)

        self.orientation_combo = QComboBox()
        self.orientation_combo.addItem("Default (0°)", None)
        self.orientation_combo.addItem("Rotate 90°", "90")
        self.orientation_combo.addItem("Rotate 180°", "180")
        self.orientation_combo.addItem("Rotate 270°", "270")
        self.orientation_combo.addItem("Mirror (flip0)", "flip0")

        self.preview_check = QCheckBox("Show local preview window")

        settings_layout.addRow("Camera:", self.facing_combo)
        settings_layout.addRow("Resolution:", self.size_combo)
        settings_layout.addRow("Frame Rate:", self.fps_combo)
        settings_layout.addRow("Orientation:", self.orientation_combo)
        settings_layout.addRow("", self.preview_check)
        layout.addWidget(settings_group)

        # Action buttons
        btn_row = QHBoxLayout()
        self.toggle_btn = QPushButton("Start Webcam")
        self.toggle_btn.setMinimumHeight(40)
        self.toggle_btn.clicked.connect(self._on_toggle_stream)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setMinimumHeight(40)
        self.refresh_btn.clicked.connect(self.refresh_status)

        btn_row.addWidget(self.toggle_btn, 1)
        btn_row.addWidget(self.refresh_btn)
        layout.addLayout(btn_row)

        self.setCentralWidget(root)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon.fromTheme("camera-web")
        tray = QSystemTrayIcon(icon, self)
        tray.setToolTip("PhoneCam")

        menu = QMenu()
        show_action = menu.addAction("Show PhoneCam")
        show_action.triggered.connect(self._show_and_raise)

        self._tray_toggle_action = menu.addAction("Start Webcam")
        self._tray_toggle_action.triggered.connect(self._on_toggle_stream)

        menu.addSeparator()
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(self._quit_app)

        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible():
                self.hide()
            else:
                self._show_and_raise()

    def _show_and_raise(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def _quit_app(self) -> None:
        stop_stream()
        QApplication.quit()

    def _apply_preferences(self, prefs: UserPreferences) -> None:
        idx = self.facing_combo.findData(prefs.facing)
        if idx >= 0:
            self.facing_combo.setCurrentIndex(idx)
        size_idx = self.size_combo.findText(prefs.size)
        if size_idx >= 0:
            self.size_combo.setCurrentIndex(size_idx)
        fps_idx = self.fps_combo.findData(prefs.fps)
        if fps_idx >= 0:
            self.fps_combo.setCurrentIndex(fps_idx)
        ori_idx = self.orientation_combo.findData(prefs.orientation)
        if ori_idx >= 0:
            self.orientation_combo.setCurrentIndex(ori_idx)
        self.preview_check.setChecked(prefs.preview)

    def _current_preferences(self) -> UserPreferences:
        return UserPreferences(
            facing=str(self.facing_combo.currentData()),
            size=self.size_combo.currentText(),
            fps=int(self.fps_combo.currentData()),
            orientation=self.orientation_combo.currentData(),
            preview=self.preview_check.isChecked(),
        )

    def refresh_status(self) -> None:
        sys_status = check_system_readiness()
        if sys_status.is_ready:
            self.setup_banner.hide()
            self.v4l2_label.setText(sys_status.loopback_device or "Ready")
        else:
            missing: list[str] = []
            if not sys_status.has_adb:
                missing.append("adb")
            if not sys_status.has_scrcpy:
                missing.append("scrcpy")
            if sys_status.loopback_device is None:
                missing.append("v4l2loopback module")
            self.setup_label.setText(f"Missing: {', '.join(missing)}")
            self.setup_banner.show()
            self.v4l2_label.setText("Not loaded")

        selected_serial = self.phone_combo.currentData()
        self.phone_combo.clear()
        try:
            devices = list_adb_devices()
        except AdbError as exc:
            devices = []
            self.phone_hint.setText(str(exc))

        self._devices = devices
        if devices:
            for dev in devices:
                label = f"{dev.model} ({dev.serial})" if dev.model else dev.serial
                if dev.state != "device":
                    label = f"{label} [{dev.state}]"
                self.phone_combo.addItem(label, dev.serial)
            if selected_serial:
                idx = self.phone_combo.findData(selected_serial)
                if idx >= 0:
                    self.phone_combo.setCurrentIndex(idx)
            active_dev = devices[max(0, self.phone_combo.currentIndex())]
            if active_dev.state == "device":
                self.phone_hint.setText("Authorized and ready")
            elif active_dev.state == "unauthorized":
                self.phone_hint.setText(
                    "Unauthorized — unlock your phone and tap 'Allow USB debugging'."
                )
            else:
                self.phone_hint.setText(f"State: {active_dev.state}")
        elif sys_status.has_adb:
            self.phone_hint.setText(
                "No phone detected. Plug in USB and enable USB debugging."
            )

        state = get_stream_state()
        if state is not None:
            self.stream_label.setText(
                f"Running ({state.facing} @ {state.size} {state.fps}fps → {state.device})"
            )
            self.toggle_btn.setText("Stop Webcam")
            if self._tray_toggle_action:
                self._tray_toggle_action.setText("Stop Webcam")
            self._set_controls_enabled(False)
        else:
            self.stream_label.setText("Stopped")
            self.toggle_btn.setText("Start Webcam")
            if self._tray_toggle_action:
                self._tray_toggle_action.setText("Start Webcam")
            self._set_controls_enabled(True)

    def _set_controls_enabled(self, enabled: bool) -> None:
        self.phone_combo.setEnabled(enabled)
        self.facing_combo.setEnabled(enabled)
        self.size_combo.setEnabled(enabled)
        self.fps_combo.setEnabled(enabled)
        self.orientation_combo.setEnabled(enabled)
        self.preview_check.setEnabled(enabled)

    def _on_setup_system(self) -> None:
        status = check_system_readiness()
        ok, message = run_pkexec_setup(status)
        if ok:
            QMessageBox.information(self, "PhoneCam Setup", message)
        else:
            QMessageBox.warning(self, "PhoneCam Setup Failed", message)
        self.refresh_status()

    def _on_toggle_stream(self) -> None:
        if get_stream_state() is not None:
            stop_stream()
            self.refresh_status()
            return

        prefs = self._current_preferences()
        save_preferences(prefs)

        serial = self.phone_combo.currentData()
        if not serial:
            QMessageBox.warning(
                self,
                "No Phone Ready",
                "Plug in your Android phone, enable USB debugging, and authorize this PC.",
            )
            return

        matching = [d for d in self._devices if d.serial == serial]
        if matching and matching[0].state != "device":
            QMessageBox.warning(
                self,
                "Phone Not Ready",
                f"Phone is '{matching[0].state}'. Unlock your phone and tap Allow on the USB debugging prompt.",
            )
            return

        try:
            loopback = find_loopback_device()
            config = StreamConfig(
                serial=str(serial),
                device=loopback.path,
                facing=prefs.facing,
                size=prefs.size,
                fps=prefs.fps,
                orientation=prefs.orientation,
                audio=False,
                preview=prefs.preview,
            )
            start_stream(config)
        except RuntimeError as exc:
            QMessageBox.critical(self, "Failed to Start Webcam", str(exc))
        self.refresh_status()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._tray is not None and get_stream_state() is not None:
            event.ignore()
            self.hide()
            self._tray.showMessage(
                "PhoneCam",
                "Webcam is still running in the system tray.",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )
            return
        super().closeEvent(event)


def main() -> None:
    """Launch the PhoneCam Qt6 application."""
    app = QApplication(sys.argv)
    app.setApplicationName("PhoneCam")
    app.setDesktopFileName("phonecam")
    win = PhoneCamWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
