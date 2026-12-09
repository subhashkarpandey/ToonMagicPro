import os
from PIL import Image as PILImage, ImageDraw, ImageFilter, ImageFont

from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.animation import Animation
from kivy.core.window import Window

from media_exports.export_engine import RoundedBtn
from app_shell.ui_theme import style_frosted_panel, style_focus_shadow_card, VerticalZoomLine

FRAME_BETWEEN_EFFECTS = [
    "None",
    "Fade Cross",
    "Flash Cut",
    "Zoom In",
    "Slide Left",
    "Shake Hit",
]

PNG_BTN_DIR = os.path.join("assets", "ui_buttons")
PNG_VERSION_TAG = "v16_compact_add_popup_16x9"

BUTTON_SPECS = [
    ("undo",          "Undo",          (68, 78, 98),    (38, 44, 58),    "undo"),
    ("redo",          "Redo",          (68, 78, 98),    (38, 44, 58),    "redo"),
    ("layers",        "Layers",        (52, 68, 98),    (32, 42, 64),    "layers"),
    ("add",           "+ Add",         (48, 126, 88),   (30, 88, 60),    "add"),
    ("bg",            "BG",            (48, 114, 196),  (28, 76, 142),   "bg"),
    ("char",          "Char",          (222, 112, 32),  (168, 76, 16),   "char"),
    ("play",          "Play",          (46, 168, 92),   (26, 118, 60),   "play"),
    ("stop",          "Stop",          (216, 56, 56),   (156, 32, 32),   "stop"),
    ("frame",         "+Frame",        (44, 152, 122),  (26, 108, 86),   "frame"),
    ("join",          "Join",          (52, 56, 66),    (32, 35, 42),    "none"),
    ("split",         "Split",         (52, 56, 66),    (32, 35, 42),    "none"),
    ("fx",            "Frame+FX",      (52, 56, 66),    (32, 35, 42),    "none"),
    ("mic",           "Mic",           (224, 62, 62),   (162, 34, 34),   "mic"),
    ("voice",         "Voice",         (132, 64, 224),  (86, 36, 164),   "pitch"),
    ("export",        "Export",        (242, 142, 12),  (192, 98, 4),    "export"),
    ("add_char",      "Add Char",      (62, 74, 96),    (38, 46, 62),    "char"),
    ("add_bg",        "Background",    (62, 74, 96),    (38, 46, 62),    "bg"),
    ("vehicles",      "Vehicles",      (62, 74, 96),    (38, 46, 62),    "vehicle"),
    ("add_image",     "Add Image",     (62, 74, 96),    (38, 46, 62),    "image"),
    ("memes",         "Memes/SFX",     (62, 74, 96),    (38, 46, 62),    "music"),
    ("add_text",      "Add Text",      (62, 74, 96),    (38, 46, 62),    "text"),
    ("actions",       "Actions",       (62, 74, 96),    (38, 46, 62),    "action"),
    ("vfx",           "VFX",           (62, 74, 96),    (38, 46, 62),    "fx"),
    ("stickers",      "Stickers",      (62, 74, 96),    (38, 46, 62),    "sticker"),
    ("actions_all",   "All Action",    (62, 74, 96),    (38, 46, 62),    "all_action"),
    ("close",         "Close",         (238, 136, 14),  (186, 92, 4),    "close"),
    ("done",          "Done",          (242, 142, 12),  (192, 98, 4),    "check"),
    ("delete",        "Delete",        (68, 78, 98),    (38, 44, 58),    "delete"),
    ("scale",         "Scale",         (68, 78, 98),    (38, 44, 58),    "scale"),
    ("mood",          "Mood",          (124, 72, 188),  (82, 42, 134),   "mood"),
    ("rotate",        "Rotate",        (68, 78, 98),    (38, 44, 58),    "rotate"),
    ("normal_render", "Normal Render", (48, 114, 196),  (28, 76, 142),   "export"),
    ("movie_mode",    "Movie Mode",    (242, 142, 12),  (192, 98, 4),    "play"),
    ("feed",          "Feed",          (242, 142, 12),  (192, 98, 4),    "layers"),
    ("profile",       "Profile",       (68, 78, 98),    (38, 44, 58),    "char"),
    ("plus_big",      "+",             (242, 142, 12),  (192, 98, 4),    "add"),
    ("login",         "Login",         (52, 114, 196),  (32, 76, 142),   "char"),
    ("edit",          "Edit",          (52, 114, 196),  (32, 76, 142),   "pitch"),
    ("del",           "Del",           (216, 56, 56),   (156, 32, 32),   "delete"),
    ("res_360",       "360p",          (68, 78, 98),    (38, 44, 58),    "frame"),
    ("res_480",       "480p",          (68, 78, 98),    (38, 44, 58),    "frame"),
    ("res_1080",      "1080p",         (242, 142, 12),  (192, 98, 4),    "frame"),
    ("play_check",    "Play Check",    (46, 168, 92),   (26, 118, 60),   "play"),
    ("set_btn",       "Set",           (46, 168, 92),   (26, 118, 60),   "check"),
    ("import_btn",    "+ Import",      (46, 168, 92),   (26, 118, 60),   "add"),
]


