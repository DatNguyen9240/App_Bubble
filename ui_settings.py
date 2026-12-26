from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from icons import make_close_icon
from models import VocabItem
from vocab_manager import VocabManager


class SettingsDialog(QDialog):
    """Glassmorphic dark settings & vocabulary import/export dialog."""

    settings_changed = pyqtSignal()
    vocab_updated = pyqtSignal()

    def __init__(self, manager: VocabManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.setWindowTitle("Floating Vocabulary Bubble — Settings")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(440)
        self._drag_pos = None

        self._build_ui()
        self._load_values()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        card = QFrame()
        card.setObjectName("SettingsCard")
        card.setStyleSheet(
            """
            QFrame#SettingsCard {
                background-color: rgba(15, 23, 42, 240);
                border: 1.5px solid rgba(56, 189, 248, 0.45);
                border-radius: 18px;
                color: #F8FAFC;
            }
            QLabel {
                color: #E2E8F0;
                font-size: 13px;
            }
            QLabel#TitleLabel {
                font-size: 15px;
                font-weight: 700;
                color: #F8FAFC;
            }
            QLabel#StatsLabel {
                color: #38BDF8;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton {
                background-color: rgba(30, 41, 59, 210);
                color: #F8FAFC;
                border: 1px solid rgba(148, 163, 184, 0.3);
                border-radius: 10px;
                padding: 7px 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: rgba(56, 189, 248, 0.22);
                border-color: rgba(56, 189, 248, 0.7);
            }
            QPushButton#PrimaryBtn {
                background-color: rgba(14, 165, 233, 0.32);
                border-color: rgba(56, 189, 248, 0.75);
            }
            QComboBox, QSpinBox, QPlainTextEdit {
                background-color: rgba(30, 41, 59, 220);
                color: #F8FAFC;
                border: 1px solid rgba(148, 163, 184, 0.3);
                border-radius: 8px;
                padding: 5px 8px;
                font-size: 12px;
            }
            QCheckBox {
                color: #E2E8F0;
                font-size: 12px;
                spacing: 8px;
            }
            """
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title = QLabel("Cài đặt & Bộ từ vựng")
        title.setObjectName("TitleLabel")
        close_btn = QPushButton()
        close_btn.setIcon(make_close_icon())
        close_btn.setIconSize(QSize(15, 15))
        close_btn.setFixedSize(28, 28)
        close_btn.setStyleSheet("QPushButton { padding: 0px; border-radius: 9px; }")
        close_btn.clicked.connect(self.accept)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(close_btn)
        layout.addLayout(header)

        # Stats
        self.stats_label = QLabel()
        self.stats_label.setObjectName("StatsLabel")
        layout.addWidget(self.stats_label)

        # Form
        form = QFormLayout()
        form.setSpacing(10)

        # Opacity slider (40% - 100%)
        opacity_row = QHBoxLayout()
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(40, 100)
        self.opacity_value_lbl = QLabel("90%")
        self.opacity_value_lbl.setFixedWidth(40)
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)
        opacity_row.addWidget(self.opacity_slider)
        opacity_row.addWidget(self.opacity_value_lbl)
        form.addRow("Độ trong suốt:", opacity_row)

        # UI Scale slider (75% - 150%)
        scale_row = QHBoxLayout()
        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(75, 150)
        self.scale_value_lbl = QLabel("100%")
        self.scale_value_lbl.setFixedWidth(40)
        self.scale_slider.valueChanged.connect(self._on_scale_changed)
        scale_row.addWidget(self.scale_slider)
        scale_row.addWidget(self.scale_value_lbl)
        form.addRow("Kích cỡ hiển thị:", scale_row)

        # Auto rotate interval
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(5, 300)
        self.interval_spin.setSuffix(" giây")
        self.interval_spin.valueChanged.connect(self._on_setting_widget_changed)
        form.addRow("Tự động đổi từ:", self.interval_spin)

        # TTS Speed
        self.speed_combo = QComboBox()
        self.speed_combo.addItem("1.0x (Chuẩn)", 1.0)
        self.speed_combo.addItem("0.8x (Chậm dễ nghe)", 0.8)
        self.speed_combo.currentIndexChanged.connect(self._on_setting_widget_changed)
        form.addRow("Tốc độ đọc (TTS):", self.speed_combo)

        # TTS Language override
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("Tự động theo từ (en-US / en-GB)", "auto")
        self.lang_combo.addItem("English US (en-US)", "en-US")
        self.lang_combo.addItem("English UK (en-GB)", "en-GB")
        self.lang_combo.currentIndexChanged.connect(self._on_setting_widget_changed)
        form.addRow("Giọng đọc tiếng Anh:", self.lang_combo)

        layout.addLayout(form)

        # Checkboxes
        self.snap_check = QCheckBox("Tự động hít vào mép trái/phải màn hình (Snap-to-edge)")
        self.snap_check.toggled.connect(self._on_setting_widget_changed)
        self.dim_check = QCheckBox("Tự mờ nhẹ khi không di chuột vào (Auto-dim)")
        self.dim_check.toggled.connect(self._on_setting_widget_changed)
        layout.addWidget(self.snap_check)
        layout.addWidget(self.dim_check)

        # Paste & Save Vocabulary
        paste_box = QFrame()
        paste_box.setStyleSheet(
            "QFrame { background-color: rgba(30, 41, 59, 130); border-radius: 12px; padding: 6px; }"
        )
        paste_layout = QVBoxLayout(paste_box)
        paste_layout.setSpacing(6)

        paste_header = QLabel("Dán danh sách từ vựng (JSON hoặc từng dòng):")
        paste_layout.addWidget(paste_header)

        self.paste_input = QPlainTextEdit()
        self.paste_input.setFixedHeight(115)
        self.paste_input.setPlaceholderText(
            "Dán JSON [...] hoặc mỗi dòng theo định dạng:\n"
            "procrastinate | /prəˈkræstɪneɪt/ | trì hoãn | Stop procrastinating. | Daily\n"
            "hoặc đơn giản: trade-off - sự đánh đổi"
        )
        paste_layout.addWidget(self.paste_input)

        paste_btns = QHBoxLayout()
        append_btn = QPushButton("+ Thêm & Lưu")
        append_btn.setObjectName("PrimaryBtn")
        append_btn.clicked.connect(lambda: self._save_pasted(replace=False))

        replace_btn = QPushButton("Thay thế toàn bộ")
        replace_btn.clicked.connect(lambda: self._save_pasted(replace=True))

        clear_btn = QPushButton("Xóa hết")
        clear_btn.clicked.connect(self._clear_all_vocab)

        paste_btns.addWidget(append_btn)
        paste_btns.addWidget(replace_btn)
        paste_btns.addWidget(clear_btn)
        paste_layout.addLayout(paste_btns)

        layout.addWidget(paste_box)

        # Import / Export JSON & CSV
        io_row1 = QHBoxLayout()
        imp_json_btn = QPushButton("Import JSON")
        exp_json_btn = QPushButton("Export JSON")
        imp_csv_btn = QPushButton("Import CSV")
        exp_csv_btn = QPushButton("Export CSV")

        imp_json_btn.clicked.connect(self._import_json)
        exp_json_btn.clicked.connect(self._export_json)
        imp_csv_btn.clicked.connect(self._import_csv)
        exp_csv_btn.clicked.connect(self._export_csv)

        io_row1.addWidget(imp_json_btn)
        io_row1.addWidget(exp_json_btn)
        io_row1.addWidget(imp_csv_btn)
        io_row1.addWidget(exp_csv_btn)
        layout.addLayout(io_row1)

        # Shortcuts hint
        hint = QLabel("Phím tắt: Ctrl+Shift+V (Ẩn/Hiện)  •  Ctrl+Shift+T (Xuyên chuột)")
        hint.setStyleSheet("color: #94A3B8; font-size: 11px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

        outer.addWidget(card)

    def _load_values(self) -> None:
        s = self.manager.settings
        self._loading = True
        self.opacity_slider.setValue(int(round(s.opacity * 100)))
        self.opacity_value_lbl.setText(f"{int(round(s.opacity * 100))}%")
        self.scale_slider.setValue(int(round(s.ui_scale * 100)))
        self.scale_value_lbl.setText(f"{int(round(s.ui_scale * 100))}%")
        self.interval_spin.setValue(s.rotate_interval_sec)

        idx_speed = self.speed_combo.findData(s.tts_speed)
        self.speed_combo.setCurrentIndex(max(0, idx_speed))

        idx_lang = self.lang_combo.findData(s.tts_lang_override)
        self.lang_combo.setCurrentIndex(max(0, idx_lang))

        self.snap_check.setChecked(s.snap_to_edge)
        self.dim_check.setChecked(s.auto_dim)
        self._loading = False
        self._refresh_stats()

    def _refresh_stats(self) -> None:
        total, mastered, learning = self.manager.stats()
        self.stats_label.setText(
            f"Tổng: {total} từ  •  Đã thuộc: {mastered}  •  Cần ôn: {learning}"
        )

    def _on_opacity_changed(self, val: int) -> None:
        self.opacity_value_lbl.setText(f"{val}%")
        if getattr(self, "_loading", False):
            return
        self.manager.settings.opacity = val / 100.0
        self.manager.save_settings()
        self.settings_changed.emit()

    def _on_scale_changed(self, val: int) -> None:
        self.scale_value_lbl.setText(f"{val}%")
        if getattr(self, "_loading", False):
            return
        self.manager.settings.ui_scale = val / 100.0
        self.manager.save_settings()
        self.settings_changed.emit()

    def _on_setting_widget_changed(self) -> None:
        if getattr(self, "_loading", False):
            return
        s = self.manager.settings
        s.rotate_interval_sec = self.interval_spin.value()
        s.tts_speed = float(self.speed_combo.currentData())
        s.tts_lang_override = str(self.lang_combo.currentData())
        s.snap_to_edge = self.snap_check.isChecked()
        s.auto_dim = self.dim_check.isChecked()
        self.manager.save_settings()
        self.settings_changed.emit()

    def _save_pasted(self, replace: bool) -> None:
        raw = self.paste_input.toPlainText().strip()
        if not raw:
            QMessageBox.warning(self, "Trống", "Vui lòng dán danh sách từ vựng vào ô trước.")
            return
        try:
            items = self.manager.parse_pasted_text(raw)
            count = self.manager.add_or_replace_items(items, replace=replace)
            if count == 0:
                QMessageBox.warning(self, "Không có từ hợp lệ", "Không tìm thấy từ vựng hợp lệ trong nội dung đã dán.")
                return
            self.paste_input.clear()
            self._refresh_stats()
            self.vocab_updated.emit()
            QMessageBox.information(self, "Đã lưu", f"Đã lưu {count} từ vựng vào data/vocab.json.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi định dạng", str(exc))

    def _clear_all_vocab(self) -> None:
        self.manager.clear_all()
        self._refresh_stats()
        self.vocab_updated.emit()
        QMessageBox.information(self, "Đã xóa", "Đã làm trống danh sách từ vựng.")

    def _import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import JSON", "", "JSON Files (*.json)")
        if not path:
            return
        try:
            count = self.manager.import_json(Path(path), replace=False)
            self._refresh_stats()
            self.vocab_updated.emit()
            QMessageBox.information(self, "Thành công", f"Đã nhập {count} từ từ JSON.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi Import JSON", str(exc))

    def _export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", "vocab.json", "JSON Files (*.json)")
        if not path:
            return
        try:
            count = self.manager.export_json(Path(path))
            QMessageBox.information(self, "Thành công", f"Đã xuất {count} từ ra {path}.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi Export JSON", str(exc))

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import CSV", "", "CSV Files (*.csv)")
        if not path:
            return
        try:
            count = self.manager.import_csv(Path(path), replace=False)
            self._refresh_stats()
            self.vocab_updated.emit()
            QMessageBox.information(self, "Thành công", f"Đã nhập {count} từ từ CSV.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi Import CSV", str(exc))

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "vocab.csv", "CSV Files (*.csv)")
        if not path:
            return
        try:
            count = self.manager.export_csv(Path(path))
            QMessageBox.information(self, "Thành công", f"Đã xuất {count} từ ra {path}.")
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi Export CSV", str(exc))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None
