from __future__ import annotations

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QSize,
    QTimer,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QCursor
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from icons import make_chevron_icon, make_settings_icon, make_speaker_icon
from models import VocabItem
from tts_engine import TTSEngine
from vocab_manager import VocabManager


class FloatingBubbleWindow(QWidget):
    """
    Floating Vocabulary Bubble with two states:
    1. Mini Bubble / Pill (snap-to-edge, auto-dim on idle)
    2. Expanded Flashcard Popover (IPA/Pinyin, meaning, example, TTS, Next/Prev, SRS)
    """

    open_settings_requested = pyqtSignal()
    click_through_toggled = pyqtSignal(bool)
    hide_to_tray_requested = pyqtSignal()

    DRAG_THRESHOLD_PX = 5
    SNAP_MARGIN_PX = 40
    EDGE_PADDING_PX = 10

    def __init__(
        self,
        manager: VocabManager,
        tts: TTSEngine,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.manager = manager
        self.tts = tts

        self._is_expanded = False
        self._is_hovered = False
        self._is_dragging = False
        self._press_global_pos = QPoint()
        self._window_start_pos = QPoint()
        self._click_through = False

        self._init_window_flags()
        self._build_ui()
        self._setup_animations_and_timers()
        self._restore_position()
        self.refresh_current_word()
        self.apply_settings()

    def _init_window_flags(self) -> None:
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        if self.manager.settings.click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
            self._click_through = True
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)

    def _build_ui(self) -> None:
        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(20, 20, 20, 20)
        self.root_layout.setSpacing(8)
        self.root_layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)

        # --- State 1: Mini Pill ---
        self.pill_frame = QFrame()
        self.pill_frame.setObjectName("PillFrame")
        self.pill_frame.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        pill_layout = QHBoxLayout(self.pill_frame)
        pill_layout.setContentsMargins(14, 9, 14, 9)
        pill_layout.setSpacing(9)

        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #F59E0B; font-size: 11px;")

        self.pill_word_label = QLabel("stick to a routine")
        self.pill_word_label.setStyleSheet(
            "color: #F8FAFC; font-size: 14px; font-weight: 700; letter-spacing: 0.2px;"
        )

        self.pill_lang_badge = QLabel("EN")
        self.pill_lang_badge.setStyleSheet(
            """
            background-color: rgba(56, 189, 248, 0.20);
            color: #7DD3FC;
            border: 1px solid rgba(56, 189, 248, 0.45);
            border-radius: 7px;
            padding: 1px 6px;
            font-size: 10px;
            font-weight: 700;
            """
        )

        pill_layout.addWidget(self.status_dot)
        pill_layout.addWidget(self.pill_word_label)
        pill_layout.addWidget(self.pill_lang_badge)

        self.pill_frame.setStyleSheet(
            """
            QFrame#PillFrame {
                background-color: rgba(15, 23, 42, 222);
                border: 1.5px solid rgba(56, 189, 248, 0.58);
                border-radius: 20px;
            }
            QFrame#PillFrame:hover {
                border-color: rgba(125, 211, 252, 0.95);
                background-color: rgba(15, 23, 42, 242);
            }
            """
        )
        self.root_layout.addWidget(self.pill_frame, alignment=Qt.AlignmentFlag.AlignLeft)

        # --- State 2: Expanded Flashcard Popover ---
        self.card_frame = QFrame()
        self.card_frame.setObjectName("CardFrame")
        self.card_frame.setFixedWidth(400)

        self.card_frame.setStyleSheet(
            """
            QFrame#CardFrame {
                background-color: rgba(15, 23, 42, 252);
                border: 1.5px solid rgba(56, 189, 248, 0.65);
                border-radius: 20px;
            }
            QPushButton {
                background-color: rgba(30, 41, 59, 215);
                color: #F1F5F9;
                border: 1px solid rgba(148, 163, 184, 0.28);
                border-radius: 10px;
                padding: 7px 10px;
                font-size: 13px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: rgba(56, 189, 248, 0.24);
                border-color: rgba(56, 189, 248, 0.72);
                color: #FFFFFF;
            }
            """
        )

        card_layout = QVBoxLayout(self.card_frame)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(10)

        # Top bar: topic + lang + utility buttons
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)
        self.topic_badge = QLabel("Daily Life")
        self.topic_badge.setStyleSheet(
            """
            background-color: rgba(99, 102, 241, 0.22);
            color: #C7D2FE;
            border: 1px solid rgba(129, 140, 248, 0.4);
            border-radius: 8px;
            padding: 2px 8px;
            font-size: 11px;
            font-weight: 600;
            """
        )
        self.card_lang_badge = QLabel("en-US")
        self.card_lang_badge.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 600;")

        self.speed_btn = QPushButton("1.0x")
        self.speed_btn.setToolTip("Đổi tốc độ đọc (0.8x / 1.0x)")
        self.speed_btn.setFixedHeight(28)
        self.speed_btn.clicked.connect(self._toggle_speed)

        self.settings_btn = QPushButton()
        self.settings_btn.setIcon(make_settings_icon())
        self.settings_btn.setIconSize(QSize(16, 16))
        self.settings_btn.setToolTip("Cài đặt & Dán từ vựng")
        self.settings_btn.setFixedSize(28, 28)
        self.settings_btn.setStyleSheet("QPushButton { padding: 0px; border-radius: 9px; }")
        self.settings_btn.clicked.connect(self.open_settings_requested.emit)

        self.collapse_btn = QPushButton()
        self.collapse_btn.setIcon(make_chevron_icon(direction="up"))
        self.collapse_btn.setIconSize(QSize(16, 16))
        self.collapse_btn.setToolTip("Thu gọn thành bong bóng")
        self.collapse_btn.setFixedSize(28, 28)
        self.collapse_btn.setStyleSheet("QPushButton { padding: 0px; border-radius: 9px; }")
        self.collapse_btn.clicked.connect(lambda: self.set_expanded(False))

        top_bar.addWidget(self.topic_badge)
        top_bar.addWidget(self.card_lang_badge)
        top_bar.addStretch()
        top_bar.addWidget(self.speed_btn)
        top_bar.addWidget(self.settings_btn)
        top_bar.addWidget(self.collapse_btn)
        card_layout.addLayout(top_bar)

        # Word + Speaker row
        word_row = QHBoxLayout()
        word_col = QVBoxLayout()
        word_col.setSpacing(2)

        self.card_word_label = QLabel()
        self.card_word_label.setWordWrap(True)
        self.card_word_label.setStyleSheet(
            "color: #F8FAFC; font-size: 20px; font-weight: 700;"
        )

        self.card_phonetic_label = QLabel()
        self.card_phonetic_label.setWordWrap(True)
        self.card_phonetic_label.setStyleSheet(
            "color: #38BDF8; font-size: 13px; font-weight: 500;"
        )

        word_col.addWidget(self.card_word_label)
        word_col.addWidget(self.card_phonetic_label)

        self.speak_btn = QPushButton()
        self.speak_btn.setIcon(make_speaker_icon())
        self.speak_btn.setIconSize(QSize(20, 20))
        self.speak_btn.setToolTip("Nghe phát âm")
        self.speak_btn.setFixedSize(40, 40)
        self.speak_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(14, 165, 233, 0.22);
                border: 1.5px solid rgba(56, 189, 248, 0.65);
                border-radius: 20px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: rgba(14, 165, 233, 0.42);
            }
            """
        )
        self.speak_btn.clicked.connect(self._speak_current)

        word_row.addLayout(word_col, stretch=1)
        word_row.addWidget(self.speak_btn, alignment=Qt.AlignmentFlag.AlignTop)
        card_layout.addLayout(word_row)

        # Meaning
        self.card_meaning_label = QLabel()
        self.card_meaning_label.setWordWrap(True)
        self.card_meaning_label.setStyleSheet(
            "color: #F1F5F9; font-size: 14px; font-weight: 600;"
        )
        card_layout.addWidget(self.card_meaning_label)

        # Example box
        example_box = QFrame()
        example_box.setObjectName("ExampleBox")
        example_box.setStyleSheet(
            """
            QFrame#ExampleBox {
                background-color: rgba(30, 41, 59, 245);
                border: 1px solid rgba(56, 189, 248, 0.25);
                border-left: 3px solid #38BDF8;
                border-radius: 10px;
            }
            """
        )
        ex_layout = QVBoxLayout(example_box)
        ex_layout.setContentsMargins(10, 8, 10, 8)
        self.card_example_label = QLabel()
        self.card_example_label.setWordWrap(True)
        self.card_example_label.setStyleSheet(
            "color: #CBD5E1; font-size: 12px; font-style: italic; border: none; background: transparent;"
        )
        ex_layout.addWidget(self.card_example_label)
        card_layout.addWidget(example_box)

        # Navigation + SRS buttons
        nav_row = QHBoxLayout()
        nav_row.setSpacing(8)
        self.prev_btn = QPushButton("← Trước")
        self.next_btn = QPushButton("Tiếp →")
        self.prev_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.next_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.prev_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.next_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.prev_btn.clicked.connect(self._on_prev)
        self.next_btn.clicked.connect(self._on_next)
        nav_row.addWidget(self.prev_btn)
        nav_row.addWidget(self.next_btn)
        card_layout.addLayout(nav_row)

        srs_row = QHBoxLayout()
        srs_row.setSpacing(8)
        self.unknown_btn = QPushButton("Chưa nhớ")
        self.unknown_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.unknown_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.unknown_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(244, 63, 94, 0.22);
                border: 1px solid rgba(251, 113, 133, 0.55);
                color: #FECDD3;
                border-radius: 10px;
                padding: 8px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: rgba(244, 63, 94, 0.38);
            }
            """
        )
        self.known_btn = QPushButton("Đã thuộc ✓")
        self.known_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.known_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.known_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(16, 185, 129, 0.22);
                border: 1px solid rgba(52, 211, 153, 0.55);
                color: #A7F3D0;
                border-radius: 10px;
                padding: 8px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: rgba(16, 185, 129, 0.38);
            }
            """
        )
        self.unknown_btn.clicked.connect(self._on_mark_unknown)
        self.known_btn.clicked.connect(self._on_mark_known)
        srs_row.addWidget(self.unknown_btn)
        srs_row.addWidget(self.known_btn)
        card_layout.addLayout(srs_row)

        self.card_frame.hide()
        self.root_layout.addWidget(self.card_frame)

        # TTS playback indicator
        self.tts.playback_started.connect(
            lambda: self.speak_btn.setIcon(make_speaker_icon(playing=True))
        )
        self.tts.playback_finished.connect(
            lambda: self.speak_btn.setIcon(make_speaker_icon(playing=False))
        )

    def _setup_animations_and_timers(self) -> None:
        self._snap_anim = QPropertyAnimation(self, b"pos", self)
        self._snap_anim.setDuration(240)
        self._snap_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._opacity_anim.setDuration(280)
        self._opacity_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        # Auto-rotate word timer
        self._rotate_timer = QTimer(self)
        self._rotate_timer.timeout.connect(self._on_auto_rotate)

        # Idle dim timer
        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.setInterval(2500)
        self._idle_timer.timeout.connect(self._dim_if_idle)

    def apply_settings(self) -> None:
        s = self.manager.settings
        self.speed_btn.setText(f"{s.tts_speed:.1f}x")
        self._rotate_timer.setInterval(s.rotate_interval_sec * 1000)
        if not self._is_hovered:
            self._rotate_timer.start()
        self._apply_ui_scale(s.ui_scale)
        self._update_target_opacity()

    def _apply_ui_scale(self, scale: float) -> None:
        scale = max(0.75, min(1.50, scale))
        self.card_frame.setFixedWidth(int(round(410 * scale)))

        self.pill_word_label.setStyleSheet(
            f"color: #FFFFFF; font-family: 'Segoe UI', 'Inter', sans-serif; font-size: {max(12, int(round(15 * scale)))}px; font-weight: 700; letter-spacing: 0.2px;"
        )
        self.card_word_label.setStyleSheet(
            f"color: #FFFFFF; font-family: 'Segoe UI', 'Inter', sans-serif; font-size: {max(18, int(round(24 * scale)))}px; font-weight: 700;"
        )
        self.card_phonetic_label.setStyleSheet(
            f"color: #7DD3FC; font-family: 'Segoe UI', 'Lucida Sans Unicode', sans-serif; font-size: {max(12, int(round(15 * scale)))}px; font-weight: 500;"
        )
        self.card_meaning_label.setStyleSheet(
            f"color: #F8FAFC; font-family: 'Segoe UI', 'Inter', sans-serif; font-size: {max(13, int(round(16 * scale)))}px; font-weight: 600;"
        )
        self.card_example_label.setStyleSheet(
            f"color: #FFFFFF; font-family: 'Segoe UI', 'Inter', sans-serif; font-size: {max(13, int(round(15 * scale)))}px; font-weight: 500; border: none; background: transparent;"
        )

        speak_sz = max(32, int(round(40 * scale)))
        self.speak_btn.setFixedSize(speak_sz, speak_sz)
        self.speak_btn.setIconSize(QSize(int(speak_sz * 0.5), int(speak_sz * 0.5)))
        self.speak_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: rgba(14, 165, 233, 0.22);
                border: 1.5px solid rgba(56, 189, 248, 0.65);
                border-radius: {speak_sz // 2}px;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: rgba(14, 165, 233, 0.42);
            }}
            """
        )

        btn_font = max(10, int(round(12 * scale)))
        btn_pad_v = max(5, int(round(7 * scale)))
        for btn in (self.prev_btn, self.next_btn):
            btn.setStyleSheet(f"font-size: {btn_font}px; padding: {btn_pad_v}px 10px;")

        self.pill_frame.adjustSize()
        self.adjustSize()
        self.setFixedSize(self.sizeHint())
        self._keep_within_screen()
        self.update()

    def _update_target_opacity(self, immediate: bool = False) -> None:
        user_opacity = self.manager.settings.opacity
        should_dim = (
            self.manager.settings.auto_dim
            and not self._is_hovered
            and not self._is_expanded
        )
        target = max(0.28, user_opacity * 0.58) if should_dim else user_opacity
        if immediate:
            self._opacity_anim.stop()
            self.setWindowOpacity(target)
        else:
            self._opacity_anim.stop()
            self._opacity_anim.setStartValue(self.windowOpacity())
            self._opacity_anim.setEndValue(target)
            self._opacity_anim.start()

    def _dim_if_idle(self) -> None:
        if not self._is_hovered and not self._is_expanded:
            self._update_target_opacity()

    def _restore_position(self) -> None:
        screen = QApplication.primaryScreen().availableGeometry()
        s = self.manager.settings
        self.adjustSize()
        if s.pos_x is not None and s.pos_y is not None:
            x = max(screen.left(), min(screen.right() - self.width(), s.pos_x))
            y = max(screen.top(), min(screen.bottom() - self.height(), s.pos_y))
            self.move(x, y)
        else:
            x = screen.right() - self.width() - self.EDGE_PADDING_PX
            y = screen.top() + int(screen.height() * 0.22)
            self.move(x, y)

    def _save_position(self) -> None:
        self.manager.settings.pos_x = self.x()
        self.manager.settings.pos_y = self.y()
        self.manager.save_settings()

    def refresh_current_word(self) -> None:
        item: VocabItem = self.manager.current_item
        self.pill_word_label.setText(item.word)
        lang_short = item.lang.split("-")[0].upper()
        self.pill_lang_badge.setText(lang_short)

        if item.familiarity >= 2:
            dot_color = "#10B981"  # emerald
        elif item.familiarity == 1:
            dot_color = "#38BDF8"  # sky
        else:
            dot_color = "#F59E0B"  # amber
        self.status_dot.setStyleSheet(f"color: {dot_color}; font-size: 11px;")

        self.topic_badge.setText(item.topic)
        self.card_lang_badge.setText(
            f"{self.manager.items.index(item) + 1}/{len(self.manager.items)}"
            if item in self.manager.items
            else item.lang
        )
        self.card_word_label.setText(item.word)
        self.card_phonetic_label.setText(item.phonetic or " ")
        self.card_phonetic_label.setVisible(bool(item.phonetic))
        self.card_meaning_label.setText(item.meaning)
        self.card_example_label.setText(
            f'"{item.example}"' if item.example else "(Chưa có câu ví dụ)"
        )

        self.pill_frame.adjustSize()
        self.adjustSize()
        self.setFixedSize(self.sizeHint())
        self._keep_within_screen()
        self.update()

    def _keep_within_screen(self) -> None:
        screen = QApplication.screenAt(self.geometry().center())
        if screen is None:
            screen = QApplication.primaryScreen()
        geo = screen.availableGeometry()
        x = max(geo.left(), min(geo.right() - self.width(), self.x()))
        y = max(geo.top(), min(geo.bottom() - self.height(), self.y()))
        if x != self.x() or y != self.y():
            self.move(x, y)

    def set_expanded(self, expanded: bool) -> None:
        self._is_expanded = expanded
        self.card_frame.setVisible(expanded)
        self.pill_frame.adjustSize()
        self.adjustSize()
        self.setFixedSize(self.sizeHint())
        self._keep_within_screen()
        self.update()

        if expanded:
            self._idle_timer.stop()
            self.raise_()
        else:
            self._idle_timer.start()
            if self.manager.settings.snap_to_edge:
                self._snap_to_nearest_edge()

        if not self._is_hovered:
            self._rotate_timer.start()

        self._update_target_opacity()

    def set_click_through(self, enabled: bool) -> None:
        self._click_through = enabled
        self.manager.settings.click_through = enabled
        self.manager.save_settings()
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
        if was_visible:
            self.show()
        self.click_through_toggled.emit(enabled)

    def _speak_current(self) -> None:
        item = self.manager.current_item
        lang = (
            item.lang
            if self.manager.settings.tts_lang_override == "auto"
            else self.manager.settings.tts_lang_override
        )
        self.tts.speak(item.word, lang=lang, speed=self.manager.settings.tts_speed)

    def _toggle_speed(self) -> None:
        s = self.manager.settings
        s.tts_speed = 0.8 if s.tts_speed >= 1.0 else 1.0
        self.manager.save_settings()
        self.speed_btn.setText(f"{s.tts_speed:.1f}x")

    def _on_auto_rotate(self) -> None:
        if self._is_hovered or not self.isVisible():
            return
        self.manager.next_item()
        self.refresh_current_word()

    def _on_next(self) -> None:
        self.manager.next_item()
        self.refresh_current_word()

    def _on_prev(self) -> None:
        self.manager.prev_item()
        self.refresh_current_word()

    def _on_mark_unknown(self) -> None:
        self.manager.mark_unknown()
        self.manager.next_item()
        self.refresh_current_word()

    def _on_mark_known(self) -> None:
        self.manager.mark_known()
        self.manager.next_item()
        self.refresh_current_word()

    def _snap_to_nearest_edge(self) -> None:
        screen = QApplication.screenAt(self.geometry().center())
        if screen is None:
            screen = QApplication.primaryScreen()
        geo = screen.availableGeometry()

        dist_left = abs(self.x() - geo.left())
        dist_right = abs(geo.right() - (self.x() + self.width()))

        target_x = self.x()
        if dist_left <= self.SNAP_MARGIN_PX:
            target_x = geo.left() + self.EDGE_PADDING_PX
        elif dist_right <= self.SNAP_MARGIN_PX:
            target_x = geo.right() - self.width() - self.EDGE_PADDING_PX

        target_y = max(geo.top() + self.EDGE_PADDING_PX, min(geo.bottom() - self.height() - self.EDGE_PADDING_PX, self.y()))

        if target_x != self.x() or target_y != self.y():
            self._snap_anim.stop()
            self._snap_anim.setStartValue(self.pos())
            self._snap_anim.setEndValue(QPoint(target_x, target_y))
            self._snap_anim.start()
            self.manager.settings.pos_x = target_x
            self.manager.settings.pos_y = target_y
            self.manager.save_settings()
        else:
            self._save_position()

    # --- Mouse & Hover Events ---
    def enterEvent(self, event) -> None:
        self._is_hovered = True
        self._idle_timer.stop()
        self._rotate_timer.stop()
        self._update_target_opacity()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._is_hovered = False
        self._rotate_timer.start()
        if not self._is_expanded:
            self._idle_timer.start()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._is_dragging = False
            self._press_global_pos = event.globalPosition().toPoint()
            self._window_start_pos = self.pos()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.set_expanded(not self._is_expanded)
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            delta = event.globalPosition().toPoint() - self._press_global_pos
            if not self._is_dragging and delta.manhattanLength() > self.DRAG_THRESHOLD_PX:
                self._is_dragging = True
            if self._is_dragging:
                self.move(self._window_start_pos + delta)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._is_dragging:
                self._is_dragging = False
                if self.manager.settings.snap_to_edge and not self._is_expanded:
                    self._snap_to_nearest_edge()
                else:
                    self._keep_within_screen()
                    self._save_position()
            else:
                # Click (movement <= 5px): toggle Flashcard Popover
                self.set_expanded(not self._is_expanded)
            event.accept()