def _load_bold_font(size):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "C:/Windows/Fonts/seguisb.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _gradient_fill(size, c_top, c_bot, alpha=255):
    w, h = max(1, size[0]), max(1, size[1])
    img = PILImage.new("RGBA", (w, h), (0, 0, 0, 0))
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


def _rounded_mask(size, radius):
    mask = PILImage.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return mask


def _draw_icon(draw, icon_type, cx, cy, s):
    if icon_type == "none":
        return
    fg = (255, 255, 255, 252)
    lw = max(2, int(s * 0.13))

    if icon_type == "play":
        draw.polygon([(cx - s * 0.34, cy - s * 0.44), (cx - s * 0.34, cy + s * 0.44), (cx + s * 0.48, cy)], fill=fg)
    elif icon_type == "stop":
        draw.rounded_rectangle([cx - s * 0.34, cy - s * 0.34, cx + s * 0.34, cy + s * 0.34], radius=4, fill=fg)
    elif icon_type == "add":
        draw.line([cx - s * 0.38, cy, cx + s * 0.38, cy], fill=fg, width=lw + 1)
        draw.line([cx, cy - s * 0.38, cx, cy + s * 0.38], fill=fg, width=lw + 1)
    elif icon_type == "mic":
        draw.rounded_rectangle([cx - s * 0.18, cy - s * 0.44, cx + s * 0.18, cy + s * 0.10], radius=int(s * 0.18), fill=fg)
        draw.arc([cx - s * 0.34, cy - s * 0.18, cx + s * 0.34, cy + s * 0.24], start=0, end=180, fill=fg, width=lw)
        draw.line([cx, cy + s * 0.24, cx, cy + s * 0.46], fill=fg, width=lw)
    elif icon_type == "layers":
        for dy in (-s * 0.22, 0.0, s * 0.22):
            pts = [(cx, cy + dy - s * 0.14), (cx + s * 0.44, cy + dy), (cx, cy + dy + s * 0.14), (cx - s * 0.44, cy + dy)]
            draw.polygon(pts, outline=fg, fill=(255, 255, 255, 65))
    elif icon_type in ("bg", "image"):
        draw.rounded_rectangle([cx - s * 0.44, cy - s * 0.34, cx + s * 0.44, cy + s * 0.34], radius=5, outline=fg, width=lw)
        draw.ellipse([cx + s * 0.10, cy - s * 0.22, cx + s * 0.28, cy - s * 0.04], fill=fg)
    elif icon_type == "char":
        draw.ellipse([cx - s * 0.22, cy - s * 0.44, cx + s * 0.22, cy], fill=fg)
        draw.rounded_rectangle([cx - s * 0.38, cy + s * 0.06, cx + s * 0.38, cy + s * 0.46], radius=8, fill=fg)
    elif icon_type == "frame":
        draw.rounded_rectangle([cx - s * 0.44, cy - s * 0.34, cx + s * 0.44, cy + s * 0.34], radius=5, outline=fg, width=lw)
        draw.line([cx - s * 0.20, cy - s * 0.34, cx - s * 0.20, cy + s * 0.34], fill=fg, width=max(2, lw - 1))
        draw.line([cx + s * 0.20, cy - s * 0.34, cx + s * 0.20, cy + s * 0.34], fill=fg, width=max(2, lw - 1))
    elif icon_type in ("fx", "sticker"):
        pts = [
            (cx, cy - s * 0.46),
            (cx + s * 0.13, cy - s * 0.13),
            (cx + s * 0.46, cy),
            (cx + s * 0.13, cy + s * 0.13),
            (cx, cy + s * 0.46),
            (cx - s * 0.13, cy + s * 0.13),
            (cx - s * 0.46, cy),
            (cx - s * 0.13, cy - s * 0.13),
        ]
        draw.polygon(pts, fill=fg)
    elif icon_type == "vehicle":
        draw.rounded_rectangle([cx - s * 0.46, cy - s * 0.18, cx + s * 0.46, cy + s * 0.20], radius=6, outline=fg, width=lw)
        draw.ellipse([cx - s * 0.34, cy + s * 0.10, cx - s * 0.10, cy + s * 0.34], fill=fg)
        draw.ellipse([cx + s * 0.10, cy + s * 0.10, cx + s * 0.34, cy + s * 0.34], fill=fg)
    elif icon_type == "music":
        draw.ellipse([cx - s * 0.34, cy + s * 0.08, cx - s * 0.08, cy + s * 0.34], fill=fg)
        draw.ellipse([cx + s * 0.08, cy + s * 0.02, cx + s * 0.34, cy + s * 0.28], fill=fg)
        draw.line([cx - s * 0.08, cy + s * 0.20, cx - s * 0.08, cy - s * 0.34], fill=fg, width=lw)
        draw.line([cx + s * 0.34, cy + s * 0.14, cx + s * 0.34, cy - s * 0.40], fill=fg, width=lw)
        draw.line([cx - s * 0.08, cy - s * 0.34, cx + s * 0.34, cy - s * 0.40], fill=fg, width=lw)
    elif icon_type == "text":
        draw.line([cx - s * 0.38, cy - s * 0.32, cx + s * 0.38, cy - s * 0.32], fill=fg, width=lw)
        draw.line([cx, cy - s * 0.32, cx, cy + s * 0.38], fill=fg, width=lw)
    elif icon_type in ("action", "all_action"):
        draw.polygon([(cx - s * 0.28, cy - s * 0.38), (cx - s * 0.28, cy + s * 0.38), (cx + s * 0.42, cy)], fill=fg)
    elif icon_type == "close":
        draw.line([cx - s * 0.28, cy - s * 0.28, cx + s * 0.28, cy + s * 0.28], fill=fg, width=lw + 1)
        draw.line([cx + s * 0.28, cy - s * 0.28, cx - s * 0.28, cy + s * 0.28], fill=fg, width=lw + 1)
    elif icon_type == "check":
        draw.line([cx - s * 0.34, cy + s * 0.02, cx - s * 0.06, cy + s * 0.30], fill=fg, width=lw + 1)
        draw.line([cx - s * 0.06, cy + s * 0.30, cx + s * 0.38, cy - s * 0.26], fill=fg, width=lw + 1)
    elif icon_type == "delete":
        draw.line([cx - s * 0.34, cy - s * 0.28, cx + s * 0.34, cy - s * 0.28], fill=fg, width=lw)
        draw.rounded_rectangle([cx - s * 0.24, cy - s * 0.22, cx + s * 0.24, cy + s * 0.40], radius=4, outline=fg, width=lw)
    elif icon_type == "scale":
        draw.line([cx - s * 0.36, cy + s * 0.32, cx + s * 0.36, cy - s * 0.32], fill=fg, width=lw)
        draw.line([cx + s * 0.10, cy - s * 0.32, cx + s * 0.36, cy - s * 0.32], fill=fg, width=lw)
        draw.line([cx + s * 0.36, cy - s * 0.32, cx + s * 0.36, cy - s * 0.06], fill=fg, width=lw)
    elif icon_type == "mood":
        draw.ellipse([cx - s * 0.38, cy - s * 0.38, cx + s * 0.38, cy + s * 0.38], outline=fg, width=lw)
        draw.ellipse([cx - s * 0.18, cy - s * 0.14, cx - s * 0.08, cy - s * 0.04], fill=fg)
        draw.ellipse([cx + s * 0.08, cy - s * 0.14, cx + s * 0.18, cy - s * 0.04], fill=fg)
        draw.arc([cx - s * 0.20, cy - s * 0.04, cx + s * 0.20, cy + s * 0.22], start=15, end=165, fill=fg, width=lw)
    elif icon_type == "rotate":
        draw.arc([cx - s * 0.34, cy - s * 0.34, cx + s * 0.34, cy + s * 0.34], start=35, end=315, fill=fg, width=lw)
    elif icon_type == "pitch":
        for idx, ox in enumerate((-s * 0.28, 0.0, s * 0.28)):
            draw.line([cx + ox, cy - s * 0.38, cx + ox, cy + s * 0.38], fill=fg, width=max(2, lw))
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
        tx, ty = cx + sign * s * 0.28, cy + s * 0.04
        draw.polygon([(tx, ty - s * 0.14), (tx, ty + s * 0.14), (tx + sign * s * 0.20, ty)], fill=fg)


