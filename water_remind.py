import sys
import math
import json
import os
import shutil
from datetime import datetime, timedelta

APP_NAME = "AquaFlow"
APP_VERSION = "2.0.0"
from PyQt6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QWidget,
                             QLabel, QPushButton, QHBoxLayout, QLineEdit, QFrame,
                             QGraphicsDropShadowEffect, QSystemTrayIcon, QMenu,
                             QCheckBox, QTimeEdit, QAbstractSpinBox, QSizePolicy,
                             QDialog, QGridLayout)
from PyQt6.QtCore import (QTimer, Qt, QRectF, QPointF, QPropertyAnimation,
                          pyqtProperty, pyqtSignal, QUrl, QTime, QEasingCurve)
from PyQt6.QtGui import (QPainter, QColor, QFont, QPainterPath, QPen,
                         QLinearGradient, QIcon, QIntValidator, QBrush, QPixmap)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput


# ---------- 资源路径 ----------
def get_resource_path(relative_path):
    """只读资源（图标/音效）：打包时从 _MEIPASS，开发时从源码目录。"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    base_path = os.path.dirname(os.path.abspath(__file__))
    res_path = os.path.join(base_path, relative_path)
    if not os.path.exists(res_path):
        res_path = os.path.join(os.path.abspath("."), relative_path)
    return res_path


def get_user_data_dir():
    """可写用户数据目录：跨升级保留历史。"""
    if sys.platform == 'win32':
        base = os.environ.get('APPDATA', os.path.expanduser('~'))
        d = os.path.join(base, APP_NAME)
    elif sys.platform == 'darwin':
        d = os.path.join(os.path.expanduser('~/Library/Application Support'), APP_NAME)
    else:
        d = os.path.join(os.path.expanduser('~/.config'), APP_NAME.lower())
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        d = os.path.dirname(os.path.abspath(sys.argv[0]))
    return d


def get_config_path():
    """配置文件路径；首次启动时迁移旧位置的数据。"""
    user_dir = get_user_data_dir()
    user_path = os.path.join(user_dir, 'water_data.json')
    if not os.path.exists(user_path):
        for legacy in (
            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'water_data.json'),
            os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), 'water_data.json'),
        ):
            try:
                if os.path.exists(legacy) and os.path.abspath(legacy) != os.path.abspath(user_path):
                    shutil.copy2(legacy, user_path)
                    break
            except Exception:
                pass
    return user_path


CONFIG_FILE = get_config_path()
SOUND_FILE = get_resource_path("ting.wav")
ICON_FILE = get_resource_path("icon.png")
SPONSOR_FILE = get_resource_path("sponsor.png")


# ---------- 设计令牌 ----------
class T:
    BG = "#faf9f5"
    BG_ALT = "#f3f0e8"
    SURFACE = "#ffffff"
    BORDER = "#ebe7da"
    BORDER_STRONG = "#d6d1c2"
    TEXT = "#3d3929"
    TEXT_DIM = "#6b6757"
    TEXT_FAINT = "#a8a496"
    ACCENT = "#c96442"
    ACCENT_HOVER = "#b65535"
    ACCENT_SOFT = "#f5e3da"
    WATER_LIGHT = "#7dd3fc"
    WATER_DEEP = "#0284c7"
    PLAN_LIGHT = "#cfcabb"
    PLAN_DEEP = "#7d7866"
    SUCCESS = "#5a7d4f"


FONT_FAMILY = '"Microsoft YaHei UI", "Segoe UI", sans-serif'


# ---------- 阴影卡片助手 ----------
def make_card(parent=None, name="Card"):
    card = QFrame(parent)
    card.setObjectName(name)
    shadow = QGraphicsDropShadowEffect(card)
    shadow.setBlurRadius(28)
    shadow.setOffset(0, 4)
    shadow.setColor(QColor(40, 35, 25, 24))
    card.setGraphicsEffect(shadow)
    return card


def seg_button(text):
    b = QPushButton(text)
    b.setObjectName("SegBtn")
    b.setCheckable(True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFixedHeight(30)
    return b


# ---------- 水柱仪表 ----------
class VerticalGauge(QWidget):
    def __init__(self, color_start, color_end, parent=None):
        super().__init__(parent)
        self.color_start = QColor(color_start)
        self.color_end = QColor(color_end)
        self._display_val = 0.0
        self.target_val = 3000
        self.current_real_val = 0
        self.wave_offset = 0.0
        self._ani = None
        self.setMinimumWidth(130)
        self.setMinimumHeight(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.wave_timer = QTimer(self)
        self.wave_timer.timeout.connect(self._tick_wave)
        self.wave_timer.start(33)

    def _tick_wave(self):
        self.wave_offset += 0.1
        self.update()

    @pyqtProperty(float)
    def display_val(self):
        return self._display_val

    @display_val.setter
    def display_val(self, val):
        self._display_val = val
        self.update()

    def set_value(self, val, target):
        self.target_val = max(target, 1)
        val = float(val)
        if abs(val - self.current_real_val) < 0.5 and abs(val - self._display_val) < 1.0:
            self.current_real_val = val
            self._display_val = val
            self.update()
            return
        if self._ani and self._ani.state() == QPropertyAnimation.State.Running:
            self._ani.stop()
        self._ani = QPropertyAnimation(self, b"display_val")
        self._ani.setDuration(700)
        self._ani.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ani.setStartValue(self._display_val)
        self._ani.setEndValue(val)
        self._ani.start()
        self.current_real_val = val

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.contentsRect()).adjusted(18, 10, -18, -22)

        # 玻璃管
        path = QPainterPath()
        path.addRoundedRect(rect, 18, 18)
        p.fillPath(path, QColor(255, 255, 255, 220))
        p.setPen(QPen(QColor(T.BORDER_STRONG), 1.2))
        p.drawPath(path)

        ratio = min(self._display_val / self.target_val, 1.0)
        w_height = rect.height() * ratio

        if ratio > 0:
            p.setClipPath(path)
            y_base = rect.bottom() - w_height
            for layer, opac, speed in [(1.0, 90, -1.0), (0.5, 255, 1.2)]:
                wave = QPainterPath()
                wave.moveTo(rect.left() - 10, rect.bottom() + 10)
                for x in range(int(rect.left() - 10), int(rect.right() + 10), 2):
                    dy = 4 * math.sin((x / 38) + self.wave_offset * speed + layer)
                    wave.lineTo(float(x), float(y_base + dy))
                wave.lineTo(rect.right() + 10, rect.bottom() + 10)
                if layer == 0.5:
                    grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                    grad.setColorAt(0, self.color_start)
                    grad.setColorAt(1, self.color_end)
                    p.fillPath(wave, grad)
                else:
                    c = QColor(self.color_start)
                    c.setAlpha(opac)
                    p.fillPath(wave, c)
            p.setClipping(False)

        # 数值标签：水位 > 12% 显示在水面上，否则贴底
        p.setPen(QColor(T.TEXT))
        p.setFont(QFont("Microsoft YaHei UI", 10, QFont.Weight.Bold))
        text_y = rect.bottom() - w_height - 22 if ratio > 0.12 else rect.bottom() - 26
        p.drawText(QRectF(0, text_y, self.width(), 20),
                   Qt.AlignmentFlag.AlignCenter,
                   f"{int(self.current_real_val)} ml")


# ---------- 折线图 ----------
class LineChart(QWidget):
    """7/30/全部模式：固定坐标轴，没有数据的日子留空。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.slots = []  # [(date_str, vol_or_None), ...]
        self.target = 3000
        self.setMinimumHeight(240)

    def set_data(self, slots, target):
        self.slots = list(slots)
        self.target = max(target, 1)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.contentsRect())

        if not self.slots:
            p.setPen(QColor(T.TEXT_FAINT))
            p.setFont(QFont("Microsoft YaHei UI", 11))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "暂无历史数据")
            return

        pad_l, pad_r, pad_t, pad_b = 46, 22, 28, 32
        chart = QRectF(rect.x() + pad_l, rect.y() + pad_t,
                       rect.width() - pad_l - pad_r,
                       rect.height() - pad_t - pad_b)

        vals = [v for _, v in self.slots if v is not None]
        peak = max(vals) if vals else 0
        nice_max = max(self.target, peak)
        nice_max = ((int(nice_max) // 500) + 1) * 500
        nice_max = max(nice_max, 1000)

        # Y 轴网格 + 刻度
        p.setFont(QFont("Microsoft YaHei UI", 8))
        for i in range(5):
            r = i / 4
            y = chart.bottom() - chart.height() * r
            v = nice_max * r
            p.setPen(QPen(QColor(T.BORDER), 1, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(chart.left(), y), QPointF(chart.right(), y))
            p.setPen(QColor(T.TEXT_FAINT))
            p.drawText(QRectF(rect.x(), y - 7, pad_l - 8, 14),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       f"{int(v)}")

        # 目标线
        target_y = chart.bottom() - chart.height() * (self.target / nice_max)
        p.setPen(QPen(QColor(T.ACCENT), 1.4, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(chart.left(), target_y), QPointF(chart.right(), target_y))
        p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Weight.Bold))
        p.setPen(QColor(T.ACCENT))
        p.drawText(QRectF(chart.right() - 90, target_y - 14, 88, 12),
                   Qt.AlignmentFlag.AlignRight,
                   f"目标 {self.target} ml")

        # X 坐标
        n = len(self.slots)
        if n == 1:
            xs = [chart.left() + chart.width() / 2]
        else:
            step = chart.width() / (n - 1)
            xs = [chart.left() + i * step for i in range(n)]

        # 收集有数据的点
        points = []
        for i, (ds, vol) in enumerate(self.slots):
            if vol is not None:
                y = chart.bottom() - chart.height() * (min(vol, nice_max) / nice_max)
                points.append((i, xs[i], y, vol, ds))

        # 连续段分组（中间断点的不连线）
        groups = []
        if points:
            curr = [points[0]]
            for pt in points[1:]:
                if pt[0] == curr[-1][0] + 1:
                    curr.append(pt)
                else:
                    groups.append(curr)
                    curr = [pt]
            groups.append(curr)

        # 区域填充 + 折线（每段单独绘）
        for grp in groups:
            if len(grp) >= 2:
                area = QPainterPath()
                area.moveTo(grp[0][1], chart.bottom())
                area.lineTo(grp[0][1], grp[0][2])
                for j in range(1, len(grp)):
                    area.lineTo(grp[j][1], grp[j][2])
                area.lineTo(grp[-1][1], chart.bottom())
                area.closeSubpath()
                grad = QLinearGradient(QPointF(0, chart.top()),
                                       QPointF(0, chart.bottom()))
                c1 = QColor(T.WATER_DEEP); c1.setAlpha(70)
                c2 = QColor(T.WATER_DEEP); c2.setAlpha(0)
                grad.setColorAt(0, c1); grad.setColorAt(1, c2)
                p.fillPath(area, grad)

                line = QPainterPath()
                line.moveTo(grp[0][1], grp[0][2])
                for j in range(1, len(grp)):
                    line.lineTo(grp[j][1], grp[j][2])
                p.setPen(QPen(QColor(T.WATER_DEEP), 2.2))
                p.drawPath(line)

        # 数据点
        for i, x, y, vol, ds in points:
            color = QColor(T.SUCCESS) if vol >= self.target else QColor(T.WATER_DEEP)
            p.setBrush(QColor("white"))
            p.setPen(QPen(color, 2))
            p.drawEllipse(QPointF(x, y), 4.5, 4.5)

        # 数值（密度低时显示）
        if n <= 10:
            p.setFont(QFont("Microsoft YaHei UI", 8, QFont.Weight.Bold))
            for i, x, y, vol, ds in points:
                p.setPen(QColor(T.TEXT))
                # 避免标签盖住目标线
                ty = y - 16 if abs(y - target_y) > 12 else y + 6
                p.drawText(QRectF(x - 30, ty, 60, 12),
                           Qt.AlignmentFlag.AlignCenter, str(int(vol)))

        # X 轴日期
        p.setFont(QFont("Microsoft YaHei UI", 8))
        p.setPen(QColor(T.TEXT_DIM))
        if n <= 7:
            label_idxs = list(range(n))
        elif n <= 30:
            step = max(1, n // 6)
            label_idxs = list(range(0, n, step))
            if (n - 1) not in label_idxs:
                label_idxs.append(n - 1)
        else:
            step = max(1, n // 7)
            label_idxs = list(range(0, n, step))
            if (n - 1) not in label_idxs:
                label_idxs.append(n - 1)

        for i in label_idxs:
            ds = self.slots[i][0]
            short = ds[5:] if len(ds) >= 10 else ds  # MM-DD
            x = xs[i]
            p.drawText(QRectF(x - 24, chart.bottom() + 6, 48, 14),
                       Qt.AlignmentFlag.AlignCenter, short)


# ---------- 全局样式表 ----------
def build_stylesheet():
    return f"""
    QWidget#Root, QDialog {{ background: {T.BG}; }}
    QMainWindow {{ background: {T.BG}; }}

    QFrame#Card {{
        background: {T.SURFACE};
        border: 1px solid {T.BORDER};
        border-radius: 16px;
    }}

    QLabel {{
        color: {T.TEXT};
        font-family: {FONT_FAMILY};
    }}
    QLabel#Eyebrow {{
        color: {T.TEXT_DIM};
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 1px;
    }}
    QLabel#HeroPercent {{
        color: {T.TEXT};
        font-size: 56px;
        font-weight: 800;
        margin-top: 2px;
    }}
    QLabel#StatusMsg {{
        color: {T.TEXT_DIM};
        font-size: 13px;
        font-weight: 600;
    }}
    QLabel#StatusMsg[variant="success"] {{ color: {T.SUCCESS}; }}
    QLabel#StatusMsg[variant="warn"]    {{ color: {T.ACCENT}; }}
    QLabel#StatusMsg[variant="ok"]      {{ color: {T.TEXT_DIM}; }}

    QLabel#GaugeLabel {{
        color: {T.TEXT_DIM};
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#SectionLabel {{
        color: {T.TEXT};
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 0.4px;
    }}
    QLabel#FieldLabel {{
        color: {T.TEXT_DIM};
        font-size: 13px;
        font-weight: 600;
    }}
    QLabel#FieldHint {{
        color: {T.TEXT_FAINT};
        font-size: 12px;
    }}
    QLabel#DialogTitle {{
        color: {T.TEXT};
        font-size: 18px;
        font-weight: 700;
    }}

    QLineEdit {{
        border: 1px solid {T.BORDER};
        border-radius: 10px;
        padding: 0 12px;
        background: {T.BG_ALT};
        color: {T.TEXT};
        selection-background-color: {T.ACCENT};
        selection-color: white;
        font-size: 13px;
    }}
    QLineEdit:focus {{
        border: 1.5px solid {T.ACCENT};
        background: white;
    }}

    QTimeEdit {{
        border: 1px solid {T.BORDER};
        border-radius: 10px;
        padding-left: 10px;
        padding-right: 24px;
        background: {T.BG_ALT};
        color: {T.TEXT};
        selection-background-color: {T.ACCENT};
        selection-color: white;
        font-size: 13px;
    }}
    QTimeEdit:focus {{
        border: 1.5px solid {T.ACCENT};
        background: white;
    }}
    QTimeEdit::up-button, QTimeEdit::down-button {{
        subcontrol-origin: border;
        width: 20px;
        background: transparent;
        border: none;
        border-left: 1px solid {T.BORDER};
    }}
    QTimeEdit::up-button {{
        subcontrol-position: top right;
        border-top-right-radius: 9px;
    }}
    QTimeEdit::down-button {{
        subcontrol-position: bottom right;
        border-bottom-right-radius: 9px;
        border-top: 1px solid {T.BORDER};
    }}
    QTimeEdit::up-button:hover, QTimeEdit::down-button:hover {{
        background: {T.ACCENT_SOFT};
    }}
    QTimeEdit::up-button:pressed, QTimeEdit::down-button:pressed {{
        background: {T.ACCENT};
    }}
    QTimeEdit::up-arrow {{
        image: none; width: 0; height: 0;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-bottom: 5px solid {T.TEXT_DIM};
    }}
    QTimeEdit::down-arrow {{
        image: none; width: 0; height: 0;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {T.TEXT_DIM};
    }}

    QPushButton#QuickBtn {{
        background: {T.BG_ALT};
        border: 1px solid {T.BORDER};
        border-radius: 12px;
        color: {T.TEXT};
        font-family: {FONT_FAMILY};
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton#QuickBtn:hover {{
        background: {T.ACCENT_SOFT};
        border-color: {T.ACCENT};
        color: {T.ACCENT};
    }}
    QPushButton#QuickBtn:pressed {{
        background: {T.ACCENT};
        color: white;
        border-color: {T.ACCENT};
    }}

    QPushButton#PrimaryBtn {{
        background: {T.ACCENT};
        border: none;
        border-radius: 12px;
        color: white;
        font-family: {FONT_FAMILY};
        font-size: 13px;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover  {{ background: {T.ACCENT_HOVER}; }}
    QPushButton#PrimaryBtn:pressed{{ background: {T.ACCENT_HOVER}; }}

    QPushButton#GhostBtn {{
        background: transparent;
        border: 1px solid {T.BORDER};
        border-radius: 10px;
        color: {T.TEXT_DIM};
        padding: 6px 12px;
        font-family: {FONT_FAMILY};
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#GhostBtn:hover {{
        background: {T.BG_ALT};
        color: {T.TEXT};
        border-color: {T.BORDER_STRONG};
    }}

    QPushButton#IconBtn {{
        background: transparent;
        border: 1px solid {T.BORDER};
        border-radius: 14px;
        color: {T.TEXT_DIM};
        font-size: 14px;
    }}
    QPushButton#IconBtn:hover {{
        background: {T.ACCENT_SOFT};
        color: {T.ACCENT};
        border-color: {T.ACCENT};
    }}

    QPushButton#HeartBtn {{
        background: transparent;
        border: none;
        color: {T.TEXT_FAINT};
        font-size: 16px;
        padding: 0;
    }}
    QPushButton#HeartBtn:hover {{
        color: #e85a4f;
    }}
    QPushButton#HeartBtn:pressed {{
        color: #c64438;
    }}

    QPushButton#SegBtn {{
        background: {T.BG_ALT};
        border: 1px solid {T.BORDER};
        border-radius: 9px;
        color: {T.TEXT_DIM};
        padding: 0 14px;
        font-family: {FONT_FAMILY};
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#SegBtn:hover {{
        color: {T.TEXT};
        border-color: {T.BORDER_STRONG};
    }}
    QPushButton#SegBtn:checked {{
        background: {T.ACCENT};
        color: white;
        border-color: {T.ACCENT};
    }}

    QCheckBox {{
        color: {T.TEXT};
        font-family: {FONT_FAMILY};
        font-size: 13px;
        font-weight: 600;
        spacing: 8px;
    }}
    QCheckBox::indicator {{
        width: 18px; height: 18px;
        border: 1.5px solid {T.BORDER_STRONG};
        border-radius: 5px;
        background: white;
    }}
    QCheckBox::indicator:hover  {{ border-color: {T.ACCENT}; }}
    QCheckBox::indicator:checked{{ background: {T.ACCENT}; border-color: {T.ACCENT}; }}

    QMenu {{
        background: {T.SURFACE};
        border: 1px solid {T.BORDER};
        border-radius: 8px;
        padding: 6px;
        color: {T.TEXT};
        font-family: {FONT_FAMILY};
    }}
    QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {T.ACCENT_SOFT}; color: {T.ACCENT}; }}
    QMenu::separator {{ height: 1px; background: {T.BORDER}; margin: 4px 8px; }}
    """


# ---------- 历史弹窗 ----------
class HistoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("历史统计")
        self.setMinimumSize(620, 500)
        self.resize(640, 520)
        self.setStyleSheet(build_stylesheet())
        if os.path.exists(ICON_FILE):
            self.setWindowIcon(QIcon(ICON_FILE))

        self.range_days = 7
        self.history = {}
        self.target = 3000
        self.today_str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(16)

        # 标题行
        head = QHBoxLayout()
        title = QLabel("历史统计")
        title.setObjectName("DialogTitle")
        head.addWidget(title)
        head.addStretch()
        self.btn_7 = seg_button("7 天")
        self.btn_30 = seg_button("30 天")
        self.btn_all = seg_button("全部")
        self.btn_7.setChecked(True)
        self.btn_7.clicked.connect(lambda: self._set_range(7))
        self.btn_30.clicked.connect(lambda: self._set_range(30))
        self.btn_all.clicked.connect(lambda: self._set_range(0))
        for b in (self.btn_7, self.btn_30, self.btn_all):
            head.addWidget(b)
        root.addLayout(head)

        # 摘要卡片：4 个统计指标
        self.summary_card = make_card(self)
        sgrid = QGridLayout(self.summary_card)
        sgrid.setContentsMargins(18, 14, 18, 14)
        sgrid.setSpacing(8)
        self.stat_total = self._make_stat("总饮水", "0 ml")
        self.stat_avg = self._make_stat("日均", "0 ml")
        self.stat_reach = self._make_stat("达标", "0 天")
        self.stat_peak = self._make_stat("最高", "0 ml")
        for i, w in enumerate((self.stat_total, self.stat_avg, self.stat_reach, self.stat_peak)):
            sgrid.addLayout(w, 0, i)
        root.addWidget(self.summary_card)

        # 折线图卡
        chart_card = make_card(self)
        cl = QVBoxLayout(chart_card)
        cl.setContentsMargins(14, 14, 14, 12)
        self.chart = LineChart()
        cl.addWidget(self.chart)
        root.addWidget(chart_card, 1)

    def _make_stat(self, label, value):
        v = QVBoxLayout()
        v.setSpacing(2)
        lab = QLabel(label)
        lab.setObjectName("FieldHint")
        val = QLabel(value)
        val.setStyleSheet(f"color: {T.TEXT}; font-size: 18px; font-weight: 700;")
        v.addWidget(lab)
        v.addWidget(val)
        # 把 value label 暴露到外层方便更新
        v.value_label = val
        return v

    def _set_range(self, days):
        self.range_days = days
        self.btn_7.setChecked(days == 7)
        self.btn_30.setChecked(days == 30)
        self.btn_all.setChecked(days == 0)
        self.refresh()

    def populate(self, history, target, today_str, today_volume):
        self.history = dict(history)
        # 把今天实时值合并进来
        self.history[today_str] = int(today_volume)
        self.target = target
        self.today_str = today_str
        self.refresh()

    def refresh(self):
        if not self.today_str:
            return
        slots = self._build_slots()
        self.chart.set_data(slots, self.target)
        self._update_summary(slots)

    def _build_slots(self):
        if self.range_days > 0:
            today = datetime.strptime(self.today_str, "%Y-%m-%d").date()
            slots = []
            for i in range(self.range_days):
                d = today - timedelta(days=self.range_days - 1 - i)
                ds = d.strftime("%Y-%m-%d")
                slots.append((ds, self.history.get(ds)))
            return slots
        # 全部：按日期升序，只列出有记录的天
        return [(d, self.history[d]) for d in sorted(self.history.keys())]

    def _update_summary(self, slots):
        vols = [v for _, v in slots if v is not None]
        if not vols:
            self.stat_total.value_label.setText("0 ml")
            self.stat_avg.value_label.setText("0 ml")
            self.stat_reach.value_label.setText("0 天")
            self.stat_peak.value_label.setText("0 ml")
            return
        total = sum(vols)
        avg = total / len(vols)
        reached = sum(1 for v in vols if v >= self.target)
        peak = max(vols)
        self.stat_total.value_label.setText(f"{total} ml")
        self.stat_avg.value_label.setText(f"{int(avg)} ml")
        self.stat_reach.value_label.setText(f"{reached} 天")
        self.stat_peak.value_label.setText(f"{peak} ml")


# ---------- 赞助弹窗 ----------
class SponsorDialog(QDialog):
    """无标题栏，仅展示赞助图。点击图片或 ESC 关闭。"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("支持作者")
        self.setStyleSheet(f"QDialog {{ background: {T.BG}; }}")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.Dialog)
        if os.path.exists(ICON_FILE):
            self.setWindowIcon(QIcon(ICON_FILE))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.label.mouseReleaseEvent = lambda e: self.close()

        if os.path.exists(SPONSOR_FILE):
            pix = QPixmap(SPONSOR_FILE)
            # 缩放到最大高 620（保持比例）
            target_h = 620
            if pix.height() > target_h:
                pix = pix.scaledToHeight(
                    target_h,
                    Qt.TransformationMode.SmoothTransformation,
                )
            self.label.setPixmap(pix)
            self.setFixedSize(pix.width(), pix.height())
        else:
            self.label.setText("缺少 sponsor.png 资源")
            self.label.setStyleSheet(f"color: {T.TEXT_DIM}; padding: 40px;")
            self.setFixedSize(360, 200)

        lay.addWidget(self.label)


# ---------- 设置弹窗 ----------
class SettingsDialog(QDialog):
    settings_changed = pyqtSignal()
    preview_sound = pyqtSignal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("偏好设置")
        self.setFixedSize(440, 460)
        self.setStyleSheet(build_stylesheet())
        if os.path.exists(ICON_FILE):
            self.setWindowIcon(QIcon(ICON_FILE))

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(18)

        title = QLabel("偏好设置")
        title.setObjectName("DialogTitle")
        root.addWidget(title)

        card = make_card(self)
        grid = QGridLayout(card)
        grid.setContentsMargins(20, 18, 20, 18)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(16)
        grid.setColumnStretch(1, 1)

        # 每日目标
        grid.addWidget(self._field_label("每日目标"), 0, 0)
        target_row = QHBoxLayout()
        target_row.setSpacing(8)
        self.target_in = QLineEdit(str(self.settings["target_ml"]))
        self.target_in.setValidator(QIntValidator(500, 8000, self))
        self.target_in.setFixedWidth(96)
        self.target_in.setFixedHeight(32)
        self.target_in.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.target_in.editingFinished.connect(self._commit)
        unit = QLabel("ml")
        unit.setObjectName("FieldHint")
        target_row.addWidget(self.target_in)
        target_row.addWidget(unit)
        target_row.addStretch()
        grid.addLayout(target_row, 0, 1)

        # 提醒时段
        grid.addWidget(self._field_label("提醒时段"), 1, 0)
        time_row = QHBoxLayout()
        time_row.setSpacing(8)
        self.t_st = QTimeEdit(QTime.fromString(self.settings["start_time"], "HH:mm"))
        self.t_et = QTimeEdit(QTime.fromString(self.settings["end_time"], "HH:mm"))
        for te in (self.t_st, self.t_et):
            te.setDisplayFormat("HH:mm")
            te.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.UpDownArrows)
            te.setFixedHeight(32)
            te.setMinimumWidth(96)
            te.setAlignment(Qt.AlignmentFlag.AlignCenter)
            te.timeChanged.connect(self._commit)
        dash = QLabel("—")
        dash.setObjectName("FieldHint")
        time_row.addWidget(self.t_st)
        time_row.addWidget(dash)
        time_row.addWidget(self.t_et)
        time_row.addStretch()
        grid.addLayout(time_row, 1, 1)

        # 提醒频率
        grid.addWidget(self._field_label("提醒频率"), 2, 0)
        freq_row = QHBoxLayout()
        freq_row.setSpacing(8)
        self.freq_30 = seg_button("每 30 分钟")
        self.freq_60 = seg_button("每 60 分钟")
        self.freq_30.setChecked(self.settings["interval"] == 30)
        self.freq_60.setChecked(self.settings["interval"] == 60)
        self.freq_30.clicked.connect(lambda: self._set_freq(30))
        self.freq_60.clicked.connect(lambda: self._set_freq(60))
        freq_row.addWidget(self.freq_30)
        freq_row.addWidget(self.freq_60)
        freq_row.addStretch()
        grid.addLayout(freq_row, 2, 1)

        # 提醒铃声
        grid.addWidget(self._field_label("提醒铃声"), 3, 0)
        bell_row = QHBoxLayout()
        bell_row.setSpacing(8)
        self.bell_ting = seg_button("磬音")
        self.bell_sys = seg_button("系统")
        self.bell_ting.setChecked(self.settings["sound_type"] == "ting")
        self.bell_sys.setChecked(self.settings["sound_type"] == "system")
        self.bell_ting.clicked.connect(lambda: self._set_bell("ting"))
        self.bell_sys.clicked.connect(lambda: self._set_bell("system"))
        bell_row.addWidget(self.bell_ting)
        bell_row.addWidget(self.bell_sys)
        bell_row.addStretch()
        grid.addLayout(bell_row, 3, 1)

        # 总开关
        grid.addWidget(self._field_label("声音提醒"), 4, 0)
        sw_row = QHBoxLayout()
        self.sound_on = QCheckBox("启用")
        self.sound_on.setChecked(self.settings["sound_on"])
        self.sound_on.stateChanged.connect(self._commit)
        sw_row.addWidget(self.sound_on)
        sw_row.addStretch()
        grid.addLayout(sw_row, 4, 1)

        root.addWidget(card)
        root.addStretch()

        # 底部
        bottom = QHBoxLayout()
        bottom.addStretch()
        close_b = QPushButton("完成")
        close_b.setObjectName("PrimaryBtn")
        close_b.setFixedSize(100, 36)
        close_b.setCursor(Qt.CursorShape.PointingHandCursor)
        close_b.clicked.connect(self.close)
        bottom.addWidget(close_b)
        root.addLayout(bottom)

    def _field_label(self, text):
        l = QLabel(text)
        l.setObjectName("FieldLabel")
        l.setMinimumWidth(78)
        return l

    def _set_freq(self, val):
        self.freq_30.setChecked(val == 30)
        self.freq_60.setChecked(val == 60)
        self.settings["interval"] = val
        self.settings_changed.emit()

    def _set_bell(self, kind):
        self.bell_ting.setChecked(kind == "ting")
        self.bell_sys.setChecked(kind == "system")
        self.settings["sound_type"] = kind
        self.settings_changed.emit()
        self.preview_sound.emit()

    def _commit(self):
        try:
            v = int(self.target_in.text())
            if v > 0:
                self.settings["target_ml"] = v
        except Exception:
            pass
        self.settings["start_time"] = self.t_st.time().toString("HH:mm")
        self.settings["end_time"] = self.t_et.time().toString("HH:mm")
        self.settings["sound_on"] = self.sound_on.isChecked()
        self.settings_changed.emit()


# ---------- 主应用 ----------
class WaterApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_volume = 0
        self.last_date = datetime.now().strftime("%Y-%m-%d")
        self.last_remind_key = ""
        self.goal_celebrated = False
        self._tray_first_hide_hint = True
        self.history = {}
        self.settings = {
            "target_ml": 3000,
            "start_time": "09:00",
            "end_time": "19:00",
            "sound_on": True,
            "sound_type": "ting",
            "interval": 30,
        }

        self.audio_output = QAudioOutput()
        self.player = QMediaPlayer()
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.8)

        self.load_data()
        self.init_ui()
        self.setup_tray()

        self.history_dlg = None
        self.settings_dlg = None
        self.sponsor_dlg = None

        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh_logic)
        self.timer.start(1000)

        self.remind_timer = QTimer()
        self.remind_timer.timeout.connect(self.check_and_remind)
        self.remind_timer.start(10000)

        self.refresh_logic()

    # ---------- 数据 ----------
    def load_data(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if data.get("date") == self.last_date:
                    self.current_volume = data.get("current_volume", 0)
                if "settings" in data:
                    self.settings.update(data["settings"])
                if "history" in data and isinstance(data["history"], dict):
                    self.history = {k: int(v) for k, v in data["history"].items()
                                    if isinstance(v, (int, float))}
                if data.get("date") and data.get("current_volume"):
                    self.history.setdefault(data["date"], int(data["current_volume"]))
            except Exception:
                pass

    def save_data(self):
        if self.current_volume > 0 or self.last_date in self.history:
            self.history[self.last_date] = int(self.current_volume)
        data = {
            "date": self.last_date,
            "current_volume": self.current_volume,
            "settings": self.settings,
            "history": self.history,
        }
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception:
            pass

    # ---------- 托盘 ----------
    def setup_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        if os.path.exists(ICON_FILE):
            self.tray_icon.setIcon(QIcon(ICON_FILE))
            self.setWindowIcon(QIcon(ICON_FILE))
        else:
            self.tray_icon.setIcon(self.style().standardIcon(
                self.style().StandardPixmap.SP_ComputerIcon))
        self.tray_icon.setToolTip("AquaFlow · 喝水提醒")
        self.tray_icon.activated.connect(self._on_tray_activated)
        menu = QMenu()
        menu.addAction("显示主界面", self._show_and_raise)
        menu.addAction("查看历史", self._open_history)
        menu.addAction("偏好设置", self._open_settings)
        menu.addSeparator()
        menu.addAction("重置今日记录", self._reset_today)
        menu.addSeparator()
        menu.addAction("完全退出", QApplication.instance().quit)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.isVisible() and not self.isMinimized():
                self.hide()
            else:
                self._show_and_raise()
        elif reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_and_raise()

    def _show_and_raise(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _reset_today(self):
        self.current_volume = 0
        self.goal_celebrated = False
        self.save_data()
        self.refresh_logic()
        if self.history_dlg and self.history_dlg.isVisible():
            self._open_history()  # 刷新

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        if self._tray_first_hide_hint:
            self._tray_first_hide_hint = False
            self.tray_icon.showMessage(
                "AquaFlow 仍在后台运行",
                "点击托盘图标可重新打开主界面，右键可退出。",
                QSystemTrayIcon.MessageIcon.Information,
                3000,
            )

    # ---------- 声音 ----------
    def play_remind_sound(self, preview=False):
        if not self.settings["sound_on"] and not preview:
            return
        self.player.stop()
        if self.settings["sound_type"] == "ting" and os.path.exists(SOUND_FILE):
            self.player.setSource(QUrl.fromLocalFile(os.path.abspath(SOUND_FILE)))
            self.player.play()
        else:
            QApplication.beep()

    # ---------- UI ----------
    def init_ui(self):
        self.setWindowTitle(f"{APP_NAME} · 喝水提醒  v{APP_VERSION}")
        self.setFixedSize(440, 700)
        if os.path.exists(ICON_FILE):
            self.setWindowIcon(QIcon(ICON_FILE))
        self.setStyleSheet(build_stylesheet())

        central = QWidget()
        central.setObjectName("Root")
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 22, 22, 22)
        root.setSpacing(14)

        # ===== Hero =====
        hero = make_card()
        h = QVBoxLayout(hero)
        h.setContentsMargins(22, 20, 22, 20)
        h.setSpacing(2)

        top = QHBoxLayout()
        eyebrow = QLabel("今日饮水进度")
        eyebrow.setObjectName("Eyebrow")
        top.addWidget(eyebrow)
        top.addStretch()
        self.heart_btn = QPushButton("♥")
        self.heart_btn.setObjectName("HeartBtn")
        self.heart_btn.setFixedSize(30, 30)
        self.heart_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.heart_btn.setToolTip("喜欢这个小工具？请作者喝杯水")
        self.heart_btn.clicked.connect(self._open_sponsor)
        top.addWidget(self.heart_btn)
        self.hist_btn = QPushButton("📊")
        self.hist_btn.setObjectName("IconBtn")
        self.hist_btn.setFixedSize(30, 30)
        self.hist_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hist_btn.setToolTip("历史统计")
        self.hist_btn.clicked.connect(self._open_history)
        top.addWidget(self.hist_btn)
        self.gear_btn = QPushButton("⚙")
        self.gear_btn.setObjectName("IconBtn")
        self.gear_btn.setFixedSize(30, 30)
        self.gear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.gear_btn.setToolTip("偏好设置")
        self.gear_btn.clicked.connect(self._open_settings)
        top.addWidget(self.gear_btn)
        h.addLayout(top)

        self.percent_lab = QLabel("0%")
        self.percent_lab.setObjectName("HeroPercent")
        h.addWidget(self.percent_lab)

        self.status_msg = QLabel("准备就绪")
        self.status_msg.setObjectName("StatusMsg")
        h.addWidget(self.status_msg)

        root.addWidget(hero)

        # ===== Gauges =====
        gauges_card = make_card()
        gl = QVBoxLayout(gauges_card)
        gl.setContentsMargins(16, 16, 16, 12)
        gl.setSpacing(6)

        gb = QHBoxLayout()
        gb.setSpacing(18)

        v_left = QVBoxLayout(); v_left.setSpacing(6)
        self.expect_gauge = VerticalGauge(T.PLAN_LIGHT, T.PLAN_DEEP)
        v_left.addWidget(self.expect_gauge)
        l1 = QLabel("计划建议量"); l1.setObjectName("GaugeLabel")
        v_left.addWidget(l1, alignment=Qt.AlignmentFlag.AlignCenter)
        gb.addLayout(v_left)

        v_right = QVBoxLayout(); v_right.setSpacing(6)
        self.real_gauge = VerticalGauge(T.WATER_LIGHT, T.WATER_DEEP)
        v_right.addWidget(self.real_gauge)
        l2 = QLabel("实际饮水量"); l2.setObjectName("GaugeLabel")
        v_right.addWidget(l2, alignment=Qt.AlignmentFlag.AlignCenter)
        gb.addLayout(v_right)

        gl.addLayout(gb)
        root.addWidget(gauges_card, 1)

        # ===== Quick Add =====
        ctrl_card = make_card()
        cl = QVBoxLayout(ctrl_card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(10)

        ql = QLabel("快速记录")
        ql.setObjectName("SectionLabel")
        cl.addWidget(ql)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        for v in (250, 500, 750):
            b = QPushButton(f"+{v} ml")
            b.setObjectName("QuickBtn")
            b.setFixedHeight(40)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _, val=v: self.add_water(val))
            btn_row.addWidget(b)
        cl.addLayout(btn_row)

        in_row = QHBoxLayout()
        in_row.setSpacing(10)
        self.in_f = QLineEdit()
        self.in_f.setPlaceholderText("自定义 ml…")
        self.in_f.setValidator(QIntValidator(1, 5000, self))
        self.in_f.setFixedHeight(40)
        self.in_f.returnPressed.connect(self.handle_submit)
        sub_b = QPushButton("确认记录")
        sub_b.setObjectName("PrimaryBtn")
        sub_b.setFixedHeight(40)
        sub_b.setCursor(Qt.CursorShape.PointingHandCursor)
        sub_b.clicked.connect(self.handle_submit)
        in_row.addWidget(self.in_f, 2)
        in_row.addWidget(sub_b, 1)
        cl.addLayout(in_row)

        util_row = QHBoxLayout()
        util_row.setSpacing(10)
        undo_b = QPushButton("撤销 -250")
        undo_b.setObjectName("GhostBtn")
        undo_b.setCursor(Qt.CursorShape.PointingHandCursor)
        undo_b.clicked.connect(lambda: self.add_water(-250))
        reset_b = QPushButton("重置今日")
        reset_b.setObjectName("GhostBtn")
        reset_b.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_b.clicked.connect(self._reset_today)
        util_row.addWidget(undo_b)
        util_row.addWidget(reset_b)
        cl.addLayout(util_row)

        root.addWidget(ctrl_card)
        self.setCentralWidget(central)

    # ---------- 弹窗 ----------
    def _open_history(self):
        if self.history_dlg is None:
            self.history_dlg = HistoryDialog(self)
        self.history_dlg.populate(self.history, self.settings["target_ml"],
                                  self.last_date, self.current_volume)
        self.history_dlg.show()
        self.history_dlg.raise_()
        self.history_dlg.activateWindow()

    def _open_sponsor(self):
        if self.sponsor_dlg is None:
            self.sponsor_dlg = SponsorDialog(self)
        self.sponsor_dlg.show()
        self.sponsor_dlg.raise_()
        self.sponsor_dlg.activateWindow()

    def _open_settings(self):
        if self.settings_dlg is None:
            self.settings_dlg = SettingsDialog(self.settings, self)
            self.settings_dlg.settings_changed.connect(self._on_settings_changed)
            self.settings_dlg.preview_sound.connect(lambda: self.play_remind_sound(preview=True))
        self.settings_dlg.show()
        self.settings_dlg.raise_()
        self.settings_dlg.activateWindow()

    def _on_settings_changed(self):
        self.save_data()
        self.refresh_logic()
        if self.history_dlg and self.history_dlg.isVisible():
            self.history_dlg.populate(self.history, self.settings["target_ml"],
                                      self.last_date, self.current_volume)

    # ---------- 操作 ----------
    def add_water(self, amount):
        self.current_volume = max(0, self.current_volume + amount)
        self.save_data()
        self.refresh_logic()
        if self.history_dlg and self.history_dlg.isVisible():
            self.history_dlg.populate(self.history, self.settings["target_ml"],
                                      self.last_date, self.current_volume)

    def handle_submit(self):
        txt = self.in_f.text().strip()
        if txt.isdigit() and int(txt) > 0:
            self.add_water(int(txt))
            self.in_f.clear()

    # ---------- 提醒 ----------
    def check_and_remind(self):
        now = datetime.now()
        st = QTime.fromString(self.settings["start_time"], "HH:mm")
        et = QTime.fromString(self.settings["end_time"], "HH:mm")
        curr_qt = QTime(now.hour, now.minute)
        if not (st <= curr_qt <= et):
            return

        pts = [0, 30] if self.settings["interval"] == 30 else [0]
        if now.minute not in pts:
            return

        key = now.strftime("%Y-%m-%d %H:%M")
        if key == self.last_remind_key:
            return
        self.last_remind_key = key

        tot_s = st.secsTo(et)
        ela_s = st.secsTo(curr_qt)
        ratio = ela_s / tot_s if tot_s > 0 else 0
        target_now = self.settings["target_ml"] * ratio
        if self.current_volume < target_now:
            self.play_remind_sound()
            need = int(target_now - self.current_volume)
            self.tray_icon.showMessage(
                "该喝水啦 💧",
                f"按计划还差 {need} ml，给自己倒一杯吧。",
                QSystemTrayIcon.MessageIcon.Information,
                4000,
            )

    def refresh_logic(self):
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        if today != self.last_date:
            self.current_volume = 0
            self.last_date = today
            self.last_remind_key = ""
            self.goal_celebrated = False
            self.save_data()

        st = QTime.fromString(self.settings["start_time"], "HH:mm")
        et = QTime.fromString(self.settings["end_time"], "HH:mm")
        curr_qt = QTime(now.hour, now.minute, now.second)
        tot_s = st.secsTo(et)
        ela_s = max(0, st.secsTo(curr_qt))
        ratio = max(0.0, min(1.0, ela_s / tot_s)) if tot_s > 0 else 0.0
        target_now = self.settings["target_ml"] * ratio

        pct = int((self.current_volume / max(1, self.settings['target_ml'])) * 100)
        self.percent_lab.setText(f"{pct}%")
        self.expect_gauge.set_value(target_now, self.settings["target_ml"])
        self.real_gauge.set_value(self.current_volume, self.settings["target_ml"])

        if self.current_volume >= self.settings["target_ml"]:
            self.status_msg.setText("✨ 今日目标已达成，干得漂亮")
            self.status_msg.setProperty("variant", "success")
            if not self.goal_celebrated:
                self.goal_celebrated = True
                self.tray_icon.showMessage(
                    "目标达成 🎉",
                    f"今日已喝 {self.current_volume} ml，达到目标！",
                    QSystemTrayIcon.MessageIcon.Information,
                    3500,
                )
        elif self.current_volume < target_now:
            gap = int(target_now - self.current_volume)
            self.status_msg.setText(f"距计划还差 {gap} ml")
            self.status_msg.setProperty("variant", "warn")
        else:
            self.status_msg.setText("节奏不错，继续保持")
            self.status_msg.setProperty("variant", "ok")

        self.status_msg.style().unpolish(self.status_msg)
        self.status_msg.style().polish(self.status_msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = WaterApp()
    window.show()
    sys.exit(app.exec())
