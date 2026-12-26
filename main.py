from __future__ import annotations

import os
import signal
import sys

os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.ffmpeg*=false")

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QLinearGradient, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from hotkey_manager import GlobalHotkeyManager
from tts_engine import TTSEngine
from ui_bubble import FloatingBubbleWindow
from ui_settings import SettingsDialog
from vocab_manager import VocabManager

TARGET_PLATFORM = "Windows/macOS Desktop (Python PyQt6)"


def create_tray_icon() -> QIcon:
    """Render a crisp glowing bubble icon in-memory for the System Tray."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    grad = QLinearGradient(8, 8, 56, 56)
    grad.setColorAt(0.0, QColor(56, 189, 248))
    grad.setColorAt(1.0, QColor(99, 102, 241))

    painter.setBrush(grad)
    painter.setPen(QColor(224, 242, 254, 210))
    painter.drawRoundedRect(6, 12, 52, 40, 20, 20)

    painter.setPen(QColor(255, 255, 255))
    font = painter.font()
    font.setBold(True)
    font.setPointSize(16)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "Aa")
    painter.end()

    return QIcon(pixmap)


class VocabBubbleApp:
    """Application controller tying together Tray, Hotkeys, TTS, Bubble UI, and Settings."""

    def __init__(self) -> None:
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        self.app.setApplicationName("Floating Vocabulary Bubble")
        font_name = "SF Pro Text" if sys.platform == "darwin" else "Segoe UI"
        self.app.setFont(QFont(font_name, 10))

        self.manager = VocabManager()
        self.tts = TTSEngine()
        self.bubble = FloatingBubbleWindow(self.manager, self.tts)
        self.hotkeys = GlobalHotkeyManager()
        self._settings_dialog: SettingsDialog | None = None

        self._setup_tray()
        self._connect_signals()

        self.hotkeys.start()
        self.bubble.show()

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(create_tray_icon(), self.app)
        self.tray.setToolTip("Floating Vocabulary Bubble (Ctrl+Shift+V)")

        menu = QMenu()
        self.action_toggle = QAction("Ẩn / Hiện Bong Bóng (Ctrl+Shift+V)", menu)
        self.action_expand = QAction("Mở / Thu Gọn Thẻ Từ Vựng", menu)
        self.action_click_through = QAction("Chế độ Xuyên Chuột (Ctrl+Shift+T)", menu)
        self.action_click_through.setCheckable(True)
        self.action_click_through.setChecked(self.manager.settings.click_through)
        self.action_next = QAction("Từ Tiếp Theo", menu)
        self.action_settings = QAction("Cài Đặt & Bộ Từ Vựng...", menu)
        self.action_quit = QAction("Thoát", menu)

        menu.addAction(self.action_toggle)
        menu.addAction(self.action_expand)
        menu.addAction(self.action_click_through)
        menu.addSeparator()
        menu.addAction(self.action_next)
        menu.addAction(self.action_settings)
        menu.addSeparator()
        menu.addAction(self.action_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _connect_signals(self) -> None:
        self.action_toggle.triggered.connect(self.toggle_visibility)
        self.action_expand.triggered.connect(
            lambda: self.bubble.set_expanded(not self.bubble._is_expanded)
        )
        self.action_click_through.toggled.connect(self.bubble.set_click_through)
        self.action_next.triggered.connect(self.bubble._on_next)
        self.action_settings.triggered.connect(self.open_settings)
        self.action_quit.triggered.connect(self.quit)

        self.bubble.open_settings_requested.connect(self.open_settings)
        self.bubble.click_through_toggled.connect(self._on_click_through_changed)
        self.bubble.hide_to_tray_requested.connect(self.bubble.hide)

        self.hotkeys.toggle_visibility.connect(self.toggle_visibility)
        self.hotkeys.toggle_click_through.connect(self.toggle_click_through)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_visibility()

    def toggle_visibility(self) -> None:
        if self.bubble.isVisible():
            self.bubble.hide()
        else:
            self.bubble.show()
            self.bubble.raise_()

    def toggle_click_through(self) -> None:
        new_state = not self.manager.settings.click_through
        self.bubble.set_click_through(new_state)

    def _on_click_through_changed(self, enabled: bool) -> None:
        self.action_click_through.blockSignals(True)
        self.action_click_through.setChecked(enabled)
        self.action_click_through.blockSignals(False)
        status = "BẬT (xuyên chuột)" if enabled else "TẮT (tương tác bình thường)"
        self.tray.showMessage(
            "Floating Vocabulary Bubble",
            f"Chế độ xuyên chuột: {status}",
            QSystemTrayIcon.MessageIcon.Information,
            1800,
        )

    def open_settings(self) -> None:
        if self._settings_dialog is None:
            self._settings_dialog = SettingsDialog(self.manager)
            self._settings_dialog.settings_changed.connect(self.bubble.apply_settings)
            self._settings_dialog.vocab_updated.connect(self.bubble.refresh_current_word)
        else:
            self._settings_dialog._load_values()
        self._settings_dialog.show()
        self._settings_dialog.raise_()
        self._settings_dialog.activateWindow()

    def quit(self) -> None:
        self.hotkeys.stop()
        self.tray.hide()
        self.app.quit()

    def run(self) -> int:
        return self.app.exec()


def main() -> int:
    app = VocabBubbleApp()

    # Allow clean exit on Ctrl+C in terminal
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    sigint_timer = QTimer()
    sigint_timer.setInterval(200)
    sigint_timer.timeout.connect(lambda: None)
    sigint_timer.start()

    print("Floating Vocabulary Bubble đang chạy (trên màn hình & khay hệ thống).")
    print("Phím tắt: Ctrl+Shift+V (Ẩn/Hiện) | Ctrl+Shift+T (Xuyên chuột) | Ctrl+C để thoát.")
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
