"""Native Qt 6 (PySide6) desktop UI for AdaptiveEQ, tailored for KDE Plasma."""

from __future__ import annotations

import math
import signal
import sys
import time
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGraphicsBlurEffect,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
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
)

from adaptive_eq.controller import AdaptiveEQController
from adaptive_eq.visualizer import NUM_BANDS, AudioSpectrumMonitor

_GOLD = "#DFBA00"
_PURPLE = "#8B5CF6"

_STYLESHEET = """
QMainWindow, QWidget#Root {
    background-color: #0F1115;
    color: #F1F5F9;
    font-family: Inter, "Noto Sans", sans-serif;
}
QFrame#TopBar {
    background-color: #14171D;
    border: 5px solid #2A3347;
    border-radius: 12px;
}
QFrame#NowPlayingCard {
    background-color: #14171D;
    border: 4px solid #202838;
    border-radius: 5px;
}
QFrame#GenreCard {
    background-color: #14171D;
    border: 5px solid #1E2432;
    border-radius: 7px;
}
QFrame#RightEQCard {
    background-color: #14171D;
    border: 5px solid #1E2534;
    border-radius: 5px;
}
QFrame#EQCanvasBox {
    background-color: transparent;
    border: none;
    border-radius: 5px;
}
QFrame.Panel {
    background-color: #14171D;
    border: 1px solid #2A3347;
    border-radius: 10px;
}
QFrame.SubBox {
    background-color: #191D25;
    border: none;
    border-radius: 8px;
}
QFrame#DetectedGenreBox {
    background-color: #191D25;
    border: none;
    border-radius: 8px;
}
QFrame#PreampBadge {
    background-color: #1D2433;
    border: 1px solid #2A3347;
    border-radius: 8px;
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
    border-radius: 7px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 500;
}
QPushButton.Pill:hover {
    border-color: #DFBA00;
    color: #F1F5F9;
}
QPushButton.TabInactive {
    background-color: #15181D;
    color: #94A3B8;
    border: 1px solid #2A3347;
    border-radius: 7px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton.TabInactive:hover {
    border-color: #DFBA00;
    color: #F1F5F9;
}
QPushButton.TabActive {
    background-color: #DFBA00;
    color: #081018;
    border: 1px solid #DFBA00;
    border-radius: 5px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton.PillActive {
    background-color: #DFBA00;
    color: #081018;
    border: 1px solid #DFBA00;
    border-radius: 13px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 700;
}
QPushButton.AutoOn {
    background-color: #164E63;
    color: #DFBA00;
    border: none;
    border-radius: 5px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton.AutoOff {
    background-color: #232B3D;
    color: #94A3B8;
    border: 1px solid #2A3347;
    border-radius: 5px;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton.PrimaryBtn {
    background-color: #DFBA00;
    color: #081018;
    border: none;
    border-radius: 8px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton.PrimaryBtn:hover {
    background-color: #F0CA14;
}
QPushButton.PrimaryBtn:pressed {
    background-color: #C4A300;
}
QPushButton.SecondaryBtn {
    background-color: #13162C;
    color: #94A3B8;
    border: none;
    border-radius: 8px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton.SecondaryBtn:hover {
    color: #F1F5F9;
    border: 1px solid #2A3347;
}
QPushButton.SecondaryBtn:pressed {
    background-color: #1E2444;
    color: #F1F5F9;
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
    background: #DFBA00;
    border-radius: 3px;
}
QSlider::handle:vertical {
    background: #F1F5F9;
    border: 2px solid #DFBA00;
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
    background-color: #191D25;
    border: 1px solid #2A3347;
    border-radius: 8px;
    gridline-color: #232A38;
    color: #F1F5F9;
    font-size: 12px;
}
QHeaderView::section {
    background-color: #14171D;
    color: #94A3B8;
    border: none;
    padding: 6px 8px;
    font-weight: 700;
    font-size: 11px;
}
QComboBox#SourcePicker {
    background-color: #191D25;
    color: #F1F5F9;
    border: 1px solid #2A3347;
    border-radius: 7px;
    padding: 5px 26px 5px 10px;
    font-size: 12px;
    font-weight: 500;
    min-height: 20px;
}
QComboBox#SourcePicker:hover {
    border-color: #DFBA00;
}
QComboBox#SourcePicker::drop-down {
    border: none;
    width: 24px;
}
QComboBox#SourcePicker::down-arrow {
    image: none;
}
QComboBox#SourcePicker QAbstractItemView {
    background-color: #191D25;
    color: #F1F5F9;
    border: 1px solid #2A3347;
    selection-background-color: #164E63;
    selection-color: #DFBA00;
}
"""


class _SignalBridge(QObject):
    state_changed = Signal()
    spectrum_ready = Signal(list)