def ensure_png_buttons_exist(force=False):
    os.makedirs(PNG_BTN_DIR, exist_ok=True)
    ver_marker = os.path.join(PNG_BTN_DIR, f".{PNG_VERSION_TAG}")
    if not force and os.path.exists(ver_marker):
        all_ok = all(
            os.path.exists(os.path.join(PNG_BTN_DIR, f"btn_{k}_{st}.png"))
            for k, _, _, _, _ in BUTTON_SPECS
            for st in ("normal", "pressed")
        )
        if all_ok:
            return

    w, h = 168, 128
    pad = 10
    radius = 22
    font_icon = _load_bold_font(18)
    font_text_only = _load_bold_font(20)

    for key, label, c_top, c_bot, icon_type in BUTTON_SPECS:
        for state in ("normal", "pressed"):
            is_pressed = (state == "pressed")
            y_press = 2 if is_pressed else 0
            shadow_dy = 1 if is_pressed else 3
            shadow_alpha = 28 if is_pressed else 52

            out_img = PILImage.new("RGBA", (w, h), (0, 0, 0, 0))
            bw, bh = w - pad * 2, h - pad * 2 - 4

            sh_layer = PILImage.new("RGBA", (w, h), (0, 0, 0, 0))
            sh_fill = PILImage.new("RGBA", (bw, bh), (0, 0, 0, shadow_alpha))
            sh_layer.paste(sh_fill, (pad, pad + shadow_dy), _rounded_mask((bw, bh), radius))
            sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=3 if not is_pressed else 2))
            out_img = PILImage.alpha_composite(out_img, sh_layer)

            t_col = tuple(max(0, int(v * 0.86)) for v in c_top) if is_pressed else c_top
            b_col = tuple(max(0, int(v * 0.84)) for v in c_bot) if is_pressed else c_bot
            grad = _gradient_fill((bw, bh), t_col, b_col, alpha=245)
            body = PILImage.new("RGBA", (bw, bh), (0, 0, 0, 0))
            body.paste(grad, (0, 0), _rounded_mask((bw, bh), radius))

            b_draw = ImageDraw.Draw(body)

            if icon_type == "none":
                bbox = b_draw.textbbox((0, 0), label, font=font_text_only)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                tx = max(6.0, (bw - tw) * 0.5)
                ty = (bh - th) * 0.5 - 2
                b_draw.text((tx, ty), label, font=font_text_only, fill=(255, 255, 255, 252))
            else:
                _draw_icon(b_draw, icon_type, bw * 0.5, bh * 0.34, s=min(bw, bh) * 0.31)
                bbox = b_draw.textbbox((0, 0), label, font=font_icon)
                tw = bbox[2] - bbox[0]
                tx = max(6.0, (bw - tw) * 0.5)
                ty = bh * 0.58
                b_draw.text((tx, ty), label, font=font_icon, fill=(255, 255, 255, 252))

            out_img.paste(body, (pad, pad + y_press), body)
            out_file = os.path.join(PNG_BTN_DIR, f"btn_{key}_{state}.png")
            out_img.save(out_file, "PNG")

    with open(ver_marker, "w", encoding="utf-8") as f:
        f.write(PNG_VERSION_TAG)


