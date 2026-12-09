from media_exports.export_engine import RoundedBtn, ExportDetailsScreen
from media_exports.export_engine import RoundedBtn, ExportDetailsScreen
import os
from kivy.utils import platform
from kivy.core.window import Window
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line, Ellipse
from kivy.clock import Clock

try:
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    tk = None
    filedialog = None

try:
    from PIL import Image as PILImage, ImageFilter, ImageDraw
except Exception:
    PILImage = None
    ImageFilter = None
    ImageDraw = None

_CACHED_DESIGNER_WALLPAPER = None


class ClippedStage(FloatLayout):
    """Full-screen stage layout without StencilView stack underflow."""
    pass


def ensure_android_permissions():
    if platform != 'android':
        return
    try:
        from android.permissions import request_permissions, Permission
        perms = [
            Permission.READ_EXTERNAL_STORAGE,
            Permission.WRITE_EXTERNAL_STORAGE,
            Permission.RECORD_AUDIO,
        ]
        request_permissions(perms)
    except Exception:
        pass


def generate_designer_blur_wallpaper():
    global _CACHED_DESIGNER_WALLPAPER
    if _CACHED_DESIGNER_WALLPAPER and os.path.exists(_CACHED_DESIGNER_WALLPAPER):
        return _CACHED_DESIGNER_WALLPAPER

    os.makedirs("assets", exist_ok=True)
    out_path = os.path.abspath("assets/ui_designer_blur_bg.png")

    if PILImage is not None and ImageFilter is not None and ImageDraw is not None:
        try:
            w, h = 540, 960
            base = PILImage.new("RGBA", (w, h), (10, 11, 15, 255))
            draw = ImageDraw.Draw(base, "RGBA")
            draw.ellipse([-100, 110, 390, 560], fill=(162, 86, 38, 120))
            draw.ellipse([175, 250, 620, 720], fill=(34, 88, 128, 115))
            draw.ellipse([-70, 510, 410, 960], fill=(74, 46, 104, 105))
            draw.rectangle([0, int(h * 0.44), w, h], fill=(6, 6, 9, 155))
            blurred = base.filter(ImageFilter.GaussianBlur(radius=46))
            blurred.convert("RGB").save(out_path, "PNG")
            _CACHED_DESIGNER_WALLPAPER = out_path
            return out_path
        except Exception:
            pass

    return ""


def attach_blur_wallpaper_bg(container, center_shadow=True):
    wp_path = generate_designer_blur_wallpaper()
    bg_img = None
    if wp_path and os.path.exists(wp_path):
        bg_img = Image(
            source=wp_path,
            size_hint=(None, None),
            pos=container.pos,
            size=container.size,
            allow_stretch=True,
            keep_ratio=False,
        )
        container.add_widget(bg_img, index=len(container.children))

    def _sync_wp(*args):
        x, y = container.pos
        w, h = container.size
        if bg_img is not None:
            bg_img.pos = (x, y)
            bg_img.size = (w, h)
        container.canvas.before.clear()
        with container.canvas.before:
            Color(0.05, 0.05, 0.07, 0.42 if bg_img is not None else 0.96)
            Rectangle(pos=(x, y), size=(w, h))

    container.bind(pos=_sync_wp, size=_sync_wp)
    Clock.schedule_once(_sync_wp, 0)
    return bg_img


def style_frosted_panel(widget, fill_rgba=(0.08, 0.08, 0.11, 0.55), border_rgba=(0.0, 0.0, 0.0, 0.0), radius=16):
    def _redraw(*args):
        widget.canvas.before.clear()
        with widget.canvas.before:
            Color(*fill_rgba)
            RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
    widget.bind(pos=_redraw, size=_redraw)
    _redraw()