class _SourceComboBox(QComboBox):
    """QComboBox with a crisp gold caret-down chevron matching the FigCraft design."""

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx = float(self.width()) - 14.0
        cy = float(self.height()) / 2.0
        chev = QPainterPath(QPointF(cx - 4.0, cy - 2.0))
        chev.lineTo(cx, cy + 2.5)
        chev.lineTo(cx + 4.0, cy - 2.0)
        p.setPen(QPen(QColor(_GOLD), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(chev)


class SpectrumVisualizerWidget(QWidget):
    """Real-time LED dot-matrix audio spectrum analyzer."""

    def __init__(self, num_bands: int = NUM_BANDS, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._bands: list[float] = [0.0] * num_bands
        self.setMinimumHeight(96)

    def set_bands(self, bands: list[float]) -> None:
        self._bands = list(bands)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(1, 1, -1, -1)
        p.setBrush(QColor("#101319"))
        p.setPen(QPen(QColor("#232A38"), 1))
        p.drawRoundedRect(rect, 8, 8)

        cols = len(self._bands)
        if cols == 0:
            return

        pad_x = 12.0
        pad_y = 10.0
        usable_w = max(1.0, float(self.width()) - 2.0 * pad_x)
        usable_h = max(1.0, float(self.height()) - 2.0 * pad_y)

        rows = max(6, int(usable_h // 9))
        col_step = usable_w / cols
        row_step = usable_h / rows
        dot_r = min(2.4, min(col_step, row_step) * 0.28)

        p.setPen(Qt.PenStyle.NoPen)
        for c, val in enumerate(self._bands):
            cx = pad_x + (c + 0.5) * col_step
            lit_rows = int(round(max(0.0, min(1.0, val)) * rows))
            for r in range(rows):
                # r=0 is bottom row, r=rows-1 is top peak row
                cy = self.height() - pad_y - (r + 0.5) * row_step
                if r < lit_rows:
                    ratio = r / max(1, rows - 1)
                    if ratio > 0.78:
                        color = QColor(_PURPLE)
                    elif ratio > 0.55:
                        color = QColor("#22D3EE")
                    else:
                        color = QColor(_GOLD)
                else:
                    color = QColor("#1C222E")
                p.setBrush(color)
                p.drawEllipse(QPointF(cx, cy), dot_r, dot_r)


class _LogoWidget(QWidget):
    """Gradient logo square with wave icon matching the FigCraft design."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(32, 32)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        grad = QLinearGradient(0, 0, 32, 32)
        grad.setColorAt(0.0, QColor("#22D3EE"))
        grad.setColorAt(1.0, QColor("#8B5CF6"))
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(0, 0, 32, 32, 8, 8)
        p.setPen(QPen(QColor("#081018"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        wave = QPainterPath(QPointF(6, 16))
        for x, y in ((10, 16), (13, 10), (17, 22), (21, 13), (24, 16), (26, 16)):
            wave.lineTo(x, y)
        p.drawPath(wave)


class _AlbumArtWidget(QWidget):
    """Dark gradient vinyl album-art placeholder with gold center dot."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(68, 68)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        grad = QLinearGradient(0, 0, 68, 68)
        grad.setColorAt(0.0, QColor("#1E293B"))
        grad.setColorAt(0.5, QColor("#312E81"))
        grad.setColorAt(1.0, QColor("#0E7490"))
        p.setBrush(grad)
        p.setPen(QPen(QColor("#2A3347"), 1))
        p.drawRoundedRect(0.5, 0.5, 67, 67, 10, 10)

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(165, 243, 252, 165), 1.5))
        p.drawEllipse(QPointF(34, 34), 19, 19)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(_GOLD))
        p.drawEllipse(QPointF(34, 34), 5, 5)


_DEFAULT_EQ_WALLPAPER = Path("/home/Dion/Pictures/wallpaper/mountain-range-9842371.jpg")


def _blur_pixmap(source: QPixmap, radius: float = 28.0) -> QPixmap:
    """Pre-blur a QPixmap once using QGraphicsBlurEffect (zero per-frame cost)."""
    if source.isNull():
        return source
    # Downscale slightly before blurring for smoother, faster bokeh-style blur
    small = source.scaled(
        900, 600,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    scene = QGraphicsScene()
    item = QGraphicsPixmapItem(small)
    blur = QGraphicsBlurEffect()
    blur.setBlurRadius(radius)
    blur.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
    item.setGraphicsEffect(blur)
    scene.addItem(item)

    result = QPixmap(small.size())
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    scene.render(painter, QRectF(result.rect()), QRectF(small.rect()))
    painter.end()
    return result


class _EQCanvasBox(QFrame):
    """Equalizer section frame with a softly blurred wallpaper glass background."""

    def __init__(
        self,
        wallpaper_path: Path = _DEFAULT_EQ_WALLPAPER,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("EQCanvasBox")
        raw = QPixmap(str(wallpaper_path)) if wallpaper_path.exists() else QPixmap()
        self._blurred = _blur_pixmap(raw, radius=26.0) if not raw.isNull() else QPixmap()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        clip = QPainterPath()
        clip.addRoundedRect(rect, 5.0, 5.0)
        p.setClipPath(clip)

        if not self._blurred.isNull():
            # Scale-to-cover (crop centered)
            scaled = self._blurred.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = (self.width() - scaled.width()) // 2
            sy = (self.height() - scaled.height()) // 2
            p.drawPixmap(sx, sy, scaled)
            # Dark frosted scrim so sliders/labels stay ultra crisp
            p.fillRect(self.rect(), QColor(12, 14, 19, 208))
        else:
            p.fillRect(self.rect(), QColor("#101319"))

        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#DCE2EC"), 1.0))
        p.drawPath(clip)


class EQCurveWidget(QWidget):
    """Overlay that paints the gold Bezier EQ wave directly through the 10 slider knobs."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._gains: list[float] = [0.0] * 10
        self._sliders: list[QSlider] = []
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def bind_sliders(self, sliders: list[QSlider]) -> None:
        self._sliders = sliders
        self.update()

    def set_gains(self, gains: list[float]) -> None:
        self._gains = list(gains)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._sliders or len(self._sliders) != len(self._gains):
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Compute exact knob centers from the live QSlider geometry
        pts: list[QPointF] = []
        groove_top = None
        groove_bottom = None
        handle_pad = 7.0  # half of 14px handle height

        parent = self.parentWidget()
        for slider, db in zip(self._sliders, self._gains):
            top_left = slider.mapTo(parent, QPoint(0, 0)) if parent else slider.pos()
            cx = top_left.x() + slider.width() / 2.0 - self.x()
            g_top = top_left.y() + handle_pad - self.y()
            g_h = max(1.0, slider.height() - 2.0 * handle_pad)
            if groove_top is None:
                groove_top = g_top
                groove_bottom = g_top + g_h
            clamped = max(-12.0, min(12.0, db))
            cy = g_top + ((12.0 - clamped) / 24.0) * g_h
            pts.append(QPointF(cx, cy))

        # +6, 0, -6 dB reference lines aligned with the slider groove
        if groove_top is not None and groove_bottom is not None:
            g_h = groove_bottom - groove_top
            left_x = max(8.0, pts[0].x() - 22.0)
            right_x = min(float(self.width()) - 8.0, pts[-1].x() + 22.0)
            dashed = QPen(QColor("#222A3A"), 1, Qt.PenStyle.DashLine)
            solid = QPen(QColor("#334155"), 1, Qt.PenStyle.SolidLine)
            for ratio, pen in ((0.25, dashed), (0.5, solid), (0.75, dashed)):
                y = groove_top + ratio * g_h
                painter.setPen(pen)
                painter.drawLine(QPointF(left_x, y), QPointF(right_x, y))

        path = QPainterPath(pts[0])
        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            mx = (p0.x() + p1.x()) / 2.0
            path.cubicTo(QPointF(mx, p0.y()), QPointF(mx, p1.y()), p1)

        painter.setPen(QPen(QColor(_GOLD), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(path)


class SquigglyProgressBar(QWidget):
    """Android Material You-style wiggly playback progress wave with click/drag seek."""

    def __init__(
        self,
        on_seek: Optional[Callable[[float], None]] = None,
        on_preview: Optional[Callable[[float], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._progress: float = 0.0
        self._playing: bool = False
        self._phase: float = 0.0
        self._dragging: bool = False
        self._on_seek = on_seek
        self._on_preview = on_preview
        self.setFixedHeight(24)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_progress(self, progress: float, playing: bool) -> None:
        if self._dragging:
            return
        self._progress = max(0.0, min(1.0, progress))
        self._playing = playing
        self.update()

    def advance_wave(self) -> None:
        if self._playing and self._progress > 0.0 and not self._dragging:
            self._phase = (self._phase + 0.18) % (2.0 * math.pi)
            self.update()

    def _ratio_from_x(self, x: float) -> float:
        pad = 6.0
        usable = max(1.0, self.width() - 2.0 * pad)
        return max(0.0, min(1.0, (x - pad) / usable))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            ratio = self._ratio_from_x(event.position().x())
            self._progress = ratio
            self.update()
            if self._on_preview is not None:
                self._on_preview(ratio)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        ratio = self._ratio_from_x(event.position().x())
        if self._dragging:
            self._progress = ratio
            self.update()
            if self._on_preview is not None:
                self._on_preview(ratio)
        elif self._on_preview is not None:
            self._on_preview(ratio)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            ratio = self._ratio_from_x(event.position().x())
            self._progress = ratio
            self.update()
            if self._on_seek is not None:
                self._on_seek(ratio)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        pad = 6.0
        w = max(1.0, float(self.width()) - 2.0 * pad)
        cy = self.height() / 2.0
        split_x = pad + self._progress * w

        # Unplayed straight track
        if split_x < pad + w:
            p.setPen(QPen(QColor("#232B3D"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(split_x, cy), QPointF(pad + w, cy))

        # Played squiggly wave
        if self._progress > 0.005:
            amp = 3.2 if self._playing else 2.2
            freq = 0.24
            wave = QPainterPath(QPointF(pad, cy + amp * math.sin(-self._phase)))
            x = pad + 2.0
            while x <= split_x:
                y = cy + amp * math.sin((x - pad) * freq - self._phase)
                wave.lineTo(x, y)
                x += 2.0
            end_y = cy + amp * math.sin((split_x - pad) * freq - self._phase)
            wave.lineTo(split_x, end_y)
            p.setPen(QPen(QColor(_GOLD), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPath(wave)

        # Playhead capsule thumb
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#F1F5F9"))
        p.drawRoundedRect(split_x - 2.0, cy - 6.5, 4.0, 13.0, 2.0, 2.0)


def _fmt_time(seconds: float) -> str:
    total = max(0, int(seconds))
    mins, secs = divmod(total, 60)
    hrs, mins = divmod(mins, 60)
    if hrs:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def _make_tray_icon() -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(_GOLD))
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
        self._slider_debounce.setInterval(180)
        self._slider_debounce.timeout.connect(self._commit_slider_gains)

        self.setWindowTitle("AdaptiveEQ")
        self.setMinimumSize(980, 650)
        self.resize(1044, 710)
        self.setWindowIcon(_make_tray_icon())

        self._sliders: list[QSlider] = []
        self._db_labels: list[QLabel] = []
        self._preset_buttons: dict[str, QPushButton] = {}
        self._tray: Optional[QSystemTrayIcon] = None
        self._duration_sec: float = 0.0
        self._seek_lock_until: float = 0.0

        self._build_ui()
        self._setup_tray()
        self._setup_shortcuts()
        self.refresh_ui()

        self._spectrum_monitor = AudioSpectrumMonitor(
            on_bands=self._bridge.spectrum_ready.emit
        )
        self._bridge.spectrum_ready.connect(self._visualizer.set_bands)
        self._spectrum_monitor.start()

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(1000)
        self._poll_timer.timeout.connect(self._tick_poll)
        self._poll_timer.start()

        self._wave_timer = QTimer(self)
        self._wave_timer.setInterval(70)
        self._wave_timer.timeout.connect(self._squiggly.advance_wave)
        self._wave_timer.start()

    def notify_external_change(self) -> None:
        """Thread-safe trigger called from the playerctl listener thread."""
        self._bridge.state_changed.emit()

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)

        root_wrap = QHBoxLayout(root)
        root_wrap.setContentsMargins(0, 0, 0, 0)
        root_wrap.setAlignment(Qt.AlignmentFlag.AlignCenter)

        content = QWidget()
        content.setObjectName("ContentContainer")
        content.setMaximumSize(1240, 820)
        outer = QVBoxLayout(content)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(14)
        root_wrap.addWidget(content, 1)

        # Top Bar
        topbar = QFrame()
        topbar.setObjectName("TopBar")
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(16, 10, 16, 10)
        top_layout.setSpacing(12)

        title = QLabel("AdaptiveEQ")
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #F1F5F9;")

        top_layout.addWidget(_LogoWidget())
        top_layout.addWidget(title)
        top_layout.addStretch()

        self._tab_now = QPushButton("Now Playing")
        self._tab_now.setProperty("class", "TabActive")
        self._tab_now.clicked.connect(lambda: self._switch_tab(0))

        self._tab_stats = QPushButton("Stats")
        self._tab_stats.setProperty("class", "TabInactive")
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
        np_card.setObjectName("NowPlayingCard")
        np_card.setFixedWidth(314)
        np_layout = QVBoxLayout(np_card)
        np_layout.setContentsMargins(16, 16, 16, 16)
        np_layout.setSpacing(14)

        lbl_np = QLabel("NOW PLAYING")
        lbl_np.setProperty("class", "Section")
        np_layout.addWidget(lbl_np)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(14)
        meta_row.addWidget(_AlbumArtWidget())

        meta_text = QVBoxLayout()
        meta_text.setSpacing(3)
        self._song_title = QLabel("Waiting for playback...")
        self._song_title.setWordWrap(True)
        self._song_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #F1F5F9;")
        self._song_artist = QLabel("Play a track in Spotify, VLC, or browser")
        self._song_artist.setWordWrap(True)
        self._song_artist.setProperty("class", "Secondary")
        self._song_album = QLabel("")
        self._song_album.setWordWrap(True)
        self._song_album.setProperty("class", "Muted")
        meta_text.addWidget(self._song_title)
        meta_text.addWidget(self._song_artist)
        meta_text.addWidget(self._song_album)
        meta_text.addStretch()
        meta_row.addLayout(meta_text, 1)
        np_layout.addLayout(meta_row)

        # Android-style Squiggly Playback Wave + Time
        self._squiggly = SquigglyProgressBar(
            on_seek=self._on_seek,
            on_preview=self._on_seek_preview,
        )
        np_layout.addWidget(self._squiggly)

        time_row = QHBoxLayout()
        time_row.setContentsMargins(2, 0, 2, 0)
        self._time_pos = QLabel("0:00")
        self._time_pos.setProperty("class", "Muted")
        self._time_dur = QLabel("0:00")
        self._time_dur.setProperty("class", "Muted")
        time_row.addWidget(self._time_pos)
        time_row.addStretch()
        time_row.addWidget(self._time_dur)
        np_layout.addLayout(time_row)

        # Transport Controls: Prev, Rewind 10s, Play/Pause, Forward 10s, Next
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(6)

        def _ctrl_btn(text: str, tip: str, action: str, primary: bool = False) -> QPushButton:
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if primary:
                b.setStyleSheet(
                    f"background: {_GOLD}; color: #081018; border: none; border-radius: 15px;"
                    "font-size: 13px; font-weight: 700; min-width: 44px; height: 30px;"
                )
            else:
                b.setStyleSheet(
                    "background: #FFFFFF; color: #081018; border: 1px solid #2A3347; border-radius: 7px;"
                    "font-size: 11px; font-weight: 700; height: 28px; padding: 0 9px;"
                )
            b.clicked.connect(lambda: self._media_action(action))
            return b

        self._btn_prev = _ctrl_btn("⏮", "Previous track", "previous")
        self._btn_rew = _ctrl_btn("-10s", "Rewind 10 seconds", "10-")
        self._btn_play = _ctrl_btn("▶", "Play / Pause", "play-pause", primary=True)
        self._btn_fwd = _ctrl_btn("+10s", "Forward 10 seconds", "10+")
        self._btn_next = _ctrl_btn("⏭", "Next track", "next")

        ctrl_row.addWidget(self._btn_prev)
        ctrl_row.addWidget(self._btn_rew)
        ctrl_row.addStretch()
        ctrl_row.addWidget(self._btn_play)
        ctrl_row.addStretch()
        ctrl_row.addWidget(self._btn_fwd)
        ctrl_row.addWidget(self._btn_next)
        np_layout.addLayout(ctrl_row)

        src_row = QHBoxLayout()
        src_row.setSpacing(8)
        src_box = QFrame()
        src_box.setStyleSheet(
            "QFrame { background-color: #191D25; border: 1px solid #2A3347; border-radius: 7px; }"
        )
        src_box_layout = QHBoxLayout(src_box)
        src_box_layout.setContentsMargins(10, 5, 10, 5)
        src_lbl = QLabel("Source:")
        src_lbl.setStyleSheet("color: #F1F5F9; font-size: 12px; font-weight: 500; border: none;")
        src_box_layout.addWidget(src_lbl)

        self._source_combo = _SourceComboBox()
        self._source_combo.setObjectName("SourcePicker")
        self._source_combo.setToolTip("Choose which media player AdaptiveEQ listens to")
        self._source_combo.currentIndexChanged.connect(self._on_source_selected)
        src_row.addWidget(src_box)
        src_row.addWidget(self._source_combo, 1)
        np_layout.addLayout(src_row)

        left_col.addWidget(np_card)

        # Genre & Mapping Card
        gp_card = QFrame()
        gp_card.setObjectName("GenreCard")
        gp_card.setFixedWidth(314)
        gp_layout = QVBoxLayout(gp_card)
        gp_layout.setContentsMargins(16, 16, 16, 16)
        gp_layout.setSpacing(12)

        lbl_gp = QLabel("GENRE & PRESET")
        lbl_gp.setProperty("class", "Section")
        gp_layout.addWidget(lbl_gp)

        tiles_row = QHBoxLayout()
        tiles_row.setSpacing(8)

        genre_tile = QFrame()
        genre_tile.setStyleSheet(
            "QFrame { background-color: #191D25; border: 1px solid #262E3E; border-radius: 8px; }"
        )
        gt_layout = QVBoxLayout(genre_tile)
        gt_layout.setContentsMargins(12, 10, 12, 10)
        gt_layout.setSpacing(2)
        gt_cap = QLabel("GENRE")
        gt_cap.setStyleSheet("color: #64748B; font-size: 9px; font-weight: 700; letter-spacing: 1px; border: none;")
        self._genre_val = QLabel("—")
        self._genre_val.setStyleSheet(f"color: {_GOLD}; font-size: 16px; font-weight: 700; border: none;")
        gt_layout.addWidget(gt_cap)
        gt_layout.addWidget(self._genre_val)

        preset_tile = QFrame()
        preset_tile.setStyleSheet(
            "QFrame { background-color: #191D25; border: 1px solid #262E3E; border-radius: 8px; }"
        )
        pt_layout = QVBoxLayout(preset_tile)
        pt_layout.setContentsMargins(12, 10, 12, 10)
        pt_layout.setSpacing(2)
        pt_cap = QLabel("PRESET")
        pt_cap.setStyleSheet("color: #64748B; font-size: 9px; font-weight: 700; letter-spacing: 1px; border: none;")
        self._profile_val = QLabel("Flat")
        self._profile_val.setStyleSheet("color: #F1F5F9; font-size: 16px; font-weight: 700; border: none;")
        pt_layout.addWidget(pt_cap)
        pt_layout.addWidget(self._profile_val)

        tiles_row.addWidget(genre_tile, 3)
        tiles_row.addWidget(preset_tile, 2)
        gp_layout.addLayout(tiles_row)

        self._visualizer = SpectrumVisualizerWidget()
        self._visualizer.setMaximumHeight(160)
        gp_layout.addWidget(self._visualizer, 1)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)
        self._btn_save = QPushButton("Save EQ")
        self._btn_save.setToolTip("Save current EQ for this song")
        self._btn_save.setProperty("class", "PrimaryBtn")
        self._btn_save.clicked.connect(self._save_override)

        self._btn_reset = QPushButton("Reset")
        self._btn_reset.setToolTip("Reset to genre default")
        self._btn_reset.setProperty("class", "SecondaryBtn")
        self._btn_reset.clicked.connect(self._clear_override)

        actions_row.addWidget(self._btn_save, 2)
        actions_row.addWidget(self._btn_reset, 1)
        gp_layout.addLayout(actions_row)

        left_col.addWidget(gp_card, 1)
        layout.addLayout(left_col)

        # Right EQ Card
        eq_card = QFrame()
        eq_card.setObjectName("RightEQCard")
        eq_layout = QVBoxLayout(eq_card)
        eq_layout.setContentsMargins(18, 18, 18, 18)
        eq_layout.setSpacing(14)

        hdr_row = QHBoxLayout()
        eq_title = QLabel("Adaptive Equalizer")
        eq_title.setStyleSheet("font-size: 20px; font-weight: 700; color: #F1F5F9;")
        hdr_row.addWidget(eq_title)
        hdr_row.addStretch()

        preamp_box = QFrame()
        preamp_box.setObjectName("PreampBadge")
        pa_layout = QHBoxLayout(preamp_box)
        pa_layout.setContentsMargins(12, 6, 12, 6)
        pa_lbl = QLabel("Preamp")
        pa_lbl.setProperty("class", "Muted")
        self._preamp_val = QLabel("0.0 dB")
        self._preamp_val.setStyleSheet(f"color: {_GOLD}; font-weight: 700; font-size: 12px;")
        pa_layout.addWidget(pa_lbl)
        pa_layout.addSpacing(8)
        pa_layout.addWidget(self._preamp_val)
        hdr_row.addWidget(preamp_box)
        eq_layout.addLayout(hdr_row)

        # EQ Curve & Sliders inside crisp white-bordered #06070B box
        # Put EQCurveWidget and the 10 sliders in the SAME QGridLayout cell (0, 0)
        # so the Bezier wave passes directly through every slider knob.
        eq_canvas = _EQCanvasBox()
        canvas_grid = QGridLayout(eq_canvas)
        canvas_grid.setContentsMargins(12, 14, 12, 12)

        sliders_host = QWidget()
        sliders_host.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        sliders_row = QHBoxLayout(sliders_host)
        sliders_row.setContentsMargins(0, 0, 0, 0)
        sliders_row.setSpacing(6)
        state = self._controller.get_state()
        for idx, freq in enumerate(state["band_labels"]):
            col = QVBoxLayout()
            col.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            col.setSpacing(6)

            db_lbl = QLabel("0.0")
            db_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            db_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {_GOLD};")

            slider = QSlider(Qt.Orientation.Vertical)
            slider.setRange(-24, 24)
            slider.setSingleStep(1)
            slider.setMinimumHeight(210)
            slider.valueChanged.connect(lambda val, i=idx: self._on_slider_moved(i, val))
            slider.sliderReleased.connect(self._commit_slider_gains)

            freq_lbl = QLabel(freq)
            freq_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            freq_lbl.setProperty("class", "Muted")

            col.addWidget(db_lbl)
            col.addWidget(slider, 1, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(freq_lbl)
            sliders_row.addLayout(col, 1)

            self._db_labels.append(db_lbl)
            self._sliders.append(slider)

        self._curve_widget = EQCurveWidget()
        self._curve_widget.bind_sliders(self._sliders)

        canvas_grid.addWidget(sliders_host, 0, 0)
        canvas_grid.addWidget(self._curve_widget, 0, 0)
        eq_layout.addWidget(eq_canvas, 1)

        # Preset Strip + EasyEffects Active badge
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        for profile_name in state["profiles"]:
            btn = QPushButton(profile_name)
            btn.setProperty("class", "Pill")
            btn.clicked.connect(lambda _=False, p=profile_name: self._select_preset(p))
            preset_row.addWidget(btn)
            self._preset_buttons[profile_name] = btn

        self._ee_badge = QLabel("● Active")
        self._ee_badge.setStyleSheet(
            "background: #0D2B26; border: 1px solid #134E4A; color: #34D399;"
            "border-radius: 12px; padding: 5px 12px; font-size: 11px; font-weight: 600;"
        )
        preset_row.addStretch()
        preset_row.addWidget(self._ee_badge)
        eq_layout.addLayout(preset_row)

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
        self._kpi_tracks.setStyleSheet("font-size: 24px; font-weight: 700; color: #F1F5F9;")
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

    def _setup_shortcuts(self) -> None:
        self._undo_shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        self._undo_shortcut.activated.connect(self._undo_eq)
        self._redo_shortcut = QShortcut(QKeySequence("Ctrl+Y"), self)
        self._redo_shortcut.activated.connect(self._redo_eq)

    def _undo_eq(self) -> None:
        if self._controller.undo():
            self._refresh_eq_controls_only()

    def _redo_eq(self) -> None:
        if self._controller.redo():
            self._refresh_eq_controls_only()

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
        self._spectrum_monitor.start()
        self._wave_timer.start()
        self._poll_timer.start()
        self.refresh_ui()
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._tray is not None and self._tray.isVisible():
            self._poll_timer.stop()
            self._wave_timer.stop()
            self._spectrum_monitor.stop()
            self.hide()
            event.ignore()
            return
        self._poll_timer.stop()
        self._wave_timer.stop()
        self._spectrum_monitor.stop()
        event.accept()
        QApplication.quit()

    def _switch_tab(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        self._tab_now.setProperty("class", "TabActive" if index == 0 else "TabInactive")
        self._tab_stats.setProperty("class", "TabActive" if index == 1 else "TabInactive")
        self._repolish(self._tab_now, self._tab_stats)
        if index == 1:
            self._refresh_stats()

    @staticmethod
    def _repolish(*widgets: QWidget) -> None:
        for w in widgets:
            w.style().unpolish(w)
            w.style().polish(w)

    def _style_slider(self, index: int, db: float) -> None:
        lbl = self._db_labels[index]
        lbl.setText(f"{db:+.1f}" if db != 0 else "0.0")
        lbl.setStyleSheet(
            f"font-size: 11px; font-weight: 600; color: {_GOLD if db > 0 else '#94A3B8'};"
        )
        accent = _GOLD if db >= 0 else _PURPLE
        self._sliders[index].setStyleSheet(
            f"QSlider::add-page:vertical {{ background: {accent}; border-radius: 3px; }}"
            f"QSlider::handle:vertical {{ background: #F1F5F9; border: 2px solid {accent}; "
            f"height: 14px; width: 14px; margin: 0 -5px; border-radius: 8px; }}"
        )

    def _on_slider_moved(self, index: int, raw_value: int) -> None:
        db = raw_value / 2.0
        self._style_slider(index, db)
        self._curve_widget.set_gains([s.value() / 2.0 for s in self._sliders])
        self._slider_debounce.start()

    def _refresh_eq_controls_only(self) -> None:
        """Fast in-memory UI update for EQ sliders/pills (zero subprocess calls)."""
        self._preamp_val.setText(f"{self._controller.preamp:.1f} dB")
        if self._controller.has_override:
            self._profile_val.setText(f"{self._controller.active_profile} ★")
            self._profile_val.setStyleSheet(f"color: {_GOLD}; font-size: 16px; font-weight: 700; border: none;")
        else:
            self._profile_val.setText(self._controller.active_profile)
            self._profile_val.setStyleSheet("color: #F1F5F9; font-size: 16px; font-weight: 700; border: none;")

        for i, db in enumerate(self._controller.gains):
            slider = self._sliders[i]
            if not slider.isSliderDown():
                slider.blockSignals(True)
                slider.setValue(int(round(db * 2)))
                slider.blockSignals(False)
            self._style_slider(i, db)
        self._curve_widget.set_gains(self._controller.gains)

        for name, btn in self._preset_buttons.items():
            btn.setProperty("class", "PillActive" if self._controller.active_profile == name else "Pill")
            self._repolish(btn)

    def _commit_slider_gains(self) -> None:
        self._slider_debounce.stop()
        gains = [s.value() / 2.0 for s in self._sliders]
        self._controller.set_custom_gains(gains)
        self._refresh_eq_controls_only()

    def _toggle_auto(self) -> None:
        self._controller.set_auto_eq(not self._controller.auto_eq)
        self._auto_btn.setText(f"AUTO EQ: {'ON' if self._controller.auto_eq else 'OFF'}")
        self._auto_btn.setProperty("class", "AutoOn" if self._controller.auto_eq else "AutoOff")
        self._repolish(self._auto_btn)
        self._refresh_eq_controls_only()

    def _select_preset(self, profile: str) -> None:
        self._controller.select_profile(profile)
        self._refresh_eq_controls_only()

    def _save_override(self) -> None:
        self._controller.save_override()
        self._refresh_eq_controls_only()

    def _clear_override(self) -> None:
        self._controller.clear_override()
        self._refresh_eq_controls_only()

    def _media_action(self, action: str) -> None:
        self._controller.media_control(action)
        QTimer.singleShot(180, self._tick_poll)
        QTimer.singleShot(550, self._tick_poll)

    def _on_seek_preview(self, ratio: float) -> None:
        if self._duration_sec > 0:
            target = ratio * self._duration_sec
            self._squiggly.setToolTip(f"Jump to {_fmt_time(target)}")
            if self._squiggly._dragging:
                self._time_pos.setText(_fmt_time(target))

    def _on_seek(self, ratio: float) -> None:
        if self._duration_sec <= 0:
            _, self._duration_sec, _ = self._controller.get_progress()
        if self._duration_sec > 0:
            target = ratio * self._duration_sec
            self._time_pos.setText(_fmt_time(target))
            self._seek_lock_until = time.monotonic() + 0.9
            self._controller.seek(target)

    def _on_source_selected(self, index: int) -> None:
        if index < 0:
            return
        source = self._source_combo.itemData(index)
        if source:
            self._seek_lock_until = 0.0
            self._duration_sec = 0.0
            self._controller.set_selected_source(str(source))
            self.refresh_ui()
            QTimer.singleShot(250, self._tick_poll)

    def _sync_source_combo(self, state: dict) -> None:
        if self._source_combo.view().isVisible():
            return
        selected = state.get("selected_source", "auto")
        sources = list(state.get("available_sources", []))
        if selected != "auto" and selected not in sources:
            sources.append(selected)

        active_name = state["track"]["player"] if state["track"] else None
        auto_label = f"Auto ({active_name})" if active_name else "Auto"
        desired = [("auto", auto_label), *((s, s) for s in sources)]

        existing = [
            (self._source_combo.itemData(i), self._source_combo.itemText(i))
            for i in range(self._source_combo.count())
        ]
        self._source_combo.blockSignals(True)
        if existing != desired:
            self._source_combo.clear()
            for val, label in desired:
                self._source_combo.addItem(label, val)
        idx = self._source_combo.findData(selected)
        if idx >= 0:
            self._source_combo.setCurrentIndex(idx)
        self._source_combo.blockSignals(False)

    def _tick_poll(self) -> None:
        state = self._controller.get_state()
        self._sync_source_combo(state)
        hint = state["track"]["status"] if state["track"] else "Idle"
        self._refresh_progress(hint)

    def _refresh_progress(self, status_hint: str) -> None:
        if time.monotonic() < self._seek_lock_until:
            return
        pos, dur, live_status = self._controller.get_progress()
        # Ignore transient Idle/0.0 responses (e.g., playerctl timeout while switching sources)
        if live_status == "Idle" and dur <= 0.0 and self._duration_sec > 0.0:
            return
        self._duration_sec = dur
        status = live_status if live_status != "Idle" else status_hint
        playing = status.lower() == "playing"
        self._btn_play.setText("⏸" if playing else "▶")
        self._time_pos.setText(_fmt_time(pos))
        self._time_dur.setText(_fmt_time(dur))
        ratio = (pos / dur) if dur > 0 else 0.0
        self._squiggly.set_progress(ratio, playing)

    def refresh_ui(self) -> None:
        state = self._controller.get_state()

        if state["easyeffects_running"]:
            self._ee_badge.setText("● Active")
            self._ee_badge.setToolTip("EasyEffects service is running")
            self._ee_badge.setStyleSheet(
                "background: #0D2B26; border: 1px solid #134E4A; color: #34D399;"
                "border-radius: 7px; padding: 5px 12px; font-size: 11px; font-weight: 600;"
            )
        else:
            self._ee_badge.setText("● Offline")
            self._ee_badge.setToolTip("EasyEffects service is not running")
            self._ee_badge.setStyleSheet(
                "background: #2B1A1D; border: 1px solid #7F1D1D; color: #FCA5A5;"
                "border-radius: 7px; padding: 5px 12px; font-size: 11px; font-weight: 600;"
            )

        self._auto_btn.setText(f"AUTO EQ: {'ON' if state['auto_eq'] else 'OFF'}")
        self._auto_btn.setProperty("class", "AutoOn" if state["auto_eq"] else "AutoOff")
        self._repolish(self._auto_btn)

        self._sync_source_combo(state)
        track = state["track"]
        if track:
            self._song_title.setText(track["title"] or track["display_name"])
            self._song_artist.setText(track["artist"] or "Unknown Artist")
            self._song_album.setText(track["album"] or "")
            self._refresh_progress(track["status"])
        else:
            self._refresh_progress("Idle")

        self._genre_val.setText(state["genre"] or "Unknown")
        self._genre_val.setToolTip(f"Source: {state['genre_source']}")
        if state["has_override"]:
            self._profile_val.setText(f"{state['active_profile']} ★")
            self._profile_val.setStyleSheet(f"color: {_GOLD}; font-size: 16px; font-weight: 700; border: none;")
        else:
            self._profile_val.setText(state["active_profile"])
            self._profile_val.setStyleSheet("color: #F1F5F9; font-size: 16px; font-weight: 700; border: none;")
        self._preamp_val.setText(f"{state['preamp']:.1f} dB")

        for i, db in enumerate(state["gains"]):
            slider = self._sliders[i]
            if not slider.isSliderDown():
                slider.blockSignals(True)
                slider.setValue(int(round(db * 2)))
                slider.blockSignals(False)
            self._style_slider(i, db)
        self._curve_widget.set_gains(state["gains"])

        for name, btn in self._preset_buttons.items():
            btn.setProperty("class", "PillActive" if state["active_profile"] == name else "Pill")
            self._repolish(btn)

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
        bar_colors = ("#22D3EE", "#8B5CF6", "#10B981", "#F59E0B", "#DFBA00", "#38BDF8")
        for idx, g in enumerate(top_genres[:6]):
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
            bar.setStyleSheet(
                f"QProgressBar::chunk {{ background-color: {bar_colors[idx % len(bar_colors)]}; border-radius: 4px; }}"
            )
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
    app.setStyleSheet(_STYLESHEET)

    window = AdaptiveEQWindow(controller)
    controller.set_on_change(window.notify_external_change)

    def _cleanup() -> None:
        window._poll_timer.stop()
        window._wave_timer.stop()
        window._spectrum_monitor.stop()
        if window._tray is not None:
            window._tray.hide()

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())

    # Periodic no-op wakeup so Python processes Ctrl+C (SIGINT) immediately during app.exec()
    sig_timer = QTimer()
    sig_timer.setInterval(200)
    sig_timer.timeout.connect(lambda: None)
    sig_timer.start()

    app.aboutToQuit.connect(_cleanup)
    window.show()
    return app.exec()
