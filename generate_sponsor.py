"""
从原始支付宝二维码图（含品牌包装）中提取干净的 QR，
重新设计成与 AquaFlow 风格一致的赞助图（sponsor.png）。
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC = r"E:\000-Coding\Tool-token-usage\buy-me.png"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sponsor.png")

# 字体（Windows 自带）
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

# Claude 风格调色板
BG_TOP = (250, 249, 245)
BG_BOT = (243, 238, 224)
TEXT = (61, 57, 41)
TEXT_DIM = (107, 103, 87)
TEXT_FAINT = (168, 164, 150)
ACCENT = (201, 100, 66)
WATER = (14, 165, 233)


# ---------- 提取二维码 ----------
def extract_qr(src_path: str) -> Image.Image:
    """
    思路：
    1. 找所有"白底区块"（连续 >40% 白像素的行段）
    2. 取黑像素总量最多的一段 —— QR 黑白点密集，logo 区只有少量品牌字
    3. 再用黑像素紧贴出 QR 的精确 bbox，外加少量留白
    """
    img = Image.open(src_path).convert('RGB')
    w, h = img.size
    px = img.load()

    def whiteish(r, g, b): return r > 230 and g > 230 and b > 230
    def blackish(r, g, b): return r < 80 and g < 80 and b < 80

    # 预扫每行白/黑像素数
    white_per_row = [0] * h
    black_per_row = [0] * h
    for y in range(h):
        wc = bc = 0
        for x in range(w):
            r, g, b = px[x, y]
            if whiteish(r, g, b): wc += 1
            elif blackish(r, g, b): bc += 1
        white_per_row[y] = wc
        black_per_row[y] = bc

    # 找连续的"QR 行"区段：每行同时含 >10% 白 + >5% 黑
    # （title 在纯蓝上，黑=0；logo 区白>80% 但黑≈0；只有 QR 同时具备）
    blocks = []
    cur_start = None
    for y in range(h):
        is_qr_row = white_per_row[y] / w > 0.10 and black_per_row[y] / w > 0.05
        if is_qr_row:
            if cur_start is None:
                cur_start = y
        else:
            if cur_start is not None and y - cur_start > 30:
                blocks.append((cur_start, y))
            cur_start = None
    if cur_start is not None and h - cur_start > 30:
        blocks.append((cur_start, h))

    if not blocks:
        raise RuntimeError("找不到 QR 行区段")

    # 取最高（最长）的一段
    top, bottom = max(blocks, key=lambda b: b[1] - b[0])

    # 在该块内找黑像素的紧致 bbox
    min_x = w; max_x = 0
    min_y = bottom; max_y = top
    for y in range(top, bottom):
        if black_per_row[y] < 5:
            continue
        for x in range(w):
            r, g, b = px[x, y]
            if blackish(r, g, b):
                min_x = min(min_x, x); max_x = max(max_x, x)
                min_y = min(min_y, y); max_y = max(max_y, y)
                break
        for x in range(w - 1, -1, -1):
            r, g, b = px[x, y]
            if blackish(r, g, b):
                max_x = max(max_x, x)
                break

    # 加白色 quiet zone（QR 规范要求 >= 4 模块）
    qr_w = max_x - min_x
    pad = max(12, qr_w // 20)
    box = (max(0, min_x - pad), max(0, min_y - pad),
           min(w, max_x + pad), min(h, max_y + pad))
    return img.crop(box)


# ---------- 工具：圆角矩形遮罩 ----------
def rounded_mask(size, radius):
    m = Image.new('L', size, 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([(0, 0), size], radius=radius, fill=255)
    return m


# ---------- 合成赞助图 ----------
def compose(qr: Image.Image) -> Image.Image:
    W, H = 640, 820
    bg = Image.new('RGB', (W, H), BG_TOP)
    draw = ImageDraw.Draw(bg)

    # 渐变背景
    for y in range(H):
        t = y / (H - 1)
        r = int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # 顶部小水滴装饰（用一个圆+三角近似）
    drop_cx, drop_cy = W // 2, 88
    dr = 26
    drop = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(drop)
    ddraw.ellipse((drop_cx - dr, drop_cy - dr // 2,
                   drop_cx + dr, drop_cy + int(dr * 1.5)),
                  fill=(14, 165, 233, 230))
    ddraw.polygon([(drop_cx - dr + 4, drop_cy + 6),
                   (drop_cx + dr - 4, drop_cy + 6),
                   (drop_cx, drop_cy - dr - 4)],
                  fill=(14, 165, 233, 230))
    bg.paste(drop, (0, 0), drop)

    # 白卡（带阴影）
    card_w, card_h = W - 96, H - 220
    card_x, card_y = (W - card_w) // 2, 160

    # 阴影：多层半透明圆角矩形 + 模糊
    shadow_layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    sdraw.rounded_rectangle(
        (card_x - 4, card_y + 12, card_x + card_w + 4, card_y + card_h + 22),
        radius=28, fill=(40, 35, 25, 60))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=14))
    bg.paste(shadow_layer, (0, 0), shadow_layer)

    # 卡体
    card = Image.new('RGB', (card_w, card_h), (255, 255, 255))
    bg.paste(card, (card_x, card_y), rounded_mask((card_w, card_h), 26))

    # ---- 卡片内文字 ----
    title_font = ImageFont.truetype(FONT_BOLD, 32)
    sub_font = ImageFont.truetype(FONT_REG, 15)
    cap_font = ImageFont.truetype(FONT_REG, 13)
    foot_font = ImageFont.truetype(FONT_BOLD, 14)

    # 顶部标题
    title = "请作者喝杯水"
    tw = draw.textlength(title, font=title_font)
    draw.text(((W - tw) / 2, card_y + 36), title, fill=TEXT, font=title_font)

    sub = "如果 AquaFlow 帮到了你，可以请我一杯"
    sw = draw.textlength(sub, font=sub_font)
    draw.text(((W - sw) / 2, card_y + 84), sub, fill=TEXT_DIM, font=sub_font)

    # ---- 二维码 ----
    qr_size = 320
    qr_resized = qr.resize((qr_size, qr_size), Image.LANCZOS)
    # 内层细描边
    qr_frame = Image.new('RGB',
                         (qr_size + 24, qr_size + 24),
                         (244, 240, 230))
    qr_frame.paste(qr_resized, (12, 12))
    qr_x = (W - qr_frame.width) // 2
    qr_y = card_y + 124
    bg.paste(qr_frame, (qr_x, qr_y), rounded_mask(qr_frame.size, 16))

    # 二维码下方说明
    cap = "扫一扫 · 金额随意 · 备注一句话留言更好"
    cw = draw.textlength(cap, font=cap_font)
    draw.text(((W - cw) / 2, qr_y + qr_frame.height + 22),
              cap, fill=TEXT_FAINT, font=cap_font)

    # ---- 底部签名 ----
    foot = "AquaFlow · 喝水提醒"
    fw = draw.textlength(foot, font=foot_font)
    draw.text(((W - fw) / 2, H - 56), foot, fill=ACCENT, font=foot_font)

    heart = "感谢您的支持"
    hw = draw.textlength(heart, font=cap_font)
    draw.text(((W - hw) / 2, H - 30), heart, fill=TEXT_FAINT, font=cap_font)

    return bg


def main():
    qr = extract_qr(SRC)
    img = compose(qr)
    img.save(OUT, 'PNG', optimize=True)
    print(f"  [OK] {OUT}  ({img.size[0]}x{img.size[1]})")


if __name__ == "__main__":
    main()