def style_focus_shadow_card(widget, fill_rgba=(0.08, 0.08, 0.11, 0.26), selected=False, radius=16):
    def _redraw(*args):
        x, y = widget.x, widget.y
        w, h = widget.width, widget.height
        widget.canvas.before.clear()
        with widget.canvas.before:
            if selected:
                Color(1.0, 0.58, 0.08, 0.18)
                RoundedRectangle(pos=(x, y), size=(w, h), radius=[radius])
            Color(*fill_rgba)
            RoundedRectangle(pos=(x, y), size=(w, h), radius=[radius])
    widget.bind(pos=_redraw, size=_redraw)
    _redraw()


def apply_movie_orientation(mode):
    is_land = (mode == "landscape")
    if platform == 'android':
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            ActivityInfo = autoclass('android.content.pm.ActivityInfo')
            activity = PythonActivity.mActivity
            if activity is not None:
                req = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE if is_land else ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
                activity.setRequestedOrientation(req)
        except Exception:
            pass
    else:
        try:
            target_sz = (844, 420) if is_land else (390, 844)
            if tuple(Window.size) != target_sz:
                Window.size = target_sz
        except Exception:
            pass


def pick_file_safe(title="Select File", filetypes=None):
    if tk is not None and filedialog is not None:
        try:
            root_tk = tk.Tk()
            root_tk.withdraw()
            file_path = filedialog.askopenfilename(title=title, filetypes=filetypes or [("All Files", "*.*")])
            root_tk.destroy()
            return file_path
        except Exception:
            return ""
    return ""


def attach_full_screen_root(screen, root):
    screen.size_hint = (1, 1)
    screen.pos_hint = {'x': 0, 'y': 0}
    root.size_hint = (None, None)

    def _sync_root(*args):
        w = float(Window.width) if Window.width and Window.width > 10 else float(screen.width)
        h = float(Window.height) if Window.height and Window.height > 10 else float(screen.height)
        root.pos = (0, 0)
        root.size = (w, h)

    _sync_root()
    Clock.schedule_once(_sync_root, 0)
    screen.bind(pos=_sync_root, size=_sync_root)
    Window.bind(size=_sync_root)


class VerticalZoomLine(FloatLayout):
    def __init__(self, on_scale_change, **kwargs):
        super().__init__(**kwargs)
        self.on_scale_change = on_scale_change
        self.size_hint = (None, None)
        self.size = (38, 165)
        self.ratio = 0.50
        self.bind(pos=self._redraw, size=self._redraw)
        self._redraw()

    def set_from_scale(self, scale_val):
        self.ratio = max(0.0, min(1.0, (scale_val - 0.6) / 1.8))
        self._redraw()

    def _redraw(self, *args):
        self.canvas.clear()
        track_x = self.x + self.width * 0.5
        bot_y = self.y + 16
        top_y = self.y + self.height - 16
        knob_y = bot_y + (top_y - bot_y) * self.ratio
        with self.canvas:
            Color(0.09, 0.09, 0.12, 0.88)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[16])
            Color(0.65, 0.65, 0.72, 0.85)
            Line(points=[track_x, bot_y, track_x, top_y], width=2.8, cap='round')
            Color(1.0, 0.58, 0.0, 1.0)
            Line(points=[track_x, bot_y, track_x, knob_y], width=3.2, cap='round')
            Color(1.0, 0.72, 0.15, 1.0)
            Ellipse(pos=(track_x - 9, knob_y - 9), size=(18, 18))

    def _update_ratio_from_y(self, ty):
        bot_y = self.y + 16
        top_y = self.y + self.height - 16
        if top_y <= bot_y:
            return
        self.ratio = max(0.0, min(1.0, (ty - bot_y) / (top_y - bot_y)))
        self._redraw()
        if self.on_scale_change:
            self.on_scale_change(0.6 + self.ratio * 1.8)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._update_ratio_from_y(touch.y)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if self.collide_point(*touch.pos):
            self._update_ratio_from_y(touch.y)
            return True
        return super().on_touch_move(touch)
    
