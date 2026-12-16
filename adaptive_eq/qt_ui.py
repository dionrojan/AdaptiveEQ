"""Native Qt 6 (PySide6) desktop UI for AdaptiveEQ, tailored for KDE Plasma."""

from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import QObject, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QProgressBar,
    QPushButton,
    QSlider,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
)

from adaptive_eq.controller import AdaptiveEQController

_STYLESHEET = """
QMainWindow, QWidget#Root {
    background-color: #0B0E14;
    color: #F1F5F9;
    font-family: Inter, "Noto Sans", sans-serif;
}
QFrame.Panel {
    background-color: #171C28;
    border: 1px solid #2A3347;
    border-radius: 12px;
}
QFrame.SubBox {
    background-color: #1D2433;
    border: 1px solid #252E42;
    border-radius: 9px;
}
QLabel.Muted {
    color: #64748B;
    font-size: 11px;
}
QLabel.Secondary {
    color: #94A3B8;
    font-size: 12px;
}
QLabel.Section {
    color: #64748B;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}
QPushButton.Pill {
    background-color: #232B3D;
    color: #94A3B8;
    border: 1px solid #2A3347;
    border-radius: 14px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton.Pill:hover {
    border-color: #22D3EE;
    color: #F1F5F9;
}
QPushButton.PillActive {
    background-color: #22D3EE;
    color: #081018;
    border: 1px solid #22D3EE;
    border-radius: 14px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton.AutoOn {
    background-color: #164E63;
    color: #22D3EE;
    border: 1px solid #22D3EE;
    border-radius: 14px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton.PrimaryBtn {
    background-color: #22D3EE;
    color: #081018;
    border: none;
    border-radius: 8px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton.PrimaryBtn:hover {
    background-color: #38E0FA;
}
QPushButton.SecondaryBtn {
    background-color: #232B3D;
    color: #CBD5E1;
    border: 1px solid #2A3347;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
}
QPushButton.SecondaryBtn:hover {
    border-color: #22D3EE;
}
QSlider::groove:vertical {
    background: #232B3D;
    width: 6px;
    border-radius: 3px;
}
QSlider::sub-page:vertical {
    background: #232B3D;
    border-radius: 3px;
}
QSlider::add-page:vertical {
    background: #22D3EE;
    border-radius: 3px;
}
QSlider::handle:vertical {
    background: #F1F5F9;
    border: 2px solid #22D3EE;
    height: 14px;
    width: 14px;
    margin: 0 -5px;
    border-radius: 8px;
}
QProgressBar {
    background-color: #232B3D;
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #22D3EE;
    border-radius: 4px;
}
QTableWidget {
    background-color: #1D2433;
    border: 1px solid #2A3347;
    border-radius: 8px;
    gridline-color: #252E42;
    color: #F1F5F9;
    font-size: 12px;
}
QHeaderView::section {
    background-color: #171C28;
    color: #94A3B8;
    border: none;
    padding: 6px 8px;
    font-weight: 700;
    font-size: 11px;
}
"""


class _SignalBridge(QObject):
    state_changed = Signal()


