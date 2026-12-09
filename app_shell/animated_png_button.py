import os
import math
from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = os.path.join("assets", "ui_buttons")

# (key, label, top_rgb, bottom_rgb, shape, icon_type)
BUTTON_SPECS = [
    ("undo",   "UNDO",   (74, 86, 112),   (44, 52, 68),    "round",  "undo"),
    ("redo",   "REDO",   (74, 86, 112),   (44, 52, 68),    "round",  "redo"),
    ("delete", "DELETE", (214, 52, 74),   (152, 26, 46),   "round",  "delete"),
    ("copy",   "COPY",   (88, 72, 224),   (54, 40, 168),   "rect",   "copy"),
    ("lock",   "LOCK",   (216, 134, 20),  (156, 88, 8),    "round",  "lock"),
    ("magic",  "MAGIC",  (196, 52, 208),  (132, 26, 148),  "rect",   "magic"),
    ("play",   "PLAY",   (52, 182, 98),   (28, 128, 64),   "round",  "play"),
    ("stop",   "STOP",   (218, 56, 56),   (156, 30, 30),   "round",  "stop"),
    ("export", "EXPORT", (94, 78, 228),   (60, 46, 174),   "pill",   "export"),
    ("mic",    "MIC",    (224, 62, 62),   (162, 34, 34),   "round",  "mic"),
    ("voice",  "PITCH",  (132, 64, 224),  (86, 36, 164),   "rect",   "pitch"),
]


def _gradient_fill(size, c_top, c_bot, alpha=255):
    w, h = max(1, size[0]), max(1, size[1])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    denom = max(1, h - 1)
    for y in range(h):
        t = y / float(denom)
        s = t * t * (3.0 - 2.0 * t)
        r = int(c_top[0] * (1.0 - s) + c_bot[0] * s)
        g = int(c_top[1] * (1.0 - s) + c_bot[1] * s)
        b = int(c_top[2] * (1.0 - s) + c_bot[2] * s)
        for x in range(w):
            px[x, y] = (r, g, b, alpha)
    return img


def _shape_mask(size, shape):
    w, h = size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    if shape == "round":
        draw.ellipse([0, 0, w - 1, h - 1], fill=255)
    elif shape == "pill":
        draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=max(12, h // 2), fill=255)
    else:
        draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=24, fill=255)
    return mask