def _attach_press_animation(widget):
    def _down(*args):
        Animation.cancel_all(widget)
        Animation(opacity=0.82, duration=0.05).start(widget)

    def _up(*args):
        Animation.cancel_all(widget)
        Animation(opacity=1.0, duration=0.07).start(widget)

    widget.bind(on_press=_down, on_release=_up)
    return widget


class AnimatedPhysicalPngButton(ButtonBehavior, Image):
    """Physical-feel animated button using normal/pressed PNGs without moving widget pos."""

    def __init__(self, btn_key, assets_dir=PNG_BTN_DIR, **kwargs):
        kwargs.setdefault("allow_stretch", True)
        kwargs.setdefault("keep_ratio", False)
        super().__init__(**kwargs)
        self.btn_key = btn_key
        self.normal_png = os.path.join(assets_dir, f"btn_{btn_key}_normal.png")
        self.pressed_png = os.path.join(assets_dir, f"btn_{btn_key}_pressed.png")
        if not os.path.exists(self.pressed_png):
            self.pressed_png = self.normal_png
        self.source = self.normal_png
        self.reload()

    def set_bg(self, col):
        return

    def on_press(self):
        if os.path.exists(self.pressed_png):
            self.source = self.pressed_png
            self.reload()
        Animation.cancel_all(self)
        Animation(opacity=0.92, duration=0.05).start(self)

    def on_release(self):
        if os.path.exists(self.normal_png):
            self.source = self.normal_png
            self.reload()
        Animation.cancel_all(self)
        Animation(opacity=1.0, duration=0.07).start(self)


def make_app_png_button(btn_key, text="", font_size='11sp', bg_color=(0.16, 0.16, 0.20, 0.92), radius=10, **kwargs):
    try:
        ensure_png_buttons_exist(force=False)
    except Exception:
        pass
    n_path = os.path.join(PNG_BTN_DIR, f"btn_{btn_key}_normal.png")
    p_path = os.path.join(PNG_BTN_DIR, f"btn_{btn_key}_pressed.png")
    if os.path.exists(n_path) and os.path.exists(p_path):
        return AnimatedPhysicalPngButton(btn_key=btn_key, **kwargs)
    btn = RoundedBtn(text=text, font_size=font_size, bold=True, bg_color=bg_color, radius=radius, **kwargs)
    return _attach_press_animation(btn)


