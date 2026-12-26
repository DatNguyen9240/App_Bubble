from __future__ import annotations

from PyQt6.QtCore import QObject, pyqtSignal


class GlobalHotkeyManager(QObject):
    """Cross-platform global hotkeys using pynput."""

    toggle_visibility = pyqtSignal()
    toggle_click_through = pyqtSignal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._listener = None

    def start(self) -> bool:
        try:
            from pynput import keyboard

            hotkeys = {
                "<ctrl>+<shift>+v": self.toggle_visibility.emit,
                "<ctrl>+<shift>+t": self.toggle_click_through.emit,
            }
            self._listener = keyboard.GlobalHotKeys(hotkeys)
            self._listener.daemon = True
            self._listener.start()
            return True
        except Exception:
            return False

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