def _draw_shape_outline(draw, box, shape, outline_col, width=2):
    x1, y1, x2, y2 = box
    if shape == "round":
        draw.ellipse([x1, y1, x2, y2], outline=outline_col, width=width)
    elif shape == "pill":
        h = max(12, int(y2 - y1))
        draw.rounded_rectangle([x1, y1, x2, y2], radius=h // 2, outline=outline_col, width=width)
    else:
        draw.rounded_rectangle([x1, y1, x2, y2], radius=24, outline=outline_col, width=width)


def _draw_icon(draw, icon_type, cx, cy, s):
    fg = (252, 253, 255, 250)
    lw = max(2, int(s * 0.11))

    if icon_type == "play":
        draw.polygon([(cx - s * 0.34, cy - s * 0.44), (cx - s * 0.34, cy + s * 0.44), (cx + s * 0.48, cy)], fill=fg)
    elif icon_type == "stop":
        draw.rounded_rectangle([cx - s * 0.34, cy - s * 0.34, cx + s * 0.34, cy + s * 0.34], radius=4, fill=fg)
    elif icon_type == "delete":
        draw.line([cx - s * 0.36, cy - s * 0.30, cx + s * 0.36, cy - s * 0.30], fill=fg, width=lw)
        draw.rectangle([cx - s * 0.14, cy - s * 0.44, cx + s * 0.14, cy - s * 0.30], outline=fg, width=max(1, lw - 1))
        draw.rounded_rectangle([cx - s * 0.28, cy - s * 0.24, cx + s * 0.28, cy + s * 0.44], radius=4, outline=fg, width=lw)
    elif icon_type == "copy":
        draw.rounded_rectangle([cx - s * 0.36, cy - s * 0.24, cx + s * 0.14, cy + s * 0.38], radius=4, outline=fg, width=lw)
        draw.rounded_rectangle([cx - s * 0.14, cy - s * 0.40, cx + s * 0.36, cy + s * 0.20], radius=4, fill=(68, 54, 196, 255), outline=fg, width=lw)
    elif icon_type == "lock":
        draw.arc([cx - s * 0.22, cy - s * 0.44, cx + s * 0.22, cy + s * 0.02], start=180, end=360, fill=fg, width=lw)
        draw.rounded_rectangle([cx - s * 0.30, cy - s * 0.04, cx + s * 0.30, cy + s * 0.44], radius=5, fill=fg)
    elif icon_type == "magic":
        pts = [
            (cx, cy - s * 0.46),
            (cx + s * 0.14, cy - s * 0.14),
            (cx + s * 0.46, cy),
            (cx + s * 0.14, cy + s * 0.14),
            (cx, cy + s * 0.46),
            (cx - s * 0.14, cy + s * 0.14),
            (cx - s * 0.46, cy),
            (cx - s * 0.14, cy - s * 0.14),
        ]
        draw.polygon(pts, fill=fg)
    elif icon_type == "mic":
        draw.rounded_rectangle([cx - s * 0.18, cy - s * 0.44, cx + s * 0.18, cy + s * 0.10], radius=int(s * 0.18), fill=fg)
        draw.arc([cx - s * 0.34, cy - s * 0.18, cx + s * 0.34, cy + s * 0.24], start=0, end=180, fill=fg, width=lw)
        draw.line([cx, cy + s * 0.24, cx, cy + s * 0.46], fill=fg, width=lw)
        draw.line([cx - s * 0.22, cy + s * 0.46, cx + s * 0.22, cy + s * 0.46], fill=fg, width=lw)
    elif icon_type == "pitch":
        for idx, ox in enumerate((-s * 0.30, 0.0, s * 0.30)):
            draw.line([cx + ox, cy - s * 0.40, cx + ox, cy + s * 0.40], fill=fg, width=max(2, lw - 1))
            ky = cy + (s * 0.14 if idx == 1 else -s * 0.12 if idx == 0 else s * 0.04)
            draw.ellipse([cx + ox - 5, ky - 5, cx + ox + 5, ky + 5], fill=fg)
    elif icon_type == "export":
        draw.line([cx, cy + s * 0.36, cx, cy - s * 0.36], fill=fg, width=lw)
        draw.line([cx - s * 0.24, cy - s * 0.12, cx, cy - s * 0.36], fill=fg, width=lw)
        draw.line([cx + s * 0.24, cy - s * 0.12, cx, cy - s * 0.36], fill=fg, width=lw)
        draw.line([cx - s * 0.36, cy + s * 0.42, cx + s * 0.36, cy + s * 0.42], fill=fg, width=lw)
    elif icon_type in ("undo", "redo"):
        sign = -1.0 if icon_type == "undo" else 1.0
        draw.arc([cx - s * 0.32, cy - s * 0.24, cx + s * 0.32, cy + s * 0.34], start=190, end=350, fill=fg, width=lw)
        tx = cx + sign * s * 0.28
        ty = cy + s * 0.04
        draw.polygon([(tx, ty - s * 0.13), (tx, ty + s * 0.13), (tx + sign * s * 0.18, ty)], fill=fg)


def save_button_pair(key, label, c_top, c_bot, shape, icon_type, out_dir=OUT_DIR):
    w, h = (220, 148) if shape == "pill" else (156, 156)
    pad = 12

    for state in ("normal", "pressed"):
        is_pressed = (state == "pressed")
        y_press = 4 if is_pressed else 0
        shadow_dy = 2 if is_pressed else 7
        shadow_alpha = 55 if is_pressed else 115

        out_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bw, bh = w - pad * 2, h - pad * 2

        # Physical shadow layer that shifts when pressed
        sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(sh_layer)
        _draw_shape_outline(sh_draw, (pad, pad + shadow_dy, pad + bw, pad + bh + shadow_dy), shape, (0, 0, 0, shadow_alpha), width=2)
        sh_fill = Image.new("RGBA", (bw, bh), (0, 0, 0, shadow_alpha))
        sh_layer.paste(sh_fill, (pad, pad + shadow_dy), _shape_mask((bw, bh), shape))
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=6 if not is_pressed else 3))
        out_img = Image.alpha_composite(out_img, sh_layer)

        # Button gradient body
        t_col = tuple(max(0, int(v * 0.85)) for v in c_top) if is_pressed else c_top
        b_col = tuple(max(0, int(v * 0.82)) for v in c_bot) if is_pressed else c_bot
        grad = _gradient_fill((bw, bh), t_col, b_col, alpha=252)
        mask = _shape_mask((bw, bh), shape)
        body = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        body.paste(grad, (0, 0), mask)

        b_draw = ImageDraw.Draw(body)
        _draw_shape_outline(b_draw, (1, 1, bw - 2, bh - 2), shape, (255, 255, 255, 75), width=2)

        icon_y = bh * (0.44 if shape == "pill" else 0.38)
        icon_s = min(bw, bh) * (0.30 if shape == "pill" else 0.34)
        _draw_icon(b_draw, icon_type, bw * 0.5, icon_y, s=icon_s)

        txt_y = bh * (0.36 if shape == "pill" else 0.72)
        txt_x = bw * (0.62 if shape == "pill" else 0.50) - len(label) * 3.0
        b_draw.text((txt_x, txt_y), label, fill=(252, 253, 255, 250))

        out_img.paste(body, (pad, pad + y_press), body)
        out_img.save(os.path.join(out_dir, f"btn_{key}_{state}.png"), "PNG")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for spec in BUTTON_SPECS:
        save_button_pair(*spec, out_dir=OUT_DIR)
    print(f"Generated {len(BUTTON_SPECS) * 2} PNGs in {OUT_DIR}")


if __name__ == "__main__":
    main()
    