def build_studio_ui_widgets(studio):
    """Builds Studio UI widgets while keeping + Add popup buttons compact like short/9:16 size."""
    try:
        ensure_png_buttons_exist(force=False)
    except Exception:
        pass

    studio.lbl_edit_header = Label(
        text="Edit Character", font_size='15sp', bold=True,
        color=(1.0, 0.76, 0.25, 1), pos_hint={'center_x': 0.5, 'y': 0.455}, opacity=0
    )
    studio.root.add_widget(studio.lbl_edit_header)

    studio.top_quick_bar = BoxLayout(
        orientation='horizontal', spacing=6, size_hint=(None, None), size=(56, 48),
        pos_hint={'x': 0.015, 'top': 0.992}
    )
    btn_back = _attach_press_animation(RoundedBtn(
        text="<-", font_size='16sp', bold=True, bg_color=(0.16, 0.16, 0.20, 0.92),
        radius=10, size_hint=(None, None), size=(56, 46)
    ))
    btn_back.bind(on_press=studio.go_back_to_home)
    studio.top_quick_bar.add_widget(btn_back)
    studio.root.add_widget(studio.top_quick_bar)

    studio.top_export_bar = BoxLayout(
        orientation='horizontal', spacing=6, size_hint=(None, None), size=(136, 46),
        pos_hint={'right': 0.985, 'top': 0.990}
    )
    studio.btn_ratio_toggle = _attach_press_animation(RoundedBtn(
        text="9:16", font_size='10sp', bold=True, bg_color=(0.22, 0.62, 0.42, 0.94),
        radius=10, size_hint=(None, None), size=(46, 46)
    ))
    studio.btn_ratio_toggle.bind(on_press=studio.toggle_aspect_ratio)

    studio.btn_export = make_app_png_button(
        "export", "Export", '13sp', (1, 0.58, 0, 0.96), 10,
        size_hint=(None, None), size=(84, 46)
    )
    studio.btn_export.bind(on_press=studio.toggle_export_mode_popup)
    studio.top_export_bar.add_widget(studio.btn_ratio_toggle)
    studio.top_export_bar.add_widget(studio.btn_export)
    studio.root.add_widget(studio.top_export_bar)

    btn_w, btn_h = 72, 52

    studio.left_rail = BoxLayout(
        orientation='vertical', spacing=5, size_hint=(None, None), size=(btn_w, 254),
        pos_hint={'x': 0.015, 'top': 0.925}
    )
    studio.ur_stack = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None, height=108)
    btn_undo = make_app_png_button("undo", "Undo", '11sp', (0.16, 0.16, 0.20, 0.90), 12, size_hint=(None, None), size=(btn_w, btn_h))
    btn_undo.bind(on_press=studio.undo_last_action)
    btn_redo = make_app_png_button("redo", "Redo", '11sp', (0.16, 0.16, 0.20, 0.90), 12, size_hint=(None, None), size=(btn_w, btn_h))
    btn_redo.bind(on_press=studio.redo_last_action)
    studio.ur_stack.add_widget(btn_undo)
    studio.ur_stack.add_widget(btn_redo)

    studio.btn_layers = make_app_png_button("layers", "Layers", '10sp', (0.14, 0.14, 0.17, 0.90), 12, size_hint=(None, None), size=(btn_w, btn_h))
    studio.btn_layers.bind(on_press=studio.toggle_bottom_layers_panel)
    btn_add_item = make_app_png_button("add", "+ Add", '10sp', (0.14, 0.14, 0.17, 0.90), 12, size_hint=(None, None), size=(btn_w, btn_h))
    btn_add_item.bind(on_press=studio.toggle_add_item_popup)
    for w in [studio.ur_stack, studio.btn_layers, btn_add_item]:
        studio.left_rail.add_widget(w)
    studio.root.add_widget(studio.left_rail)

    studio.right_rail = BoxLayout(
        orientation='vertical', spacing=7, size_hint=(None, None), size=(btn_w, 229),
        pos_hint={'right': 0.985, 'top': 0.895}
    )
    btn_bg_side = make_app_png_button("bg", "BG", '11sp', (0.20, 0.48, 0.80, 0.92), 12, size_hint=(None, None), size=(btn_w, btn_h))
    btn_bg_side.bind(on_press=lambda x: studio.go_screen('bg_select'))
    btn_char_side = make_app_png_button("char", "Char", '11sp', (0.85, 0.42, 0.12, 0.92), 12, size_hint=(None, None), size=(btn_w, btn_h))
    btn_char_side.bind(on_press=lambda x: studio.go_screen('char_select'))
    studio.btn_play = make_app_png_button("play", "Play", '11sp', (0.16, 0.16, 0.19, 0.92), 12, size_hint=(None, None), size=(btn_w, btn_h))
    studio.btn_play.bind(on_press=studio.start_preview)
    btn_add_f = make_app_png_button("frame", "+Frame", '10sp', (0.18, 0.65, 0.35, 0.92), 12, size_hint=(None, None), size=(btn_w, btn_h))
    btn_add_f.bind(on_press=studio.capture_frame)
    for w in [btn_bg_side, btn_char_side, studio.btn_play, btn_add_f]:
        studio.right_rail.add_widget(w)
    studio.root.add_widget(studio.right_rail)

    studio.btn_voice = studio.btn_play
    studio.btn_mic = btn_add_f

    studio.zoom_line = VerticalZoomLine(on_scale_change=studio._on_zoom_line_change, pos=(-999, -999), opacity=0)
    studio.root.add_widget(studio.zoom_line)

    studio.dialogue_box = BoxLayout(orientation='horizontal', spacing=4, size_hint=(0.68, 0.055), pos_hint={'x': 0.16, 'y': -2})
    studio.dialogue_input = TextInput(hint_text="Dialogue likhein...", multiline=False, font_size='11sp')
    btn_ok_txt = make_app_png_button("set_btn", "Set", '11sp', (0.2, 0.65, 0.35, 1), 8, size_hint_x=0.25)
    btn_ok_txt.bind(on_press=studio.apply_dialogue)
    studio.dialogue_box.add_widget(studio.dialogue_input)
    studio.dialogue_box.add_widget(btn_ok_txt)
    studio.root.add_widget(studio.dialogue_box)

    studio.timeline_panel = FloatLayout(size_hint=(1, 0.26), pos_hint={'x': 0, 'y': 0})
    style_frosted_panel(studio.timeline_panel, fill_rgba=(0.06, 0.06, 0.08, 0.38), radius=12)
    studio.timeline_panel.bind(on_touch_down=studio._on_timeline_panel_touch_down)

    studio.frame_scroll = ScrollView(size_hint=(0.94, 0.56), pos_hint={'x': 0.03, 'y': 0.38})
    studio.frame_strip = BoxLayout(orientation='horizontal', spacing=8, size_hint_x=None, padding=4)
    studio.frame_strip.bind(minimum_width=studio.frame_strip.setter('width'))
    studio.frame_scroll.add_widget(studio.frame_strip)
    studio.timeline_panel.add_widget(studio.frame_scroll)

    studio.js_bar = BoxLayout(
        orientation='horizontal', spacing=10,
        size_hint=(None, None), size=(320, btn_h),
        pos_hint={'center_x': 0.5, 'y': 0.06}
    )
    studio.btn_join = make_app_png_button("join", "Join", '12sp', (0.14, 0.14, 0.17, 0.90), 12, size_hint=(None, None), size=(100, btn_h))
    studio.btn_join.bind(on_press=studio.arm_join_mode)
    studio.btn_split = make_app_png_button("split", "Split", '12sp', (0.14, 0.14, 0.17, 0.90), 12, size_hint=(None, None), size=(100, btn_h))
    studio.btn_split.bind(on_press=studio.arm_split_mode)
    studio.btn_between_fx = make_app_png_button("fx", "Frame+FX", '11sp', (0.14, 0.14, 0.17, 0.90), 12, size_hint=(None, None), size=(100, btn_h))
    studio.btn_between_fx.bind(on_press=studio.toggle_between_fx_popup)
    studio.js_bar.add_widget(studio.btn_join)
    studio.js_bar.add_widget(studio.btn_split)
    studio.js_bar.add_widget(studio.btn_between_fx)
    studio.timeline_panel.add_widget(studio.js_bar)
    studio.root.add_widget(studio.timeline_panel)

    studio.between_fx_popup = FloatLayout(size_hint=(0.82, 0.38), pos_hint={'center_x': 0.5, 'y': -2})
    style_focus_shadow_card(studio.between_fx_popup, fill_rgba=(0.10, 0.10, 0.13, 0.92), selected=True, radius=12)
    studio.between_fx_popup.add_widget(Label(
        text="Frame + Frame Effect", font_size='12sp', bold=True,
        color=(0.88, 0.62, 1, 1), pos_hint={'center_x': 0.36, 'y': 0.41}
    ))
    btn_bfx_close = make_app_png_button(
        "close", "X", '10sp', (0.85, 0.25, 0.25, 1), 8,
        size_hint=(0.12, 0.14), pos_hint={'x': 0.85, 'y': 0.82}
    )
    btn_bfx_close.bind(on_press=studio.hide_between_fx_popup)
    studio.between_fx_popup.add_widget(btn_bfx_close)
    bfx_grid = GridLayout(cols=3, spacing=6, padding=8, size_hint=(1, 0.76), pos_hint={'x': 0, 'y': 0.03})
    for fx_name in FRAME_BETWEEN_EFFECTS:
        fb = _attach_press_animation(RoundedBtn(text=fx_name, font_size='10sp', bold=True, bg_color=(0.20, 0.18, 0.28, 1), radius=8))
        fb.bind(on_press=lambda inst, fn=fx_name: studio.apply_between_frame_fx(fn))
        bfx_grid.add_widget(fb)
    studio.between_fx_popup.add_widget(bfx_grid)
    studio.root.add_widget(studio.between_fx_popup)

    studio.bottom_layers_panel = FloatLayout(size_hint=(1, 0.28), pos_hint={'x': 0, 'y': -2})
    style_frosted_panel(studio.bottom_layers_panel, fill_rgba=(0.06, 0.06, 0.09, 0.45), radius=12)

    studio.layers_scroll = ScrollView(size_hint=(0.94, 0.88), pos_hint={'x': 0.03, 'y': 0.06})
    studio.layers_strip = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=[2, 4])
    studio.layers_strip.bind(minimum_height=studio.layers_strip.setter('height'))
    studio.layers_scroll.add_widget(studio.layers_strip)
    studio.bottom_layers_panel.add_widget(studio.layers_scroll)
    studio.root.add_widget(studio.bottom_layers_panel)

    studio.edit_panel = FloatLayout(size_hint=(1, 0.24), pos_hint={'x': 0, 'y': -2})
    style_focus_shadow_card(studio.edit_panel, fill_rgba=(0.08, 0.08, 0.11, 0.82), selected=False, radius=12)

    edit_tools = BoxLayout(orientation='horizontal', spacing=4, size_hint=(0.72, 0.50), pos_hint={'x': 0.02, 'y': 0.25})
    btn_del = make_app_png_button("delete", "Delete", '9sp', (0.15, 0.15, 0.18, 1), 8)
    btn_del.bind(on_press=studio.delete_selected_actor)
    btn_act = make_app_png_button("actions", "Actions", '9sp', (0.25, 0.45, 0.85, 1), 8)
    btn_act.bind(on_press=lambda x: studio.open_library_browser("actions"))
    btn_scl = make_app_png_button("scale", "Scale", '9sp', (0.15, 0.15, 0.18, 1), 8)
    btn_scl.bind(on_press=studio.toggle_zoom_line)
    btn_exp = make_app_png_button("mood", "Mood", '9sp', (0.55, 0.3, 0.75, 1), 8)
    btn_exp.bind(on_press=lambda x: studio.open_library_browser("expressions"))
    btn_rot = make_app_png_button("rotate", "Rotate", '9sp', (0.15, 0.15, 0.18, 1), 8)
    btn_rot.bind(on_press=studio.rotate_selected_actor)
    for b in [btn_del, btn_act, btn_scl, btn_exp, btn_rot]:
        edit_tools.add_widget(b)
    studio.edit_panel.add_widget(edit_tools)

    btn_done = make_app_png_button(
        "done", "Done", '12sp', (1, 0.58, 0, 1), 10,
        size_hint=(0.20, 0.48), pos_hint={'x': 0.77, 'y': 0.26}
    )
    btn_done.bind(on_press=studio.exit_edit_mode)
    studio.edit_panel.add_widget(btn_done)
    studio.root.add_widget(studio.edit_panel)

    # Compact popup size matching short/9:16 proportions even when window is 16:9
    popup_w = min(380, max(280, int(Window.width * 0.44))) if Window.width > Window.height else int(Window.width * 0.76)
    popup_h = min(430, max(300, int(Window.height * 0.72))) if Window.width > Window.height else int(Window.height * 0.60)
    studio.add_item_popup = FloatLayout(
        size_hint=(None, None), size=(popup_w, popup_h),
        pos_hint={'center_x': 0.5, 'y': -2}
    )
    style_focus_shadow_card(studio.add_item_popup, fill_rgba=(0.11, 0.11, 0.14, 0.92), selected=True, radius=12)

    pop_grid = GridLayout(
        cols=3, spacing=7, padding=8,
        size_hint=(None, None), size=(popup_w - 16, popup_h - 68),
        pos_hint={'center_x': 0.5, 'y': 0.14}
    )
    menu_items = [
        ("add_char",    "Add Char",   lambda x: studio.go_screen('char_select')),
        ("add_bg",      "Background", lambda x: studio.go_screen('bg_select')),
        ("vehicles",    "Vehicles",   lambda x: studio.open_library_browser("vehicles")),
        ("add_image",   "Add Image",  studio.menu_import_image),
        ("memes",       "Memes/SFX",  lambda x: studio.open_library_browser("memes")),
        ("add_text",    "Add Text",   studio.menu_add_text),
        ("actions",     "Actions",    lambda x: studio.open_library_browser("actions")),
        ("vfx",         "VFX",        lambda x: studio.open_library_browser("vfx")),
        ("stickers",    "Stickers",   lambda x: studio.open_library_browser("stickers")),
        ("actions_all", "All Action", lambda x: studio.open_library_browser("actions_all")),
    ]
    for bkey, mtitle, mfunc in menu_items:
        mb = make_app_png_button(bkey, mtitle, '10sp', (0.17, 0.17, 0.20, 1), 8)
        mb.bind(on_press=mfunc)
        pop_grid.add_widget(mb)

    btn_close_pop = make_app_png_button(
        "close", "Close", '10sp', (1, 0.55, 0, 1), 8,
        size_hint=(None, None), size=(96, 36), pos_hint={'center_x': 0.5, 'y': 0.02}
    )
    btn_close_pop.bind(on_press=studio.toggle_add_item_popup)
    studio.add_item_popup.add_widget(pop_grid)
    studio.add_item_popup.add_widget(btn_close_pop)
    studio.root.add_widget(studio.add_item_popup)

    studio.export_mode_popup = FloatLayout(size_hint=(0.66, 0.20), pos_hint={'center_x': 0.5, 'y': -2})
    style_focus_shadow_card(studio.export_mode_popup, fill_rgba=(0.09, 0.09, 0.13, 0.96), selected=True, radius=10)
    studio.export_mode_popup.add_widget(Label(
        text="Select Export Mode",
        font_size='11sp', bold=True, color=(1.0, 0.76, 0.25, 1),
        pos_hint={'center_x': 0.5, 'y': 0.76}
    ))
    btn_normal_exp = make_app_png_button(
        "normal_render", "Normal Render", '10sp', (0.18, 0.45, 0.78, 1), 8,
        size_hint=(0.43, 0.46), pos_hint={'x': 0.05, 'y': 0.14}
    )
    btn_normal_exp.bind(on_press=lambda x: studio.run_clean_export(movie_mode=False))
    btn_movie_exp = make_app_png_button(
        "movie_mode", "Movie Mode", '10sp', (1.0, 0.58, 0.05, 1), 8,
        size_hint=(0.43, 0.46), pos_hint={'x': 0.52, 'y': 0.14}
    )
    btn_movie_exp.bind(on_press=lambda x: studio.run_clean_export(movie_mode=True))
    studio.export_mode_popup.add_widget(btn_normal_exp)
    studio.export_mode_popup.add_widget(btn_movie_exp)
    studio.root.add_widget(studio.export_mode_popup)

    studio.lib_popup = FloatLayout(size_hint=(0.80, 0.68), pos_hint={'center_x': 0.5, 'y': -2})
    style_focus_shadow_card(studio.lib_popup, fill_rgba=(0.09, 0.09, 0.12, 0.94), selected=True, radius=12)

    studio.lib_title = Label(text="Library", font_size='14sp', bold=True, pos_hint={'center_x': 0.35, 'y': 0.44})
    studio.lib_popup.add_widget(studio.lib_title)

    studio.btn_lib_import = make_app_png_button(
        "import_btn", "+ Import", '10sp', (0.2, 0.65, 0.35, 1),
        8, size_hint=(0.24, 0.07), pos_hint={'x': 0.56, 'y': 0.905}
    )
    studio.btn_lib_import.bind(on_press=studio.import_into_current_library)
    studio.lib_popup.add_widget(studio.btn_lib_import)

    btn_lib_close = make_app_png_button(
        "close", "X", '11sp', (0.85, 0.25, 0.25, 1), 8,
        size_hint=(0.11, 0.07), pos_hint={'x': 0.85, 'y': 0.905}
    )
    btn_lib_close.bind(on_press=studio.close_library_browser)
    studio.lib_popup.add_widget(btn_lib_close)

    studio.lib_scroll = ScrollView(size_hint=(0.94, 0.84), pos_hint={'x': 0.03, 'y': 0.03})
    studio.lib_grid = GridLayout(cols=4, spacing=8, size_hint_y=None, padding=4)
    studio.lib_grid.bind(minimum_height=studio.lib_grid.setter('height'))
    studio.lib_scroll.add_widget(studio.lib_grid)
    studio.lib_popup.add_widget(studio.lib_scroll)
    studio.root.add_widget(studio.lib_popup)
    