class EQCurveWidget(QWidget):
    """Paints a smooth Bezier EQ response curve across the 10 band gains."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._gains: list[float] = [0.0] * 10
        self.setMinimumHeight(88)
        self.setMaximumHeight(110)

    def set_gains(self, gains: list[float]) -> None:
        self._gains = list(gains)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        pad_x = 18.0
        pad_y = 10.0
        usable_w = max(1.0, w - 2 * pad_x)
        usable_h = max(1.0, h - 2 * pad_y)

        # Background
        painter.fillRect(self.rect(), QColor("#121722"))

        # +6, 0, -6 dB reference lines
        dashed = QPen(QColor("#222A3A"), 1, Qt.PenStyle.DashLine)
        solid = QPen(QColor("#334155"), 1, Qt.PenStyle.SolidLine)
        for ratio, pen in ((0.25, dashed), (0.5, solid), (0.75, dashed)):
            y = pad_y + ratio * usable_h
            painter.setPen(pen)
            painter.drawLine(QPointF(pad_x, y), QPointF(w - pad_x, y))

        if not self._gains:
            return

        n = len(self._gains)
        pts: list[QPointF] = []
        for i, db in enumerate(self._gains):
            x = pad_x + ((i + 0.5) / n) * usable_w
            y = pad_y + ((12.0 - max(-12.0, min(12.0, db))) / 24.0) * usable_h
            pts.append(QPointF(x, y))

        path = QPainterPath(pts[0])
        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            mx = (p0.x() + p1.x()) / 2.0
            path.cubicTo(QPointF(mx, p0.y()), QPointF(mx, p1.y()), p1)

        painter.setPen(QPen(QColor("#22D3EE"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)

        painter.setBrush(QColor("#F1F5F9"))
        painter.setPen(QPen(QColor("#22D3EE"), 2))
        for p in pts:
            painter.drawEllipse(p, 3.5, 3.5)


def _make_tray_icon() -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#22D3EE"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(2, 2, 28, 28, 8, 8)
    painter.setPen(QPen(QColor("#081018"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    wave = QPainterPath(QPointF(6, 16))
    for x, y in ((10, 16), (13, 8), (17, 24), (21, 12), (24, 16), (26, 16)):
        wave.lineTo(x, y)
    painter.drawPath(wave)
    painter.end()
    return QIcon(pix)


class AdaptiveEQWindow(QMainWindow):
    """Main desktop window for AdaptiveEQ."""

    def __init__(self, controller: AdaptiveEQController) -> None:
        super().__init__()
        self._controller = controller
        self._bridge = _SignalBridge()
        self._bridge.state_changed.connect(self.refresh_ui)
        self._slider_debounce = QTimer(self)
        self._slider_debounce.setSingleShot(True)
        self._slider_debounce.setInterval(90)
        self._slider_debounce.timeout.connect(self._commit_slider_gains)

        self.setWindowTitle("AdaptiveEQ")
        self.setMinimumSize(940, 620)
        self.resize(1020, 670)
        self.setWindowIcon(_make_tray_icon())

        self._sliders: list[QSlider] = []
        self._db_labels: list[QLabel] = []
        self._preset_buttons: dict[str, QPushButton] = {}
        self._tray: Optional[QSystemTrayIcon] = None

        self._build_ui()
        self._setup_tray()
        self.refresh_ui()

        # Periodic light refresh for EasyEffects status
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(2000)
        self._poll_timer.timeout.connect(self.refresh_ui)
        self._poll_timer.start()

    def notify_external_change(self) -> None:
        """Thread-safe trigger called from the playerctl listener thread."""
        self._bridge.state_changed.emit()

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(14)

        # Top Bar
        topbar = QFrame()
        topbar.setProperty("class", "Panel")
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(14, 10, 14, 10)

        title = QLabel("AdaptiveEQ")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #F1F5F9;")
        self._ee_badge = QLabel("EasyEffects: Checking...")
        self._ee_badge.setStyleSheet(
            "background: #0D2B26; border: 1px solid #134E4A; color: #34D399;"
            "border-radius: 11px; padding: 4px 10px; font-size: 11px; font-weight: 600;"
        )

        top_layout.addWidget(title)
        top_layout.addSpacing(8)
        top_layout.addWidget(self._ee_badge)
        top_layout.addStretch()

        self._tab_now = QPushButton("Now Playing")
        self._tab_now.setProperty("class", "PillActive")
        self._tab_now.clicked.connect(lambda: self._switch_tab(0))

        self._tab_stats = QPushButton("Stats")
        self._tab_stats.setProperty("class", "Pill")
        self._tab_stats.clicked.connect(lambda: self._switch_tab(1))

        self._auto_btn = QPushButton("AUTO EQ: ON")
        self._auto_btn.setProperty("class", "AutoOn")
        self._auto_btn.clicked.connect(self._toggle_auto)

        top_layout.addWidget(self._tab_now)
        top_layout.addWidget(self._tab_stats)
        top_layout.addWidget(self._auto_btn)
        outer.addWidget(topbar)

        # Stacked Pages
        self._stack = QStackedWidget()
        outer.addWidget(self._stack, 1)

        self._stack.addWidget(self._build_now_playing_page())
        self._stack.addWidget(self._build_stats_page())

    def _build_now_playing_page(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # Left Column
        left_col = QVBoxLayout()
        left_col.setSpacing(14)

        # Now Playing Card
        np_card = QFrame()
        np_card.setProperty("class", "Panel")
        np_card.setFixedWidth(310)
        np_layout = QVBoxLayout(np_card)
        np_layout.setContentsMargins(14, 14, 14, 14)
        np_layout.setSpacing(10)

        lbl_np = QLabel("NOW PLAYING")
        lbl_np.setProperty("class", "Section")
        np_layout.addWidget(lbl_np)

        self._song_title = QLabel("Waiting for playback...")
        self._song_title.setWordWrap(True)
        self._song_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        self._song_artist = QLabel("Play a track in Spotify, VLC, or browser")
        self._song_artist.setWordWrap(True)
        self._song_artist.setProperty("class", "Secondary")
        self._song_album = QLabel("")
        self._song_album.setWordWrap(True)
        self._song_album.setProperty("class", "Muted")

        np_layout.addWidget(self._song_title)
        np_layout.addWidget(self._song_artist)
        np_layout.addWidget(self._song_album)

        player_box = QFrame()
        player_box.setProperty("class", "SubBox")
        pb_layout = QHBoxLayout(player_box)
        pb_layout.setContentsMargins(10, 8, 10, 8)
        self._player_src = QLabel("Source: —")
        self._player_src.setProperty("class", "Secondary")
        self._player_state = QLabel("Idle")
        self._player_state.setStyleSheet("color: #10B981; font-size: 12px; font-weight: 700;")
        pb_layout.addWidget(self._player_src)
        pb_layout.addStretch()
        pb_layout.addWidget(self._player_state)
        np_layout.addWidget(player_box)

        left_col.addWidget(np_card)

        # Genre & Mapping Card
        gp_card = QFrame()
        gp_card.setProperty("class", "Panel")
        gp_card.setFixedWidth(310)
        gp_layout = QVBoxLayout(gp_card)
        gp_layout.setContentsMargins(14, 14, 14, 14)
        gp_layout.setSpacing(10)

        lbl_gp = QLabel("GENRE & EQ MAPPING")
        lbl_gp.setProperty("class", "Section")
        gp_layout.addWidget(lbl_gp)

        genre_box = QFrame()
        genre_box.setProperty("class", "SubBox")
        gb_layout = QVBoxLayout(genre_box)
        gb_layout.setContentsMargins(10, 10, 10, 10)
        gb_layout.setSpacing(3)
        g_cap = QLabel("Detected Genre")
        g_cap.setProperty("class", "Muted")
        self._genre_val = QLabel("—")
        self._genre_val.setStyleSheet("color: #22D3EE; font-size: 18px; font-weight: 700;")
        self._genre_src = QLabel("Waiting for track")
        self._genre_src.setWordWrap(True)
        self._genre_src.setProperty("class", "Secondary")
        gb_layout.addWidget(g_cap)
        gb_layout.addWidget(self._genre_val)
        gb_layout.addWidget(self._genre_src)
        gp_layout.addWidget(genre_box)

        prof_box = QFrame()
        prof_box.setProperty("class", "SubBox")
        pr_layout = QHBoxLayout(prof_box)
        pr_layout.setContentsMargins(10, 8, 10, 8)
        pr_lbl = QLabel("Applied Profile")
        pr_lbl.setProperty("class", "Secondary")
        self._profile_val = QLabel("Flat")
        self._profile_val.setStyleSheet("font-weight: 700;")
        pr_layout.addWidget(pr_lbl)
        pr_layout.addStretch()
        pr_layout.addWidget(self._profile_val)
        gp_layout.addWidget(prof_box)

        btn_save = QPushButton("Save Custom EQ for This Song")
        btn_save.setProperty("class", "PrimaryBtn")
        btn_save.clicked.connect(self._save_override)
        btn_reset = QPushButton("Reset to Genre Default")
        btn_reset.setProperty("class", "SecondaryBtn")
        btn_reset.clicked.connect(self._clear_override)

        self._override_hint = QLabel("")
        self._override_hint.setProperty("class", "Muted")
        self._override_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)

        gp_layout.addWidget(btn_save)
        gp_layout.addWidget(btn_reset)
        gp_layout.addWidget(self._override_hint)
        gp_layout.addStretch()

        left_col.addWidget(gp_card, 1)
        layout.addLayout(left_col)

        # Right EQ Card
        eq_card = QFrame()
        eq_card.setProperty("class", "Panel")
        eq_layout = QVBoxLayout(eq_card)
        eq_layout.setContentsMargins(16, 16, 16, 16)
        eq_layout.setSpacing(12)

        hdr_row = QHBoxLayout()
        hdr_text = QVBoxLayout()
        eq_title = QLabel("10-Band Adaptive Equalizer")
        eq_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        eq_sub = QLabel("Synced with EasyEffects • Anti-clipping headroom active")
        eq_sub.setProperty("class", "Muted")
        hdr_text.addWidget(eq_title)
        hdr_text.addWidget(eq_sub)
        hdr_row.addLayout(hdr_text)
        hdr_row.addStretch()

        preamp_box = QFrame()
        preamp_box.setProperty("class", "SubBox")
        pa_layout = QHBoxLayout(preamp_box)
        pa_layout.setContentsMargins(10, 6, 10, 6)
        pa_lbl = QLabel("Preamp")
        pa_lbl.setProperty("class", "Muted")
        self._preamp_val = QLabel("0.0 dB")
        self._preamp_val.setStyleSheet("color: #22D3EE; font-weight: 700; font-size: 12px;")
        pa_layout.addWidget(pa_lbl)
        pa_layout.addSpacing(6)
        pa_layout.addWidget(self._preamp_val)
        hdr_row.addWidget(preamp_box)
        eq_layout.addLayout(hdr_row)

        self._curve_widget = EQCurveWidget()
        eq_layout.addWidget(self._curve_widget)

        # 10 Vertical Sliders
        sliders_row = QHBoxLayout()
        sliders_row.setSpacing(6)
        state = self._controller.get_state()
        for idx, freq in enumerate(state["band_labels"]):
            col = QVBoxLayout()
            col.setAlignment(Qt.AlignmentFlag.AlignHCenter)

            db_lbl = QLabel("0.0")
            db_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            db_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #94A3B8;")

            slider = QSlider(Qt.Orientation.Vertical)
            slider.setRange(-24, 24)  # 0.5 dB steps (-12.0 to +12.0)
            slider.setSingleStep(1)
            slider.setMinimumHeight(170)
            slider.valueChanged.connect(lambda val, i=idx: self._on_slider_moved(i, val))

            freq_lbl = QLabel(freq)
            freq_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            freq_lbl.setProperty("class", "Muted")

            col.addWidget(db_lbl)
            col.addWidget(slider, 1, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(freq_lbl)
            sliders_row.addLayout(col, 1)

            self._db_labels.append(db_lbl)
            self._sliders.append(slider)

        eq_layout.addLayout(sliders_row, 1)

        # Preset Strip
        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        for profile_name in state["profiles"]:
            btn = QPushButton(profile_name)
            btn.setProperty("class", "Pill")
            btn.clicked.connect(lambda _=False, p=profile_name: self._select_preset(p))
            preset_row.addWidget(btn)
            self._preset_buttons[profile_name] = btn
        preset_row.addStretch()
        eq_layout.addLayout(preset_row)

        # Footer summary bar
        footer = QFrame()
        footer.setProperty("class", "SubBox")
        ft_layout = QHBoxLayout(footer)
        ft_layout.setContentsMargins(12, 8, 12, 8)
        self._foot_tracks = QLabel("0 Tracks Cached")
        self._foot_tracks.setProperty("class", "Secondary")
        self._foot_top = QLabel("Top Genre: —")
        self._foot_top.setStyleSheet("color: #22D3EE; font-size: 12px; font-weight: 600;")
        ft_db = QLabel("SQLite: adaptive_eq.db")
        ft_db.setProperty("class", "Muted")
        ft_layout.addWidget(self._foot_tracks)
        ft_layout.addStretch()
        ft_layout.addWidget(self._foot_top)
        ft_layout.addStretch()
        ft_layout.addWidget(ft_db)
        eq_layout.addWidget(footer)

        layout.addWidget(eq_card, 1)
        return page

    def _build_stats_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        kpi1 = QFrame()
        kpi1.setProperty("class", "Panel")
        k1l = QVBoxLayout(kpi1)
        k1t = QLabel("UNIQUE TRACKS")
        k1t.setProperty("class", "Section")
        self._kpi_tracks = QLabel("0")
        self._kpi_tracks.setStyleSheet("font-size: 24px; font-weight: 700;")
        k1l.addWidget(k1t)
        k1l.addWidget(self._kpi_tracks)

        kpi2 = QFrame()
        kpi2.setProperty("class", "Panel")
        k2l = QVBoxLayout(kpi2)
        k2t = QLabel("TOTAL PLAYS")
        k2t.setProperty("class", "Section")
        self._kpi_plays = QLabel("0")
        self._kpi_plays.setStyleSheet("font-size: 24px; font-weight: 700; color: #22D3EE;")
        k2l.addWidget(k2t)
        k2l.addWidget(self._kpi_plays)

        kpi_row.addWidget(kpi1)
        kpi_row.addWidget(kpi2)
        layout.addLayout(kpi_row)

        genres_card = QFrame()
        genres_card.setProperty("class", "Panel")
        gc_layout = QVBoxLayout(genres_card)
        gc_title = QLabel("TOP GENRES")
        gc_title.setProperty("class", "Section")
        gc_layout.addWidget(gc_title)
        self._genres_container = QVBoxLayout()
        self._genres_container.setSpacing(8)
        gc_layout.addLayout(self._genres_container)
        layout.addWidget(genres_card)

        tracks_card = QFrame()
        tracks_card.setProperty("class", "Panel")
        tc_layout = QVBoxLayout(tracks_card)
        tc_title = QLabel("MOST PLAYED TRACKS")
        tc_title.setProperty("class", "Section")
        tc_layout.addWidget(tc_title)

        self._tracks_table = QTableWidget(0, 3)
        self._tracks_table.setHorizontalHeaderLabels(["Track", "Genre", "Plays"])
        self._tracks_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._tracks_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._tracks_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._tracks_table.verticalHeader().setVisible(False)
        self._tracks_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tc_layout.addWidget(self._tracks_table)
        layout.addWidget(tracks_card, 1)

        return page

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(_make_tray_icon(), self)
        tray.setToolTip("AdaptiveEQ")
        menu = QMenu()
        act_show = menu.addAction("Show AdaptiveEQ")
        act_show.triggered.connect(self._show_window)
        act_auto = menu.addAction("Toggle Auto EQ")
        act_auto.triggered.connect(self._toggle_auto)
        menu.addSeparator()
        act_quit = menu.addAction("Quit")
        act_quit.triggered.connect(QApplication.quit)
        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: self._show_window()
            if reason == QSystemTrayIcon.ActivationReason.Trigger
            else None
        )
        tray.show()
        self._tray = tray

    def _show_window(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._tray is not None and self._tray.isVisible():
            self.hide()
            event.ignore()
            return
        super().closeEvent(event)

    def _switch_tab(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        self._tab_now.setProperty("class", "PillActive" if index == 0 else "Pill")
        self._tab_stats.setProperty("class", "PillActive" if index == 1 else "Pill")
        self._repolish(self._tab_now, self._tab_stats)
        if index == 1:
            self._refresh_stats()

    @staticmethod
    def _repolish(*widgets: QWidget) -> None:
        for w in widgets:
            w.style().unpolish(w)
            w.style().polish(w)

    def _on_slider_moved(self, index: int, raw_value: int) -> None:
        db = raw_value / 2.0
        lbl = self._db_labels[index]
        lbl.setText(f"{db:+.1f}" if db != 0 else "0.0")
        lbl.setStyleSheet(
            f"font-size: 11px; font-weight: 600; color: {'#22D3EE' if db > 0 else '#94A3B8'};"
        )
        self._curve_widget.set_gains([s.value() / 2.0 for s in self._sliders])
        self._slider_debounce.start()

    def _commit_slider_gains(self) -> None:
        gains = [s.value() / 2.0 for s in self._sliders]
        self._controller.set_custom_gains(gains)
        self.refresh_ui()

    def _toggle_auto(self) -> None:
        state = self._controller.get_state()
        self._controller.set_auto_eq(not state["auto_eq"])
        self.refresh_ui()

    def _select_preset(self, profile: str) -> None:
        self._controller.select_profile(profile)
        self.refresh_ui()

    def _save_override(self) -> None:
        self._controller.save_override()
        self.refresh_ui()

    def _clear_override(self) -> None:
        self._controller.clear_override()
        self.refresh_ui()

    def refresh_ui(self) -> None:
        state = self._controller.get_state()

        if state["easyeffects_running"]:
            self._ee_badge.setText("EasyEffects Service Active")
            self._ee_badge.setStyleSheet(
                "background: #0D2B26; border: 1px solid #134E4A; color: #34D399;"
                "border-radius: 11px; padding: 4px 10px; font-size: 11px; font-weight: 600;"
            )
        else:
            self._ee_badge.setText("EasyEffects Not Running")
            self._ee_badge.setStyleSheet(
                "background: #2B1A1D; border: 1px solid #7F1D1D; color: #FCA5A5;"
                "border-radius: 11px; padding: 4px 10px; font-size: 11px; font-weight: 600;"
            )

        self._auto_btn.setText(f"AUTO EQ: {'ON' if state['auto_eq'] else 'OFF'}")
        self._auto_btn.setProperty("class", "AutoOn" if state["auto_eq"] else "Pill")
        self._repolish(self._auto_btn)

        track = state["track"]
        if track:
            self._song_title.setText(track["title"] or track["display_name"])
            self._song_artist.setText(track["artist"] or "Unknown Artist")
            self._song_album.setText(track["album"] or "")
            self._player_src.setText(f"Source: {track['player']} (MPRIS)")
            self._player_state.setText(track["status"])

        self._genre_val.setText(state["genre"] or "Unknown")
        if track:
            suffix = " (custom override saved)" if state["has_override"] else ""
            self._genre_src.setText(f"Resolved via: {state['genre_source']}{suffix}")
        else:
            self._genre_src.setText("Waiting for track")

        self._profile_val.setText(state["active_profile"])
        self._preamp_val.setText(f"{state['preamp']:.1f} dB")
        self._override_hint.setText(
            "Using your saved EQ for this song." if state["has_override"] else ""
        )

        # Update sliders without triggering valueChanged feedback loop
        for i, db in enumerate(state["gains"]):
            slider = self._sliders[i]
            if not slider.isSliderDown():
                slider.blockSignals(True)
                slider.setValue(int(round(db * 2)))
                slider.blockSignals(False)
            lbl = self._db_labels[i]
            lbl.setText(f"{db:+.1f}" if db != 0 else "0.0")
            lbl.setStyleSheet(
                f"font-size: 11px; font-weight: 600; color: {'#22D3EE' if db > 0 else '#94A3B8'};"
            )
        self._curve_widget.set_gains(state["gains"])

        for name, btn in self._preset_buttons.items():
            btn.setProperty("class", "PillActive" if state["active_profile"] == name else "Pill")
            self._repolish(btn)

        summary = state["summary"]
        self._foot_tracks.setText(f"{summary['unique_tracks']} Tracks Cached")
        top_g = summary["top_genre"]
        self._foot_top.setText(
            f"Top Genre: {top_g['genre']} ({top_g['plays']} plays)"
            if top_g
            else "Top Genre: —"
        )

        if self._stack.currentIndex() == 1:
            self._refresh_stats()

    def _refresh_stats(self) -> None:
        stats = self._controller.get_stats()
        self._kpi_tracks.setText(str(stats["unique_tracks"]))
        self._kpi_plays.setText(str(stats["total_plays"]))

        while self._genres_container.count():
            item = self._genres_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        top_genres = stats["top_genres"]
        max_plays = max((g["plays"] for g in top_genres), default=1)
        for g in top_genres[:6]:
            row = QWidget()
            rl = QVBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(4)
            hdr = QHBoxLayout()
            hdr.addWidget(QLabel(g["genre"]))
            hdr.addStretch()
            cnt = QLabel(f"{g['tracks']} tracks • {g['plays']} plays")
            cnt.setProperty("class", "Secondary")
            hdr.addWidget(cnt)
            bar = QProgressBar()
            bar.setRange(0, max_plays)
            bar.setValue(g["plays"])
            bar.setTextVisible(False)
            rl.addLayout(hdr)
            rl.addWidget(bar)
            self._genres_container.addWidget(row)

        tracks = stats["top_tracks"]
        self._tracks_table.setRowCount(len(tracks))
        for r, t in enumerate(tracks):
            name = f"{t['artist']} - {t['title']}" if t["artist"] else t["title"]
            self._tracks_table.setItem(r, 0, QTableWidgetItem(name))
            self._tracks_table.setItem(r, 1, QTableWidgetItem(t["genre"]))
            self._tracks_table.setItem(r, 2, QTableWidgetItem(str(t["plays"])))


def run_qt_app(controller: AdaptiveEQController) -> int:
    """Create the QApplication, wire the main window, and run the Qt event loop."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("AdaptiveEQ")
    app.setDesktopFileName("adaptiveeq")
    app.setStyleSheet(_STYLESHEET)

    window = AdaptiveEQWindow(controller)
    controller.set_on_change(window.notify_external_change)
    window.show()
    return app.exec()
