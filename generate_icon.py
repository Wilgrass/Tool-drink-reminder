"""
生成 AquaFlow 应用图标。
使用 PyQt6 的 QPainter 绘制矢量级水滴，输出 1024×1024 PNG 与多分辨率 ICO。
"""
import os
import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import (QImage, QPainter, QColor, QLinearGradient, QRadialGradient,
                         QPainterPath, QPen, QBrush)
from PyQt6.QtCore import Qt, QPointF, QRectF
from PIL import Image


def build_droplet_path(cx, apex_y, circle_cy, circle_r):
    """构造一个对称的泪滴路径：顶端尖、底部圆。"""
    drop = QPainterPath()
    apex = QPointF(cx, apex_y)
    drop.moveTo(apex)
    # 右侧从尖端到圆右切点
    drop.cubicTo(
        QPointF(cx + circle_r * 0.78, apex_y + (circle_cy - apex_y) * 0.32),
        QPointF(cx + circle_r,         circle_cy - circle_r * 0.55),
        QPointF(cx + circle_r,         circle_cy),
    )
    # 右下半圆（贝塞尔近似）
    drop.cubicTo(
        QPointF(cx + circle_r,        circle_cy + circle_r * 0.55),
        QPointF(cx + circle_r * 0.55, circle_cy + circle_r),
        QPointF(cx,                   circle_cy + circle_r),
    )
    # 左下半圆
    drop.cubicTo(
        QPointF(cx - circle_r * 0.55, circle_cy + circle_r),
        QPointF(cx - circle_r,        circle_cy + circle_r * 0.55),
        QPointF(cx - circle_r,        circle_cy),
    )
    # 左侧从圆切点回到尖端
    drop.cubicTo(
        QPointF(cx - circle_r,         circle_cy - circle_r * 0.55),
        QPointF(cx - circle_r * 0.78,  apex_y + (circle_cy - apex_y) * 0.32),
        apex,
    )
    drop.closeSubpath()
    return drop


def draw_icon(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(0)  # 透明
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    # ---- 圆角方形背景：深蓝 → 天蓝渐变 ----
    radius = size * 0.225
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
    bg_grad = QLinearGradient(0, 0, size, size)
    bg_grad.setColorAt(0.0, QColor("#0c4a6e"))   # 深海蓝
    bg_grad.setColorAt(0.5, QColor("#0369a1"))
    bg_grad.setColorAt(1.0, QColor("#0ea5e9"))   # 天蓝
    p.fillPath(bg, bg_grad)

    # ---- 顶部高光层 ----
    p.save()
    p.setClipPath(bg)
    gloss = QPainterPath()
    gloss.addRect(QRectF(0, 0, size, size * 0.5))
    gloss_grad = QLinearGradient(0, 0, 0, size * 0.5)
    gloss_grad.setColorAt(0.0, QColor(255, 255, 255, 60))
    gloss_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(gloss, gloss_grad)
    p.restore()

    # ---- 主水滴 ----
    cx = size / 2
    apex_y = size * 0.205
    circle_cy = size * 0.61
    circle_r = size * 0.22
    drop = build_droplet_path(cx, apex_y, circle_cy, circle_r)

    # 阴影层（轻微下移 + 模糊感）
    p.save()
    p.translate(0, size * 0.012)
    p.setBrush(QColor(0, 0, 0, 55))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(drop)
    p.restore()

    # 水滴本体：白 → 浅蓝渐变
    drop_grad = QLinearGradient(0, apex_y, 0, circle_cy + circle_r)
    drop_grad.setColorAt(0.0, QColor("#ffffff"))
    drop_grad.setColorAt(0.55, QColor("#e0f2fe"))
    drop_grad.setColorAt(1.0, QColor("#bae6fd"))
    p.fillPath(drop, drop_grad)

    # 底部柔和阴影：让水滴有立体感
    inner_shade = QPainterPath()
    inner_shade.addEllipse(QPointF(cx, circle_cy + circle_r * 0.35),
                           circle_r * 0.85, circle_r * 0.35)
    p.save()
    p.setClipPath(drop)
    sh_grad = QRadialGradient(QPointF(cx, circle_cy + circle_r * 0.4),
                              circle_r * 0.9)
    sh_grad.setColorAt(0.0, QColor(2, 132, 199, 70))
    sh_grad.setColorAt(1.0, QColor(2, 132, 199, 0))
    p.fillPath(inner_shade, sh_grad)
    p.restore()

    # 顶部高光（小椭圆）
    hl_w = circle_r * 0.42
    hl_h = circle_r * 0.78
    hl_rect = QRectF(cx - hl_w * 1.05, circle_cy - hl_h * 0.55, hl_w, hl_h)
    hl = QPainterPath()
    hl.addEllipse(hl_rect)
    hl_grad = QLinearGradient(0, hl_rect.top(), 0, hl_rect.bottom())
    hl_grad.setColorAt(0.0, QColor(255, 255, 255, 230))
    hl_grad.setColorAt(0.7, QColor(255, 255, 255, 80))
    hl_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(hl, hl_grad)

    # 极细描边（让边缘锐利不糊）
    p.setPen(QPen(QColor(125, 211, 252, 180), max(1.0, size * 0.003)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(drop)

    p.end()
    return img


def qimage_to_pil(qimg: QImage) -> Image.Image:
    qimg = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = qimg.width(), qimg.height()
    ptr = qimg.bits()
    ptr.setsize(qimg.sizeInBytes())
    return Image.frombytes('RGBA', (w, h), bytes(ptr))


def main():
    app = QApplication(sys.argv)
    out_dir = os.path.dirname(os.path.abspath(__file__))

    # 主图：1024×1024 PNG
    master = draw_icon(1024)
    png_path = os.path.join(out_dir, 'icon.png')
    master.save(png_path, 'PNG')
    print(f"  [OK]{png_path}")

    # 多分辨率 ICO：每个尺寸独立绘制以保证小尺寸不糊
    sizes = [16, 24, 32, 48, 64, 128, 256]
    pil_images = []
    for s in sizes:
        qimg = draw_icon(s)
        pil = qimage_to_pil(qimg)
        pil_images.append(pil)

    ico_path = os.path.join(out_dir, 'icon.ico')
    # 让最大的图作为基准，附带其余尺寸
    base = max(pil_images, key=lambda i: i.size[0])
    base.save(
        ico_path,
        format='ICO',
        sizes=[(s, s) for s in sizes],
        append_images=[i for i in pil_images if i is not base],
    )
    print(f"  [OK]{ico_path} (multi-res: {sizes})")


if __name__ == "__main__":
    main()
