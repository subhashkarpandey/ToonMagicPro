import os
import json
import shutil
import subprocess
import time
import glob
import random
import wave
import copy
import threading
import numpy as np

try:
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    tk = None
    filedialog = None

try:
    import sounddevice as sd
except Exception:
    sd = None

try:
    from scipy.io.wavfile import write as scipy_wav_write
except Exception:
    scipy_wav_write = None

try:
    from PIL import Image as PILImage, ImageFilter, ImageDraw
except Exception:
    PILImage = None
    ImageFilter = None
    ImageDraw = None

from kivy.app import App
from kivy.utils import platform
from kivy.core.window import Window
from kivy.core.audio import SoundLoader
from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line, Ellipse, Fbo, ClearColor, ClearBuffers, Scale, Translate
from kivy.clock import Clock

from media_exports.export_engine import RoundedBtn
from characters.actor_rig import (
    CHAR_DISPLAY_NAMES, VOICE_PROFILES, EXPRESSIONS_20, LIVE_ACTIONS_25,
    BoneRiggedActor, LiveVehicleWidget
)
from timeline_tools.timeline_manager import TimelineFrameCard, blend_two_frames, split_frame_file
from styles_skills.motion_and_vfx import SCREEN_VFX_15, draw_screen_vfx

FRAME_BETWEEN_EFFECTS = [
    "None",
    "Fade Cross",
    "Flash Cut",
    "Zoom In",
    "Slide Left",
    "Shake Hit",
]

_CACHED_DESIGNER_WALLPAPER = None
AUTOSAVE_DRAFT_FILE = os.path.abspath("autosave_draft.json")


class ClippedStage(FloatLayout):
    """Full-screen stage layout without StencilView stack underflow."""
    pass


class AutoCameraDirector:
    def __init__(self, canvas_width=1920, canvas_height=1080):
        self.w = canvas_width
        self.h = canvas_height

    def get_camera_transform(self, current_time, dialogue_timeline, char_positions):
        active_speaker = None
        listener = None
        elapsed_in_dialogue = 0.0

        for seg in (dialogue_timeline or []):
            if seg.get('start', 0.0) <= current_time <= seg.get('end', 0.0):
                active_speaker = seg.get('char_id')
                elapsed_in_dialogue = current_time - seg.get('start', 0.0)
                for cid in (char_positions or {}):
                    if cid != active_speaker:
                        listener = cid
                break

        if not active_speaker or not char_positions or active_speaker not in char_positions:
            return 1.0, 0.0, 0.0

        target_char = active_speaker
        if listener and listener in char_positions and (3.0 <= elapsed_in_dialogue <= 5.0):
            target_char = listener

        zoom = 1.8
        cx, cy = char_positions[target_char]
        tx = (self.w / 2.0) - (cx * zoom)
        ty = (self.h / 2.0) - ((cy + 80.0) * zoom)

        tx = min(0.0, max(self.w - (self.w * zoom), tx))
        ty = min(0.0, max(self.h - (self.h * zoom), ty))
        return zoom, tx, ty


def export_clean_full_hd(cartoon_canvas, ui_widgets_to_hide, audio_path, output_path,
                         duration, fps=30, movie_mode=True,
                         dialogue_timeline=None, char_positions=None,
                         on_update_time=None):
    width, height = 1920, 1080
    total_frames = max(1, min(int(duration * fps), 600))
    director = AutoCameraDirector(width, height)

    hidden_prev = []
    for widget in (ui_widgets_to_hide or []):
        if widget is not None:
            hidden_prev.append((widget, widget.opacity, widget.disabled))
            widget.opacity = 0
            widget.disabled = True

    ffmpeg_cmd = [
        'ffmpeg', '-y',
        '-f', 'rawvideo',
        '-vcodec', 'rawvideo',
        '-s', f'{width}x{height}',
        '-pix_fmt', 'rgba',
        '-r', str(fps),
        '-i', '-',
    ]
    has_audio = bool(audio_path and os.path.exists(audio_path))
    if has_audio:
        ffmpeg_cmd.extend(['-i', audio_path])

    ffmpeg_cmd.extend([
        '-c:v', 'libx264',
        '-preset', 'ultrafast',
        '-crf', '18',
        '-b:v', '10000k',
        '-pix_fmt', 'yuv420p',
    ])
    if has_audio:
        ffmpeg_cmd.extend(['-c:a', 'aac', '-b:a', '192k', '-shortest'])

    ffmpeg_cmd.append(output_path)

    process = None
    fbo = None
    try:
        if shutil.which("ffmpeg") is None:
            return False
        process = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        fbo = Fbo(size=(width, height), with_stencilbuffer=False)
        cw = max(1.0, float(getattr(cartoon_canvas, 'width', width) or width))
        ch = max(1.0, float(getattr(cartoon_canvas, 'height', height) or height))

        for frame_idx in range(total_frames):
            current_time = frame_idx / float(fps)
            if callable(on_update_time):
                on_update_time(current_time)

            if movie_mode and dialogue_timeline and char_positions:
                zoom, tx, ty = director.get_camera_transform(
                    current_time, dialogue_timeline, char_positions
                )
            else:
                zoom, tx, ty = 1.0, 0.0, 0.0

            fbo.bind()
            fbo.clear_buffer()
            with fbo:
                ClearColor(0, 0, 0, 1)
                ClearBuffers()
                scale_x = (width / cw) * zoom
                scale_y = (height / ch) * zoom
                Translate(tx, ty, 0)
                Scale(scale_x, scale_y, 1)

            fbo.draw()
            fbo.release()

            raw_pixels = fbo.texture.pixels
            frame_array = np.frombuffer(raw_pixels, dtype=np.uint8).reshape((height, width, 4))
            frame_array = np.flipud(frame_array)
            if process.stdin:
                process.stdin.write(frame_array.tobytes())

        return os.path.exists(output_path)
    except Exception as e:
        print("Clean Full HD FFmpeg export note:", e)
        return False
    finally:
        if process and process.stdin:
            try:
                process.stdin.close()
            except Exception:
                pass
        if process:
            try:
                process.wait(timeout=10)
            except Exception:
                pass
        for widget, prev_op, prev_dis in hidden_prev:
            try:
                widget.opacity = prev_op
                widget.disabled = prev_dis
            except Exception:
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


def get_customer_export_dir():
    ensure_android_permissions()
    if platform == 'android':
        candidates = []
        try:
            from android.storage import primary_external_storage_path
            ext = primary_external_storage_path()
            candidates.append(os.path.join(ext, "Download", "ToonMagicPro"))
            candidates.append(os.path.join(ext, "DCIM", "ToonMagicPro"))
        except Exception:
            pass
        candidates.extend([
            "/storage/emulated/0/Download/ToonMagicPro",
            "/storage/emulated/0/DCIM/ToonMagicPro",
        ])
        try:
            app = App.get_running_app()
            if app and getattr(app, "user_data_dir", ""):
                candidates.append(os.path.join(app.user_data_dir, "exported_movies"))
        except Exception:
            pass

        for path in candidates:
            try:
                os.makedirs(path, exist_ok=True)
                test_file = os.path.join(path, ".write_test")
                with open(test_file, "w", encoding="utf-8") as tf:
                    tf.write("ok")
                os.remove(test_file)
                return path
            except Exception:
                continue

    try:
        app = App.get_running_app()
        if app and getattr(app, "user_data_dir", ""):
            fallback = os.path.join(app.user_data_dir, "exported_movies")
            os.makedirs(fallback, exist_ok=True)
            return fallback
    except Exception:
        pass

    out_dir = os.path.abspath("exported_movies")
    try:
        os.makedirs(out_dir, exist_ok=True)
    except Exception:
        pass
    return out_dir


def save_unlimited_movie_package(frames, bg_path="", movie_title="My Movie", movie_mode=True, dialogue_timeline=None):
    out_root = get_customer_export_dir()
    safe_name = "".join(ch if ch.isalnum() or ch in (" ", "_", "-") else "_" for ch in (movie_title or "My Movie")).strip() or "My_Movie"
    ms = int(time.time() * 1000) % 1000
    stamp = f"{time.strftime('%Y%m%d_%H%M%S')}_{ms:03d}"
    proj_dir = os.path.join(out_root, f"{safe_name}_{stamp}")
    os.makedirs(proj_dir, exist_ok=True)

    saved_frames = []
    for idx, fr in enumerate(frames or []):
        src = fr.get("path", "")
        fx = fr.get("between_fx", "None")
        dst_path = os.path.join(proj_dir, f"frame_{idx + 1:03d}.png")
        if src and os.path.exists(src):
            try:
                shutil.copy2(src, dst_path)
            except Exception:
                pass
        saved_frames.append({
            "index": idx + 1,
            "file": os.path.basename(dst_path) if os.path.exists(dst_path) else "",
            "between_fx": fx,
            "char_name": fr.get("char_name", ""),
        })

    manifest = {
        "title": movie_title,
        "exported_at": stamp,
        "background": bg_path,
        "movie_mode": bool(movie_mode),
        "dialogue_timeline": dialogue_timeline or [],
        "total_frames": len(saved_frames),
        "frames": saved_frames,
    }
    try:
        with open(os.path.join(proj_dir, "movie_export.json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    return proj_dir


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


def write_wav_safe(filepath, sample_rate, samples_int16):
    if scipy_wav_write is not None:
        scipy_wav_write(filepath, sample_rate, samples_int16)
        return
    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(samples_int16.tobytes())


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


class DraggableLayerSlot(BoxLayout):
    def __init__(self, slot_idx, item, track_w, studio, **kwargs):
        super().__init__(orientation='horizontal', size_hint=(None, None), size=(track_w, 38), padding=[2, 2], **kwargs)
        self.slot_idx = slot_idx
        self.item = item
        self.track_w = track_w
        self.studio = studio
        self._dragging = False
        self._drag_start_y = 0.0
        self._orig_y = 0.0

        total_frames = max(1, len(studio.frames))
        start_f = min(item.get("start_frame", 0), max(0, total_frames - 1))
        active_span = max(1, total_frames - start_f) if len(studio.frames) > 0 else 1

        left_ratio = start_f / float(total_frames)
        span_ratio = min(1.0 - left_ratio, active_span / float(total_frames))

        left_px = max(0.0, track_w * left_ratio)
        bar_w = max(84.0, min(track_w - left_px, track_w * span_ratio))

        if left_px > 0:
            self.add_widget(BoxLayout(size_hint=(None, 1), width=left_px))

        self.bar = BoxLayout(
            orientation='horizontal',
            size_hint=(None, 1),
            width=bar_w,
            padding=[5, 3],
            spacing=6,
        )
        is_active_actor = (item["kind"] == "actor" and item.get("actor") == studio.active_actor)
        style_focus_shadow_card(
            self.bar,
            fill_rgba=(1.0, 0.88, 0.68, 0.30) if is_active_actor else (1.0, 1.0, 1.0, 0.16),
            selected=is_active_actor,
            radius=9,
        )

        tpath = item.get("thumb", "")
        if tpath and os.path.exists(tpath):
            self.bar.add_widget(Image(source=tpath, size_hint=(None, 1), width=26, allow_stretch=True, keep_ratio=True))

        lbl = Label(
            text=f"{slot_idx + 1}. {item.get('label', 'Item')}",
            font_size='11sp',
            bold=True,
            color=(1.0, 0.82, 0.32, 1.0) if is_active_actor else (1.0, 1.0, 1.0, 0.96),
            halign='left',
            valign='middle',
            shorten=True,
            shorten_from='right',
        )
        lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], val[1])))
        self.bar.add_widget(lbl)

        drag_hint = Label(
            text="::",
            font_size='12sp',
            bold=True,
            color=(1.0, 1.0, 1.0, 0.55),
            size_hint=(None, 1),
            width=20,
        )
        self.bar.add_widget(drag_hint)
        self.add_widget(self.bar)

    def on_touch_down(self, touch):
        if self.bar.collide_point(*touch.pos):
            touch.grab(self)
            self._dragging = True
            self._drag_start_y = touch.y
            self._orig_y = self.y
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self and self._dragging:
            dy = touch.y - self._drag_start_y
            self.y = self._orig_y + dy
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            moved_dy = touch.y - self._drag_start_y
            self._dragging = False
            if abs(moved_dy) > 16.0:
                step_shift = int(round(-moved_dy / 42.0))
                if step_shift == 0:
                    step_shift = -1 if moved_dy > 0 else 1
                target_idx = max(0, min(len(self.studio.layer_items) - 1, self.slot_idx + step_shift))
                self.studio.swap_layer_slots(self.slot_idx, target_idx)
            else:
                self.studio.refresh_bottom_layers_strip()
                if self.item["kind"] == "actor" and self.item.get("actor") is not None:
                    self.studio.focus_actor_from_layer(self.item["actor"])
            return True
        return super().on_touch_up(touch)


class SplashScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = FloatLayout()
        attach_full_screen_root(self, root)
        attach_blur_wallpaper_bg(root, center_shadow=False)
        root.add_widget(Label(
            text="[b][color=ff6200]ToonMagic[/color][/b]\n[size=14][color=e5e5e5]Create Your Own Cartoon Movies[/color][/size]",
            markup=True, font_size='28sp', halign='center', pos_hint={'center_x': 0.5, 'center_y': 0.68}
        ))
        if os.path.exists("assets/splash_art.png"):
            root.add_widget(Image(source="assets/splash_art.png", size_hint=(0.56, 0.34), pos_hint={'center_x': 0.5, 'center_y': 0.45}))
        bar_box = BoxLayout(orientation='horizontal', spacing=6, size_hint=(0.52, 0.007), pos_hint={'center_x': 0.5, 'center_y': 0.31})
        self.segments = []
        for i in range(4):
            seg = Button(background_normal='', background_color=(1, 1, 1, 1) if i == 0 else (0.35, 0.35, 0.38, 1))
            bar_box.add_widget(seg)
            self.segments.append(seg)
        root.add_widget(bar_box)
        self.add_widget(root)
        self.step = 0

    def on_enter(self):
        ensure_android_permissions()
        App.get_running_app().movie_mode = "portrait"
        apply_movie_orientation("portrait")
        self.step = 0
        Clock.schedule_interval(self.animate_loader, 0.3)

    def animate_loader(self, dt):
        self.step += 1
        if self.step < 4:
            self.segments[self.step].background_color = (1, 1, 1, 1)
        else:
            Clock.unschedule(self.animate_loader)
            self.manager.current = 'home'


class ProfileScreen(Screen):
    """Profile page housing Drafts and future Biodata / Gmail Login."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)

        btn_back = RoundedBtn(
            text="<-", font_size='14sp', bold=True, bg_color=(0.16, 0.16, 0.20, 1), radius=10,
            size_hint=(0.12, 0.055), pos_hint={'x': 0.03, 'y': 0.91}
        )
        btn_back.bind(on_press=self.go_home)
        self.root.add_widget(btn_back)

        self.root.add_widget(Label(
            text="Profile", font_size='17sp', bold=True,
            pos_hint={'center_x': 0.5, 'y': 0.935}
        ))

        account_box = FloatLayout(size_hint=(0.90, 0.22), pos_hint={'center_x': 0.5, 'y': 0.65})
        style_frosted_panel(account_box, fill_rgba=(0.10, 0.10, 0.14, 0.88), radius=10)
        account_box.add_widget(Label(
            text="Biodata & Gmail Login\n(Coming Soon)", font_size='12sp', bold=True,
            color=(0.85, 0.86, 0.90, 1), pos_hint={'center_x': 0.36, 'center_y': 0.5}
        ))
        btn_gmail_placeholder = RoundedBtn(
            text="Gmail Login", font_size='10sp', bold=True, bg_color=(0.22, 0.48, 0.86, 1), radius=10,
            size_hint=(0.28, 0.36), pos_hint={'x': 0.68, 'center_y': 0.5}
        )
        btn_gmail_placeholder.bind(on_press=self._on_gmail_placeholder)
        account_box.add_widget(btn_gmail_placeholder)
        self.root.add_widget(account_box)

        self.drafts_section = FloatLayout(size_hint=(0.90, 0.24), pos_hint={'center_x': 0.5, 'y': 0.36})
        style_frosted_panel(self.drafts_section, fill_rgba=(0.10, 0.10, 0.14, 0.92), radius=10)
        self.drafts_section.add_widget(Label(
            text="Drafts", font_size='12sp', bold=True, color=(1.0, 0.76, 0.25, 1),
            size_hint=(0.30, 0.22), pos_hint={'x': 0.03, 'y': 0.74}, halign='left'
        ))

        self.draft_thumb = Image(
            size_hint=(None, None), size=(96, 54), pos_hint={'x': 0.03, 'y': 0.12},
            allow_stretch=True, keep_ratio=True
        )
        self.drafts_section.add_widget(self.draft_thumb)

        self.lbl_draft_info = Label(
            text="No draft", font_size='10sp', bold=True, color=(0.92, 0.92, 0.96, 1),
            halign='left', valign='middle', size_hint=(0.34, 0.58), pos_hint={'x': 0.31, 'y': 0.12}
        )
        self.lbl_draft_info.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], val[1])))
        self.drafts_section.add_widget(self.lbl_draft_info)

        self.btn_draft_edit = RoundedBtn(
            text="16:9 Edit", font_size='9sp', bold=True, bg_color=(0.20, 0.58, 0.95, 1), radius=10,
            size_hint=(None, None), size=(76, 42), pos_hint={'x': 0.65, 'y': 0.18}
        )
        self.btn_draft_edit.bind(on_press=self.resume_saved_draft)
        self.drafts_section.add_widget(self.btn_draft_edit)

        self.btn_draft_del = RoundedBtn(
            text="Del", font_size='9sp', bold=True, bg_color=(0.82, 0.24, 0.24, 1), radius=10,
            size_hint=(None, None), size=(44, 42), pos_hint={'x': 0.85, 'y': 0.18}
        )
        self.btn_draft_del.bind(on_press=self.delete_saved_draft)
        self.drafts_section.add_widget(self.btn_draft_del)
        self.root.add_widget(self.drafts_section)

        self.lbl_prof_status = Label(
            text="", font_size='11sp', color=(1.0, 0.78, 0.35, 1),
            pos_hint={'center_x': 0.5, 'y': 0.26}
        )
        self.root.add_widget(self.lbl_prof_status)
        self.add_widget(self.root)

    def _on_gmail_placeholder(self, *args):
        self.lbl_prof_status.text = "Biodata & Gmail login will be added here"

    def go_home(self, *args):
        self.manager.current = 'home'

    def _refresh_drafts(self):
        if os.path.exists(AUTOSAVE_DRAFT_FILE):
            try:
                with open(AUTOSAVE_DRAFT_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                frames = data.get("frames") or []
                has_content = bool(frames or data.get("bg_path") or data.get("char_ids"))
                if has_content:
                    thumb = ""
                    if frames and os.path.exists(frames[-1].get("path", "")):
                        thumb = frames[-1]["path"]
                    elif os.path.exists(data.get("bg_path", "")):
                        thumb = data["bg_path"]
                    if thumb:
                        self.draft_thumb.source = thumb
                        self.draft_thumb.reload()
                    self.lbl_draft_info.text = f"Draft ({len(frames)}f)"
                    self.btn_draft_edit.disabled = False
                    self.btn_draft_del.disabled = False
                    return
            except Exception:
                pass
        self.draft_thumb.source = ""
        self.lbl_draft_info.text = "No draft"
        self.btn_draft_edit.disabled = True
        self.btn_draft_del.disabled = True

    def on_enter(self):
        App.get_running_app().movie_mode = "portrait"
        apply_movie_orientation("portrait")
        self.lbl_prof_status.text = ""
        self._refresh_drafts()

    def resume_saved_draft(self, *args):
        if not os.path.exists(AUTOSAVE_DRAFT_FILE):
            return
        try:
            with open(AUTOSAVE_DRAFT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            studio = self.manager.get_screen('studio')
            studio.load_draft_data(data)
            self.manager.current = 'studio'
        except Exception as e:
            print("Draft load note:", e)

    def delete_saved_draft(self, *args):
        try:
            if os.path.exists(AUTOSAVE_DRAFT_FILE):
                os.remove(AUTOSAVE_DRAFT_FILE)
        except Exception:
            pass
        self._refresh_drafts()


class HomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)

        self.hero_preview = BoneRiggedActor(char_id="c03_ramu")
        self.hero_preview.scale_val = 1.65
        self.root.add_widget(self.hero_preview)

        self.lbl_story = Label(
            text="Click on the add button below\n\nto create your story",
            font_size='15sp',
            halign='center',
            valign='middle',
            color=(0.94, 0.95, 0.98, 1),
            size_hint=(0.90, 0.14),
            pos_hint={'center_x': 0.5, 'center_y': 0.33},
        )
        self.lbl_story.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        self.root.add_widget(self.lbl_story)

        nav_bg = FloatLayout(size_hint=(1, 0.11), pos_hint={'x': 0, 'y': 0})
        style_frosted_panel(nav_bg, fill_rgba=(0.11, 0.11, 0.14, 0.72), radius=14)
        nav_bg.add_widget(Label(text="Feed", font_size='13sp', color=(1, 0.6, 0, 1), bold=True, pos_hint={'center_x': 0.22, 'center_y': 0.5}))
        btn_profile = Button(
            text="Profile", font_size='13sp', color=(0.88, 0.88, 0.92, 1),
            background_normal='', background_color=(0, 0, 0, 0),
            size_hint=(0.30, 0.80), pos_hint={'center_x': 0.78, 'center_y': 0.5}
        )
        btn_profile.bind(on_press=self.open_profile_page)
        nav_bg.add_widget(btn_profile)
        self.root.add_widget(nav_bg)

        btn_plus = RoundedBtn(
            text="+", font_size='28sp', bold=True, bg_color=(1, 0.58, 0, 1), radius=29,
            size_hint=(None, None), size=(58, 58), pos_hint={'center_x': 0.5, 'y': 0.06}
        )
        btn_plus.bind(on_press=self.open_blank_studio)
        self.root.add_widget(btn_plus)
        self.root.bind(pos=self._center_hero_character, size=self._center_hero_character)
        self.add_widget(self.root)

    def _center_hero_character(self, *args):
        rw = float(self.root.width) if self.root.width and self.root.width > 10 else float(Window.width or 390)
        rh = float(self.root.height) if self.root.height and self.root.height > 10 else float(Window.height or 844)
        self.hero_preview.scale_val = 1.65
        self.hero_preview.pos_hint = {}
        self.hero_preview.x = self.root.x + (rw - self.hero_preview.width) * 0.5 - 44.0
        self.hero_preview.y = self.root.y + rh * 0.55 - self.hero_preview.height * 0.35
        self.hero_preview.layout_parts()

    def on_enter(self):
        App.get_running_app().movie_mode = "portrait"
        apply_movie_orientation("portrait")
        Clock.schedule_once(self._center_hero_character, 0.05)

    def open_profile_page(self, *args):
        try:
            if self.manager.has_screen('profile'):
                self.manager.current = 'profile'
        except Exception as e:
            print("Open profile note:", e)

    def open_blank_studio(self, *args):
        try:
            App.get_running_app().movie_mode = "portrait"
            apply_movie_orientation("portrait")
            studio = self.manager.get_screen('studio')
            studio.setup_blank_scene()
            self.manager.current = 'studio'
        except Exception as e:
            print("Open studio safe note:", e)


class CreateNewScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def on_enter(self):
        studio = self.manager.get_screen('studio')
        studio.setup_blank_scene()
        self.manager.current = 'studio'


class BgSelectScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected_bg_path = ""
        self.selected_bg_title = ""
        self.card_height = 120.0
        self.all_cards = []
        self.cards = {}
        self.root_layout = FloatLayout()
        attach_full_screen_root(self, self.root_layout)
        attach_blur_wallpaper_bg(self.root_layout, center_shadow=False)

        self.btn_back = RoundedBtn(text="<-", font_size='14sp', bg_color=(0.16, 0.16, 0.2, 1), radius=9,
                                   size_hint=(0.11, 0.055), pos_hint={'x': 0.03, 'y': 0.91})
        self.btn_back.bind(on_press=self.cancel_and_return_studio)
        self.root_layout.add_widget(self.btn_back)
        self.lbl_header = Label(text="Change Background (25+)", font_size='16sp', bold=True, pos_hint={'center_x': 0.52, 'y': 0.44})
        self.root_layout.add_widget(self.lbl_header)

        self.scroll = ScrollView(size_hint=(0.94, 0.65), pos_hint={'x': 0.03, 'y': 0.21})
        self.grid = GridLayout(cols=3, spacing=10, size_hint_y=None, padding=6)
        self.grid.bind(minimum_height=self.grid.setter('height'))
        self.scroll.bind(size=self._sync_nine_card_layout)
        self.scroll.add_widget(self.grid)
        self.root_layout.add_widget(self.scroll)

        self.lbl_status = Label(text='Select a background', font_size='13sp', bold=True,
                                color=(1.0, 0.72, 0.22, 1), pos_hint={'center_x': 0.34, 'y': -0.37})
        self.root_layout.add_widget(self.lbl_status)
        self.btn_next = RoundedBtn(text="Done", font_size='14sp', bold=True, bg_color=(1, 0.55, 0, 1), radius=10,
                                   size_hint=(0.24, 0.058), pos_hint={'x': 0.73, 'y': 0.095})
        self.btn_next.bind(on_press=self.apply_and_return_studio)
        self.root_layout.add_widget(self.btn_next)
        self.add_widget(self.root_layout)

    def cancel_and_return_studio(self, *args):
        self.manager.current = 'studio'

    def apply_and_return_studio(self, *args):
        studio = self.manager.get_screen('studio')
        if self.selected_bg_path:
            studio.change_stage_background(self.selected_bg_path)
        self.manager.current = 'studio'

    def _sync_nine_card_layout(self, *args):
        self.grid.cols = 3
        avail_h = float(self.scroll.height) - float(self.grid.padding[1] + self.grid.padding[3]) - 2.0 * float(self.grid.spacing[1])
        if avail_h > 30:
            new_h = max(48.0, avail_h / 3.0)
            if abs(new_h - self.card_height) > 0.5:
                self.card_height = new_h
                for card in self.all_cards:
                    card.height = self.card_height

    def on_enter(self):
        mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        apply_movie_orientation(mode)
        if mode == "landscape":
            self.btn_back.size_hint = (0.08, 0.085)
            self.btn_next.size_hint = (0.16, 0.09)
            self.btn_next.pos_hint = {'x': 0.81, 'y': 0.07}
        else:
            self.btn_back.size_hint = (0.11, 0.055)
            self.btn_next.size_hint = (0.24, 0.058)
            self.btn_next.pos_hint = {'x': 0.73, 'y': 0.095}
        self._sync_nine_card_layout()
        self.populate_backgrounds()
        Clock.schedule_once(self._sync_nine_card_layout, 0.05)

    def populate_backgrounds(self):
        self.grid.clear_widgets()
        self.cards.clear()
        self.all_cards.clear()
        self.grid.cols = 3

        import_box = BoxLayout(orientation='vertical', padding=5, spacing=4, size_hint_y=None, height=self.card_height)
        style_focus_shadow_card(import_box, fill_rgba=(0.12, 0.12, 0.16, 0.28), selected=False, radius=16)
        btn_import_card = RoundedBtn(text="+\nImport BG", font_size='10sp', bold=True,
                                     bg_color=(1, 0.72, 0.05, 1), color=(0.1, 0.1, 0.1, 1), radius=9)
        btn_import_card.bind(on_press=self.import_custom_bg)
        import_box.add_widget(btn_import_card)
        self.grid.add_widget(import_box)
        self.all_cards.append(import_box)

        bg_names = {
            "bg_01_village": "Gaon Subah", "bg_02_sunset": "Nadi Sham", "bg_03_jungle": "Jungle Jharna",
            "bg_04_desert": "Registan", "bg_05_space": "Antariksh", "bg_06_ocean": "Samundar",
            "bg_07_school": "School Class", "bg_08_hospital": "Hospital", "bg_09_police": "Police Thana",
            "bg_10_railway": "Railway Station", "bg_11_mountain": "Pahad Choti", "bg_12_rain": "Barish Gali",
            "bg_13_diwali": "Diwali Raat", "bg_14_castle": "Bhootiya Mahal", "bg_15_farm": "Khet Khaliyan",
            "bg_16_kitchen": "Rasoi Ghar", "bg_17_bedroom": "Bedroom", "bg_18_temple": "Mandir Aangan",
            "bg_19_stadium": "Cricket Ground", "bg_20_mela": "Mela Park", "bg_21_camp": "Jungle Camp",
            "bg_22_bus": "Bus Adda", "bg_23_garden": "City Garden", "bg_24_candy": "Candy World",
            "bg_25_lab": "Sci-Fi Lab"
        }
        for fpath in sorted(glob.glob("assets/bg_*.png") + glob.glob("assets/custom_bg_*.*")):
            base = os.path.splitext(os.path.basename(fpath))[0]
            label_title = bg_names.get(base, "My Custom BG")
            card = BoxLayout(orientation='vertical', padding=5, spacing=3, size_hint_y=None, height=self.card_height)
            is_sel = (fpath == self.selected_bg_path)
            style_focus_shadow_card(
                card,
                fill_rgba=(0.18, 0.13, 0.08, 0.34) if is_sel else (0.08, 0.08, 0.12, 0.22),
                selected=is_sel,
                radius=16,
            )
            btn_img = Button(background_normal=fpath, background_down=fpath)
            btn_img.bind(on_press=lambda inst, p=fpath, t=label_title: self.select_bg(p, t))
            card.add_widget(btn_img)
            lbl_text = f"✓ {label_title}" if is_sel else label_title
            lbl = Label(
                text=lbl_text,
                size_hint_y=0.25,
                font_size='10sp',
                bold=True,
                color=(1.0, 0.78, 0.28, 1) if is_sel else (0.96, 0.97, 1.0, 1),
                shorten=True,
                shorten_from='right',
            )
            card.add_widget(lbl)
            self.grid.add_widget(card)
            self.cards[fpath] = card
            self.all_cards.append(card)

    def select_bg(self, path, title):
        self.selected_bg_path = path
        self.selected_bg_title = title
        self.lbl_status.text = f"Selected: {title}"
        self.populate_backgrounds()
        self._sync_nine_card_layout()

    def import_custom_bg(self, *args):
        file_path = pick_file_safe(title="Apna Background Chunein", filetypes=[("Images", "*.png *.jpg *.jpeg *.webp")])
        if file_path and os.path.exists(file_path):
            ext = os.path.splitext(file_path)[1]
            os.makedirs("assets", exist_ok=True)
            dest = f"assets/custom_bg_{int(time.time())}{ext}"
            shutil.copy(file_path, dest)
            self.selected_bg_path = dest
            self.selected_bg_title = "Custom BG"
            self.lbl_status.text = "Selected: Custom BG"
            self.populate_backgrounds()
            self._sync_nine_card_layout()


class CharSelectScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected_chars = []
        self.card_h = 120.0
        self.all_cards = []
        self.char_cards = {}
        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)

        self.btn_back = RoundedBtn(text="<-", font_size='14sp', bg_color=(0.16, 0.16, 0.2, 1), radius=9,
                                   size_hint=(0.11, 0.055), pos_hint={'x': 0.03, 'y': 0.91})
        self.btn_back.bind(on_press=self.cancel_and_return_studio)
        self.root.add_widget(self.btn_back)
        self.lbl_title = Label(text="Select Upto 10 Characters (38)", font_size='16sp', bold=True, pos_hint={'center_x': 0.46, 'y': 0.44})
        self.root.add_widget(self.lbl_title)
        self.btn_pro = RoundedBtn(text="38 Pro", font_size='11sp', bold=True, bg_color=(1, 0.58, 0.05, 1), radius=10,
                                  size_hint=(0.16, 0.055), pos_hint={'x': 0.81, 'y': 0.91})
        self.root.add_widget(self.btn_pro)
        self.scroll = ScrollView(size_hint=(0.94, 0.65), pos_hint={'x': 0.03, 'y': 0.21})
        self.grid = GridLayout(cols=3, spacing=10, size_hint_y=None, padding=6)
        self.grid.bind(minimum_height=self.grid.setter('height'))
        self.scroll.bind(size=self._sync_nine_card_layout)
        self.scroll.add_widget(self.grid)
        self.root.add_widget(self.scroll)
        self.lbl_count = Label(text="Selected: 0 characters", font_size='13sp', bold=True,
                               color=(1.0, 0.72, 0.22, 1), pos_hint={'x': -0.25, 'y': -0.37})
        self.root.add_widget(self.lbl_count)
        self.btn_next = RoundedBtn(text="Done", font_size='14sp', bold=True, bg_color=(1, 0.55, 0, 1), radius=10,
                                   size_hint=(0.24, 0.058), pos_hint={'x': 0.73, 'y': 0.095})
        self.btn_next.bind(on_press=self.apply_and_return_studio)
        self.root.add_widget(self.btn_next)
        self.add_widget(self.root)

    def _sync_nine_card_layout(self, *args):
        self.grid.cols = 3
        avail_h = float(self.scroll.height) - float(self.grid.padding[1] + self.grid.padding[3]) - 2.0 * float(self.grid.spacing[1])
        if avail_h > 30:
            new_h = max(48.0, avail_h / 3.0)
            if abs(new_h - self.card_h) > 0.5:
                self.card_h = new_h
                for card in self.all_cards:
                    card.height = self.card_h

    def on_enter(self):
        studio = self.manager.get_screen('studio')
        self.selected_chars = [a.char_id for a in studio.actors]
        self.lbl_count.text = f"Selected: {len(self.selected_chars)} characters"

        mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        apply_movie_orientation(mode)
        if mode == "landscape":
            self.btn_back.size_hint = (0.08, 0.085)
            self.btn_next.size_hint = (0.16, 0.09)
            self.btn_next.pos_hint = {'x': 0.81, 'y': 0.07}
        else:
            self.btn_back.size_hint = (0.11, 0.055)
            self.btn_pro.size_hint = (0.16, 0.055)
            self.btn_pro.pos_hint = {'x': 0.81, 'y': 0.91}
            self.lbl_count.pos_hint = {'x': -0.22, 'y': -0.37}
            self.btn_next.size_hint = (0.24, 0.058)
            self.btn_next.pos_hint = {'x': 0.73, 'y': 0.095}
        self._sync_nine_card_layout()
        self.build_character_grid()
        Clock.schedule_once(self._sync_nine_card_layout, 0.05)

    def build_character_grid(self):
        self.grid.clear_widgets()
        self.char_cards.clear()
        self.all_cards.clear()
        self.grid.cols = 3
        create_box = BoxLayout(orientation='vertical', padding=5, spacing=4, size_hint_y=None, height=self.card_h)
        style_focus_shadow_card(create_box, fill_rgba=(0.12, 0.12, 0.16, 0.28), selected=False, radius=16)
        btn_create = RoundedBtn(text="+\nCreate\nCharacter", font_size='10sp', bold=True, bg_color=(0.18, 0.18, 0.22, 1), radius=9)
        btn_create.bind(on_press=self.import_custom_character)
        create_box.add_widget(btn_create)
        self.grid.add_widget(create_box)
        self.all_cards.append(create_box)

        for img_path in sorted(glob.glob("assets/c*_happy.png") + glob.glob("assets/custom_char_*_happy.png")):
            cid = os.path.basename(img_path).replace("_happy.png", "")
            cname = CHAR_DISPLAY_NAMES.get(cid, cid.replace("custom_char_", "My Char "))
            card = BoxLayout(orientation='vertical', padding=5, spacing=3, size_hint_y=None, height=self.card_h)
            is_sel = (cid in self.selected_chars)
            style_focus_shadow_card(
                card,
                fill_rgba=(0.18, 0.13, 0.08, 0.34) if is_sel else (0.08, 0.08, 0.12, 0.22),
                selected=is_sel,
                radius=16,
            )
            btn_char = Button(background_normal=img_path, background_down=img_path)
            btn_char.bind(on_press=lambda inst, c=cid: self.toggle_char(c))
            card.add_widget(btn_char)
            lbl_text = f"✓ {cname}" if is_sel else cname
            lbl = Label(
                text=lbl_text,
                size_hint_y=0.25,
                font_size='10sp',
                bold=True,
                color=(1.0, 0.78, 0.28, 1) if is_sel else (0.96, 0.97, 1.0, 1),
                shorten=True,
                shorten_from='right',
            )
            card.add_widget(lbl)
            self.grid.add_widget(card)
            self.char_cards[cid] = card
            self.all_cards.append(card)

    def toggle_char(self, cid):
        if cid in self.selected_chars:
            self.selected_chars.remove(cid)
        else:
            if len(self.selected_chars) < 10:
                self.selected_chars.append(cid)
            else:
                self.lbl_count.text = "Max 10 characters allowed!"
                return
        self.lbl_count.text = f"Selected: {len(self.selected_chars)} characters"
        self.build_character_grid()
        self._sync_nine_card_layout()

    def import_custom_character(self, *args):
        file_path = pick_file_safe(title="Apna Cartoon PNG Chunein", filetypes=[("PNG Image", "*.png *.jpg *.jpeg")])
        if file_path and os.path.exists(file_path):
            cid = f"custom_char_{int(time.time())}"
            os.makedirs("assets", exist_ok=True)
            for suffix in EXPRESSIONS_20:
                shutil.copy(file_path, f"assets/{cid}_{suffix}.png")
            if len(self.selected_chars) < 10:
                self.selected_chars.append(cid)
            self.lbl_count.text = f"Selected: {len(self.selected_chars)} characters"
            self.build_character_grid()
            self._sync_nine_card_layout()

    def cancel_and_return_studio(self, *args):
        self.manager.current = 'studio'

    def apply_and_return_studio(self, *args):
        studio = self.manager.get_screen('studio')
        studio.update_stage_characters(self.selected_chars)
        self.manager.current = 'studio'


class StudioScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.actors = []
        self.scene_props = []
        self.layer_items = []
        self.active_actor = None
        self.frames = []
        self.selected_frame_idx = -1
        self.undo_history = []
        self.redo_history = []
        self._is_restoring_undo = False
        self._is_exporting_now = False
        self.is_recording = False
        self.audio_chunks = []
        self.current_volume = 0.0
        self.music_on = True
        self.sample_rate = 44100
        self.last_voice_path = ""
        self.dialogue_timeline = []
        self._rec_start_clock = 0.0
        self._scene_start_clock = time.time()
        self.current_bg_path = ""
        self.current_bg_name = ""
        self.active_vfx = "None (Clear)"
        self.vfx_particles = []
        self.timeline_mode = "normal"
        self._js_buttons_hidden = False
        self._last_js_zone_tap = 0.0
        self._hidden_during_play = []

        self.is_playing_smooth = False
        self._play_pair_idx = 0
        self._play_end_idx = 0
        self._play_sub_step = 0
        self._play_total_sub_steps = 16

        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)

        self.stage = ClippedStage(size_hint=(1, 1), pos_hint={'x': 0, 'y': 0})
        self.stage.bind(on_touch_down=self._on_stage_touch_down, on_touch_move=self._on_stage_touch_move, on_touch_up=self._on_stage_touch_up)
        self.root.add_widget(self.stage)

        self.speech_bubble = Label(
            text="", font_size='12sp', bold=True, color=(1, 1, 1, 1),
            size_hint=(0.88, 0.14), pos_hint={'center_x': 0.5, 'y': 0.80}
        )
        self.stage.add_widget(self.speech_bubble)

        self.vfx_layer = ClippedStage(size_hint=(1, 1), pos_hint={'x': 0, 'y': 0})
        self.root.add_widget(self.vfx_layer)
        Clock.schedule_interval(self._animate_screen_vfx, 0.08)

        self.border_masks = FloatLayout(size_hint=(1, 1), pos_hint={'x': 0, 'y': 0})
        self.border_masks.bind(pos=self._redraw_border_masks, size=self._redraw_border_masks)
        self.root.add_widget(self.border_masks)
        Window.bind(size=self._on_window_resized_sync)

        self.lbl_edit_header = Label(text="Edit Character", font_size='14sp', bold=True,
                                     color=(1.0, 0.76, 0.25, 1), pos_hint={'center_x': 0.5, 'y': 0.455}, opacity=0)
        self.root.add_widget(self.lbl_edit_header)

        self.top_quick_bar = BoxLayout(orientation='horizontal', spacing=6, size_hint=(None, None), size=(48, 42), pos_hint={'x': 0.015, 'top': 0.992})
        btn_back = RoundedBtn(text="<-", font_size='13sp', bold=True, bg_color=(0.16, 0.16, 0.20, 0.88), radius=10, size_hint=(None, None), size=(48, 40))
        btn_back.bind(on_press=self.go_back_to_home)
        self.top_quick_bar.add_widget(btn_back)
        self.root.add_widget(self.top_quick_bar)

        self.btn_export = RoundedBtn(text="Export", font_size='11sp', bold=True, bg_color=(1, 0.58, 0, 0.95), radius=10,
                                     size_hint=(None, None), size=(68, 40), pos_hint={'right': 0.985, 'top': 0.988})
        self.btn_export.bind(on_press=self.toggle_export_mode_popup)
        self.root.add_widget(self.btn_export)

        self.left_rail = BoxLayout(orientation='vertical', spacing=5, size_hint=(None, None), size=(48, 240), pos_hint={'x': 0.015, 'top': 0.932})
        self.btn_ratio_toggle = RoundedBtn(
            text="9:16", font_size='8sp', bold=True, bg_color=(0.22, 0.62, 0.42, 0.92),
            radius=8, size_hint=(None, None), size=(30, 42)
        )
        self.btn_ratio_toggle.bind(on_press=self.toggle_aspect_ratio)

        self.ur_stack = BoxLayout(orientation='vertical', spacing=4, size_hint_y=None, height=84)
        btn_undo = RoundedBtn(text="Undo", font_size='9sp', bold=True, bg_color=(0.16, 0.16, 0.20, 0.85), radius=10, size_hint_y=None, height=40)
        btn_undo.bind(on_press=self.undo_last_action)
        btn_redo = RoundedBtn(text="Redo", font_size='9sp', bold=True, bg_color=(0.16, 0.16, 0.20, 0.85), radius=10, size_hint_y=None, height=40)
        btn_redo.bind(on_press=self.redo_last_action)
        self.ur_stack.add_widget(btn_undo)
        self.ur_stack.add_widget(btn_redo)

        self.btn_layers = RoundedBtn(text="Layers", font_size='8sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.85), radius=12, size_hint_y=None, height=42)
        self.btn_layers.bind(on_press=self.toggle_bottom_layers_panel)
        btn_add_item = RoundedBtn(text="+ Add", font_size='8sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.85), radius=12, size_hint_y=None, height=42)
        btn_add_item.bind(on_press=self.toggle_add_item_popup)
        for w in [self.btn_ratio_toggle, self.ur_stack, self.btn_layers, btn_add_item]:
            self.left_rail.add_widget(w)
        self.root.add_widget(self.left_rail)

        self.right_rail = BoxLayout(orientation='vertical', spacing=5, size_hint=(None, None), size=(52, 285), pos_hint={'right': 0.985, 'y': 0.35})
        btn_bg_side = RoundedBtn(text="BG", font_size='9sp', bold=True, bg_color=(0.20, 0.48, 0.80, 0.88), radius=12, size_hint_y=None, height=40)
        btn_bg_side.bind(on_press=lambda x: self.go_screen('bg_select'))
        btn_char_side = RoundedBtn(text="Char", font_size='9sp', bold=True, bg_color=(0.85, 0.42, 0.12, 0.88), radius=12, size_hint_y=None, height=40)
        btn_char_side.bind(on_press=lambda x: self.go_screen('char_select'))
        self.btn_voice = RoundedBtn(text="Voice:\nLadka", font_size='8sp', bold=True, bg_color=(0.2, 0.5, 0.85, 0.88), radius=12, size_hint_y=None, height=46)
        self.btn_voice.bind(on_press=self.cycle_voice_profile)
        self.btn_mic = RoundedBtn(text="Mic\nHold", font_size='8sp', bold=True, bg_color=(0.85, 0.25, 0.25, 0.88), radius=12, size_hint_y=None, height=46)
        self.btn_mic.bind(on_press=self._on_mic_btn_down, on_release=self._on_mic_btn_up)
        self.btn_play = RoundedBtn(text="Play", font_size='9sp', bold=True, bg_color=(0.16, 0.16, 0.19, 0.88), radius=12, size_hint_y=None, height=42)
        self.btn_play.bind(on_press=self.start_preview)
        btn_add_f = RoundedBtn(text="+Frame", font_size='8sp', bold=True, bg_color=(0.18, 0.65, 0.35, 0.88), radius=12, size_hint_y=None, height=42)
        btn_add_f.bind(on_press=self.capture_frame)
        for w in [btn_bg_side, btn_char_side, self.btn_voice, self.btn_mic, self.btn_play, btn_add_f]:
            self.right_rail.add_widget(w)
        self.root.add_widget(self.right_rail)

        self.zoom_line = VerticalZoomLine(on_scale_change=self._on_zoom_line_change, pos=(-999, -999), opacity=0)
        self.root.add_widget(self.zoom_line)

        self.dialogue_box = BoxLayout(orientation='horizontal', spacing=4, size_hint=(0.68, 0.055), pos_hint={'x': 0.16, 'y': -2})
        self.dialogue_input = TextInput(hint_text="Dialogue likhein...", multiline=False, font_size='11sp')
        btn_ok_txt = RoundedBtn(text="Set", font_size='11sp', bold=True, bg_color=(0.2, 0.65, 0.35, 1), radius=8, size_hint_x=0.25)
        btn_ok_txt.bind(on_press=self.apply_dialogue)
        self.dialogue_box.add_widget(self.dialogue_input)
        self.dialogue_box.add_widget(btn_ok_txt)
        self.root.add_widget(self.dialogue_box)

        self.timeline_panel = FloatLayout(size_hint=(1, 0.26), pos_hint={'x': 0, 'y': 0})
        style_frosted_panel(self.timeline_panel, fill_rgba=(0.06, 0.06, 0.08, 0.38), radius=12)
        self.timeline_panel.bind(on_touch_down=self._on_timeline_panel_touch_down)

        self.frame_scroll = ScrollView(size_hint=(0.94, 0.56), pos_hint={'x': 0.03, 'y': 0.38})
        self.frame_strip = BoxLayout(orientation='horizontal', spacing=8, size_hint_x=None, padding=4)
        self.frame_strip.bind(minimum_width=self.frame_strip.setter('width'))
        self.frame_scroll.add_widget(self.frame_strip)
        self.timeline_panel.add_widget(self.frame_scroll)

        self.js_bar = BoxLayout(orientation='horizontal', spacing=10, size_hint=(0.86, 0.24), pos_hint={'center_x': 0.5, 'y': 0.06})
        self.btn_join = RoundedBtn(text="Join", font_size='10sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.88), radius=10)
        self.btn_join.bind(on_press=self.arm_join_mode)
        self.btn_split = RoundedBtn(text="Split", font_size='10sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.88), radius=10)
        self.btn_split.bind(on_press=self.arm_split_mode)
        self.btn_between_fx = RoundedBtn(text="Frame+FX", font_size='9sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.88), radius=10)
        self.btn_between_fx.bind(on_press=self.toggle_between_fx_popup)
        self.js_bar.add_widget(self.btn_join)
        self.js_bar.add_widget(self.btn_split)
        self.js_bar.add_widget(self.btn_between_fx)
        self.timeline_panel.add_widget(self.js_bar)
        self.root.add_widget(self.timeline_panel)

        self.between_fx_popup = FloatLayout(size_hint=(0.82, 0.38), pos_hint={'center_x': 0.5, 'y': -2})
        style_focus_shadow_card(self.between_fx_popup, fill_rgba=(0.10, 0.10, 0.13, 0.92), selected=True, radius=12)
        self.between_fx_popup.add_widget(Label(text="Frame + Frame Effect", font_size='12sp', bold=True,
                                               color=(0.88, 0.62, 1, 1), pos_hint={'center_x': 0.36, 'y': 0.41}))
        btn_bfx_close = RoundedBtn(text="X", font_size='10sp', bold=True, bg_color=(0.85, 0.25, 0.25, 1),
                                   radius=8, size_hint=(0.12, 0.14), pos_hint={'x': 0.85, 'y': 0.82})
        btn_bfx_close.bind(on_press=self.hide_between_fx_popup)
        self.between_fx_popup.add_widget(btn_bfx_close)
        bfx_grid = GridLayout(cols=3, spacing=6, padding=8, size_hint=(1, 0.76), pos_hint={'x': 0, 'y': 0.03})
        for fx_name in FRAME_BETWEEN_EFFECTS:
            fb = RoundedBtn(text=fx_name, font_size='10sp', bold=True, bg_color=(0.20, 0.18, 0.28, 1), radius=8)
            fb.bind(on_press=lambda inst, fn=fx_name: self.apply_between_frame_fx(fn))
            bfx_grid.add_widget(fb)
        self.between_fx_popup.add_widget(bfx_grid)
        self.root.add_widget(self.between_fx_popup)

        self.bottom_layers_panel = FloatLayout(size_hint=(1, 0.28), pos_hint={'x': 0, 'y': -2})
        style_frosted_panel(self.bottom_layers_panel, fill_rgba=(0.06, 0.06, 0.09, 0.45), radius=12)

        self.layers_scroll = ScrollView(size_hint=(0.94, 0.88), pos_hint={'x': 0.03, 'y': 0.06})
        self.layers_strip = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=[2, 4])
        self.layers_strip.bind(minimum_height=self.layers_strip.setter('height'))
        self.layers_scroll.add_widget(self.layers_strip)
        self.bottom_layers_panel.add_widget(self.layers_scroll)
        self.root.add_widget(self.bottom_layers_panel)

        self.edit_panel = FloatLayout(size_hint=(1, 0.24), pos_hint={'x': 0, 'y': -2})
        style_focus_shadow_card(self.edit_panel, fill_rgba=(0.08, 0.08, 0.11, 0.82), selected=False, radius=12)

        edit_tools = BoxLayout(orientation='horizontal', spacing=4, size_hint=(0.72, 0.50), pos_hint={'x': 0.02, 'y': 0.25})
        btn_del = RoundedBtn(text="Delete", font_size='9sp', bg_color=(0.15, 0.15, 0.18, 1), radius=8)
        btn_del.bind(on_press=self.delete_selected_actor)
        btn_act = RoundedBtn(text="Actions", font_size='9sp', bold=True, bg_color=(0.25, 0.45, 0.85, 1), radius=8)
        btn_act.bind(on_press=lambda x: self.open_library_browser("actions"))
        btn_scl = RoundedBtn(text="Scale", font_size='9sp', bg_color=(0.15, 0.15, 0.18, 1), radius=8)
        btn_scl.bind(on_press=self.toggle_zoom_line)
        btn_exp = RoundedBtn(text="Mood", font_size='9sp', bold=True, bg_color=(0.55, 0.3, 0.75, 1), radius=8)
        btn_exp.bind(on_press=lambda x: self.open_library_browser("expressions"))
        btn_rot = RoundedBtn(text="Rotate", font_size='9sp', bold=True, bg_color=(0.15, 0.15, 0.18, 1), radius=8)
        btn_rot.bind(on_press=self.rotate_selected_actor)
        for b in [btn_del, btn_act, btn_scl, btn_exp, btn_rot]:
            edit_tools.add_widget(b)
        self.edit_panel.add_widget(edit_tools)

        btn_done = RoundedBtn(text="Done", font_size='12sp', bold=True, bg_color=(1, 0.58, 0, 1), radius=10,
                              size_hint=(0.20, 0.48), pos_hint={'x': 0.77, 'y': 0.26})
        btn_done.bind(on_press=self.exit_edit_mode)
        self.edit_panel.add_widget(btn_done)
        self.root.add_widget(self.edit_panel)

        self.add_item_popup = FloatLayout(size_hint=(0.76, 0.60), pos_hint={'center_x': 0.5, 'y': -2})
        style_focus_shadow_card(self.add_item_popup, fill_rgba=(0.11, 0.11, 0.14, 0.92), selected=True, radius=12)

        pop_grid = GridLayout(cols=3, spacing=8, padding=10, size_hint=(1, 0.84), pos_hint={'x': 0, 'y': 0.14})
        menu_items = [
            ("Add Char", lambda x: self.go_screen('char_select')),
            ("Background", lambda x: self.go_screen('bg_select')),
            ("Vehicles", lambda x: self.open_library_browser("vehicles")),
            ("Add Image", self.menu_import_image),
            ("Memes/SFX", lambda x: self.open_library_browser("memes")),
            ("Add Text", self.menu_add_text),
            ("Actions", lambda x: self.open_library_browser("actions")),
            ("VFX", lambda x: self.open_library_browser("vfx")),
            ("Stickers", lambda x: self.open_library_browser("stickers")),
            ("All Action", lambda x: self.open_library_browser("actions_all")),
        ]
        for mtitle, mfunc in menu_items:
            mb = RoundedBtn(text=mtitle, font_size='10sp', bold=True, bg_color=(0.17, 0.17, 0.20, 1), radius=8)
            mb.bind(on_press=mfunc)
            pop_grid.add_widget(mb)

        btn_close_pop = RoundedBtn(text="Close", font_size='10sp', bold=True, bg_color=(1, 0.55, 0, 1), radius=8,
                                   size_hint=(0.30, 0.09), pos_hint={'center_x': 0.5, 'y': 0.02})
        btn_close_pop.bind(on_press=self.toggle_add_item_popup)
        self.add_item_popup.add_widget(pop_grid)
        self.add_item_popup.add_widget(btn_close_pop)
        self.root.add_widget(self.add_item_popup)

        self.export_mode_popup = FloatLayout(size_hint=(0.66, 0.20), pos_hint={'center_x': 0.5, 'y': -2})
        style_focus_shadow_card(self.export_mode_popup, fill_rgba=(0.09, 0.09, 0.13, 0.96), selected=True, radius=10)
        self.export_mode_popup.add_widget(Label(
            text="Select Export Mode",
            font_size='11sp', bold=True, color=(1.0, 0.76, 0.25, 1),
            pos_hint={'center_x': 0.5, 'y': 0.76}
        ))
        btn_normal_exp = RoundedBtn(
            text="Normal Render", font_size='10sp', bold=True,
            bg_color=(0.18, 0.45, 0.78, 1), radius=8,
            size_hint=(0.43, 0.46), pos_hint={'x': 0.05, 'y': 0.14}
        )
        btn_normal_exp.bind(on_press=lambda x: self.run_clean_export(movie_mode=False))
        btn_movie_exp = RoundedBtn(
            text="Movie Mode", font_size='10sp', bold=True,
            bg_color=(1.0, 0.58, 0.05, 1), radius=8,
            size_hint=(0.43, 0.46), pos_hint={'x': 0.52, 'y': 0.14}
        )
        btn_movie_exp.bind(on_press=lambda x: self.run_clean_export(movie_mode=True))
        self.export_mode_popup.add_widget(btn_normal_exp)
        self.export_mode_popup.add_widget(btn_movie_exp)
        self.root.add_widget(self.export_mode_popup)

        self.lib_popup = FloatLayout(size_hint=(0.80, 0.68), pos_hint={'center_x': 0.5, 'y': -2})
        style_focus_shadow_card(self.lib_popup, fill_rgba=(0.09, 0.09, 0.12, 0.94), selected=True, radius=12)

        self.lib_title = Label(text="Library", font_size='14sp', bold=True, pos_hint={'center_x': 0.35, 'y': 0.44})
        self.lib_popup.add_widget(self.lib_title)

        self.btn_lib_import = RoundedBtn(text="+ Import", font_size='10sp', bold=True, bg_color=(0.2, 0.65, 0.35, 1),
                                         radius=8, size_hint=(0.24, 0.07), pos_hint={'x': 0.56, 'y': 0.905})
        self.btn_lib_import.bind(on_press=self.import_into_current_library)
        self.lib_popup.add_widget(self.btn_lib_import)

        btn_lib_close = RoundedBtn(text="X", font_size='11sp', bold=True, bg_color=(0.85, 0.25, 0.25, 1),
                                   radius=8, size_hint=(0.11, 0.07), pos_hint={'x': 0.85, 'y': 0.905})
        btn_lib_close.bind(on_press=self.close_library_browser)
        self.lib_popup.add_widget(btn_lib_close)

        self.lib_scroll = ScrollView(size_hint=(0.94, 0.84), pos_hint={'x': 0.03, 'y': 0.03})
        self.lib_grid = GridLayout(cols=4, spacing=8, size_hint_y=None, padding=4)
        self.lib_grid.bind(minimum_height=self.lib_grid.setter('height'))
        self.lib_scroll.add_widget(self.lib_grid)
        self.lib_popup.add_widget(self.lib_scroll)
        self.root.add_widget(self.lib_popup)

        self.current_lib_cat = "stickers"
        self.add_widget(self.root)
        Clock.schedule_once(self._redraw_border_masks, 0.05)

    def _ensure_studio_ui_visible(self):
        if self.is_playing_smooth or self._is_exporting_now:
            return
        for w in (self.top_quick_bar, self.btn_export, self.left_rail, self.right_rail):
            if w is not None:
                w.opacity = 1
                w.disabled = False
        for child in list(self.right_rail.children):
            child.opacity = 1
            child.disabled = False
        if self.bottom_layers_panel.pos_hint['y'] < 0:
            self.timeline_panel.pos_hint = {'x': 0, 'y': 0}
            self.timeline_panel.opacity = 1
            self.timeline_panel.disabled = False

    def on_enter(self):
        self._ensure_studio_ui_visible()

    def _set_js_buttons_visibility(self, hidden):
        self._js_buttons_hidden = bool(hidden)
        for b in (self.btn_join, self.btn_split, self.btn_between_fx):
            b.opacity = 0.0 if self._js_buttons_hidden else 1.0
            b.disabled = self._js_buttons_hidden

    def _on_timeline_panel_touch_down(self, instance, touch):
        in_lower_zone = touch.y <= (self.timeline_panel.y + self.timeline_panel.height * 0.45)
        if not in_lower_zone:
            return False
        now = time.time()
        dt_tap = now - self._last_js_zone_tap
        self._last_js_zone_tap = now
        if getattr(touch, "is_double_tap", False) or (0.0 < dt_tap <= 0.36):
            self._set_js_buttons_visibility(not self._js_buttons_hidden)
            return True
        return False

    def _get_all_ui_chrome_widgets(self):
        widgets = [
            ch for ch in self.root.children
            if ch is not self.stage
        ] + [
            self.top_quick_bar,
            self.btn_export,
            self.left_rail,
            self.right_rail,
            self.btn_mic,
            self.timeline_panel,
            self.bottom_layers_panel,
            self.edit_panel,
            self.zoom_line,
            self.dialogue_box,
            self.border_masks,
            self.vfx_layer,
            self.lbl_edit_header,
        ]
        for a in self.actors:
            for attr in ("mic_btn", "mic_icon", "edit_handles", "handle_box"):
                w = getattr(a, attr, None)
                if w is not None:
                    widgets.append(w)
        return widgets

    def _hide_all_controls_for_playback(self):
        self._hidden_during_play = []
        keep_widgets = {self.btn_play, self.right_rail, self.root}
        for w in self._get_all_ui_chrome_widgets():
            if w is None or w in keep_widgets:
                continue
            self._hidden_during_play.append((w, w.opacity, w.disabled))
            w.opacity = 0
            w.disabled = True
        for child in list(self.right_rail.children):
            if child is not self.btn_play:
                self._hidden_during_play.append((child, child.opacity, child.disabled))
                child.opacity = 0
                child.disabled = True

    def _restore_controls_after_playback(self):
        for w, prev_op, prev_dis in (self._hidden_during_play or []):
            try:
                w.opacity = prev_op
                w.disabled = prev_dis
            except Exception:
                pass
        self._hidden_during_play = []
        if self._js_buttons_hidden:
            self._set_js_buttons_visibility(True)

    def _apply_directional_tilt_mirror(self, actor, dx):
        if actor is None or abs(dx) < 0.5:
            return
        going_left = dx < 0
        target_angle = 7.0 if going_left else -7.0
        try:
            if hasattr(actor, "angle"):
                actor.angle = target_angle
            elif hasattr(actor, "rotation"):
                actor.rotation = target_angle
        except Exception:
            pass

    def _on_stage_touch_down(self, instance, touch):
        if self.bottom_layers_panel.pos_hint['y'] >= 0 and self.bottom_layers_panel.opacity > 0:
            self.hide_bottom_layers_panel()
        if not self.stage.collide_point(*touch.pos):
            return False
        self._push_undo_state()
        for a in reversed(self.actors):
            if a.collide_point(*touch.pos):
                touch.ud['touched_actor'] = a
                touch.ud['was_editing'] = bool(a.edit_mode)
                touch.ud['down_pos'] = tuple(touch.pos)
                touch.ud['last_x'] = float(touch.x)
                return False
        if self.edit_panel.pos_hint['y'] >= 0 and self.edit_panel.opacity > 0:
            self.exit_edit_mode()
        return False

    def _on_stage_touch_move(self, instance, touch):
        actor = touch.ud.get('touched_actor')
        if actor is not None:
            last_x = touch.ud.get('last_x', touch.x)
            dx = float(touch.x) - float(last_x)
            touch.ud['last_x'] = float(touch.x)
            self._apply_directional_tilt_mirror(actor, dx)
        return False

    def _on_stage_touch_up(self, instance, touch):
        actor = touch.ud.get('touched_actor')
        if actor is not None:
            dx = abs(touch.x - touch.ud.get('down_pos', (0, 0))[0])
            dy = abs(touch.y - touch.ud.get('down_pos', (0, 0))[1])
            if dx < 10 and dy < 10 and touch.ud.get('was_editing'):
                Clock.schedule_once(lambda dt: self.exit_edit_mode(), 0.02)
            self._schedule_autosave_draft()
        return False

    def _get_open_ui_overlay(self):
        if self.lib_popup.pos_hint['y'] > 0:
            return "lib_popup"
        if self.add_item_popup.pos_hint['y'] > 0:
            return "add_item_popup"
        if self.between_fx_popup.pos_hint['y'] > 0:
            return "between_fx_popup"
        if self.export_mode_popup.pos_hint['y'] > 0:
            return "export_mode_popup"
        if self.bottom_layers_panel.pos_hint['y'] >= 0 and self.bottom_layers_panel.opacity > 0:
            return "bottom_layers_panel"
        if self.edit_panel.pos_hint['y'] >= 0 and self.edit_panel.opacity > 0:
            return "edit_panel"
        return ""

    def _close_ui_overlay(self, name):
        if name == "lib_popup":
            self.close_library_browser()
        elif name == "add_item_popup":
            self.add_item_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        elif name == "between_fx_popup":
            self.hide_between_fx_popup()
        elif name == "export_mode_popup":
            self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        elif name == "bottom_layers_panel":
            self.hide_bottom_layers_panel()
        elif name == "edit_panel":
            self.exit_edit_mode()

    def _reopen_ui_overlay(self, name):
        self._hide_all_popups()
        self._hide_all_bottom_panels()
        if name == "add_item_popup":
            self.add_item_popup.pos_hint = {'center_x': 0.5, 'y': 0.32}
        elif name == "lib_popup":
            self.open_library_browser(self.current_lib_cat)
        elif name == "between_fx_popup":
            self.between_fx_popup.pos_hint = {'center_x': 0.5, 'y': 0.35}
        elif name == "export_mode_popup":
            self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': 0.42}
        elif name == "bottom_layers_panel":
            self.toggle_bottom_layers_panel()
        elif name == "edit_panel" and self.active_actor:
            self.select_actor(self.active_actor, enter_edit=True)

    def _capture_full_state_snapshot(self):
        return {
            "bg_path": self.current_bg_path,
            "bg_name": self.current_bg_name,
            "char_ids": [a.char_id for a in self.actors],
            "poses": self._collect_all_poses(),
            "dialogue_text": getattr(self, "speech_bubble", None).text if getattr(self, "speech_bubble", None) else "",
            "frames": copy.deepcopy(self.frames),
            "dialogue_timeline": copy.deepcopy(self.dialogue_timeline),
        }

    def _push_undo_state(self):
        if self._is_restoring_undo:
            return
        snap = self._capture_full_state_snapshot()
        self.undo_history.append(snap)
        if len(self.undo_history) > 60:
            self.undo_history.pop(0)
        self.redo_history.clear()
        self._schedule_autosave_draft()

    def _apply_snapshot_state(self, snap):
        self._is_restoring_undo = True
        try:
            bg_p = snap.get("bg_path", "")
            if not bg_p:
                if getattr(self, "stage_bg_img", None) and self.stage_bg_img.parent is self.stage:
                    self.stage.remove_widget(self.stage_bg_img)
                self.stage_bg_img = None
                self.current_bg_path = ""
                self.current_bg_name = ""
                self.layer_items = [it for it in self.layer_items if it["kind"] != "bg"]
            elif bg_p != self.current_bg_path and os.path.exists(bg_p):
                self.change_stage_background(bg_p)

            target_cids = snap.get("char_ids") or []
            curr_cids = [a.char_id for a in self.actors]
            if target_cids != curr_cids:
                self.update_stage_characters(target_cids)

            self._restore_all_poses(snap.get("poses") or {})
            if getattr(self, "speech_bubble", None):
                self.speech_bubble.text = snap.get("dialogue_text", "")
            self.frames = copy.deepcopy(snap.get("frames") or [])
            self.dialogue_timeline = copy.deepcopy(snap.get("dialogue_timeline") or [])
            self.selected_frame_idx = -1
            self.refresh_timeline_strip()
            self._schedule_autosave_draft()
        finally:
            self._is_restoring_undo = False

    def _schedule_autosave_draft(self):
        Clock.unschedule(self._save_autosave_draft_now)
        Clock.schedule_once(self._save_autosave_draft_now, 0.35)

    def _save_autosave_draft_now(self, *args):
        try:
            snap = self._capture_full_state_snapshot()
            with open(AUTOSAVE_DRAFT_FILE, "w", encoding="utf-8") as f:
                json.dump(snap, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _clear_autosave_draft(self):
        Clock.unschedule(self._save_autosave_draft_now)
        try:
            if os.path.exists(AUTOSAVE_DRAFT_FILE):
                os.remove(AUTOSAVE_DRAFT_FILE)
        except Exception:
            pass

    def setup_blank_scene(self):
        self._hide_zoom_line()
        self._clear_playback_overlay()
        self.dialogue_timeline = []
        self.undo_history = []
        self.redo_history = []
        self._scene_start_clock = time.time()
        self.current_bg_path = ""
        self.current_bg_name = ""
        mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        try:
            apply_movie_orientation(mode)
        except Exception:
            pass

        for a in list(self.actors):
            if a.parent is self.stage:
                self.stage.remove_widget(a)
        for p in list(self.scene_props):
            w = p.get("widget") if isinstance(p, dict) else None
            if w is not None and w.parent is self.stage:
                self.stage.remove_widget(w)
        if getattr(self, "stage_bg_img", None) is not None and self.stage_bg_img.parent is self.stage:
            self.stage.remove_widget(self.stage_bg_img)

        self.actors.clear()
        self.scene_props.clear()
        self.layer_items.clear()
        self.frames.clear()
        self.selected_frame_idx = -1
        self.active_actor = None
        self.stage_bg_img = None
        self.timeline_mode = "normal"
        self._sync_js_buttons_visual()
        self.refresh_timeline_strip()
        self._apply_studio_layout_for_mode(mode)

        if getattr(self, "speech_bubble", None) is None:
            self.speech_bubble = Label(
                text="", font_size='12sp', bold=True, color=(1, 1, 1, 1),
                size_hint=(0.88, 0.14), pos_hint={'center_x': 0.5, 'y': 0.80}
            )
            self.stage.add_widget(self.speech_bubble)
        else:
            self.speech_bubble.text = ""
            if self.speech_bubble.parent is not self.stage:
                self.stage.add_widget(self.speech_bubble)

        self.exit_edit_mode()
        self._ensure_studio_ui_visible()

    def load_draft_data(self, data):
        self.setup_blank_scene()
        self._is_restoring_undo = True
        try:
            bg_p = data.get("bg_path", "")
            if bg_p and os.path.exists(bg_p):
                self.change_stage_background(bg_p)
            cids = data.get("char_ids") or []
            if cids:
                self.update_stage_characters(cids)
            self._restore_all_poses(data.get("poses") or {})
            if getattr(self, "speech_bubble", None):
                self.speech_bubble.text = data.get("dialogue_text", "")
            self.frames = data.get("frames") or []
            self.dialogue_timeline = data.get("dialogue_timeline") or []
            self.refresh_timeline_strip()
        finally:
            self._is_restoring_undo = False

    def undo_last_action(self, *args):
        open_ui = self._get_open_ui_overlay()
        if open_ui:
            self._close_ui_overlay(open_ui)
            self.redo_history.append({"kind": "ui", "name": open_ui})
            return

        if not self.undo_history:
            return
        current_snap = self._capture_full_state_snapshot()
        prev_snap = self.undo_history.pop()
        self.redo_history.append({"kind": "state", "snap": current_snap})
        self._apply_snapshot_state(prev_snap)

    def redo_last_action(self, *args):
        if not self.redo_history:
            return
        item = self.redo_history.pop()
        if item.get("kind") == "ui":
            self._reopen_ui_overlay(item.get("name", ""))
            return
        target_snap = item.get("snap")
        if target_snap:
            self.undo_history.append(self._capture_full_state_snapshot())
            self._apply_snapshot_state(target_snap)

    def toggle_export_mode_popup(self, *args):
        if self.export_mode_popup.pos_hint['y'] > 0:
            self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        else:
            self._hide_all_popups()
            self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': 0.42}

    def run_clean_export(self, movie_mode=True):
        if self._is_exporting_now:
            return
        self._is_exporting_now = True
        self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        ensure_android_permissions()
        self._hide_zoom_line()
        self.exit_edit_mode()
        if not self.frames:
            self.capture_frame()

        frames_snap = copy.deepcopy(self.frames)
        bg_snap = self.current_bg_path
        timeline_snap = copy.deepcopy(self.dialogue_timeline)
        char_ids_snap = [a.char_id for a in self.actors]
        active_cid_snap = self.active_actor.char_id if self.active_actor else (self.actors[0].char_id if self.actors else "c03_ramu")
        music_snap = self.music_on

        def _bg_export():
            try:
                out_dir = save_unlimited_movie_package(
                    frames_snap,
                    bg_path=bg_snap,
                    movie_title="My Movie",
                    movie_mode=movie_mode,
                    dialogue_timeline=timeline_snap,
                )
                mp4_out = os.path.join(out_dir, "movie_1080p.mp4")
                self._clear_autosave_draft()
                scene_meta = {
                    "bg_path": bg_snap,
                    "char_ids": char_ids_snap,
                    "active_char_id": active_cid_snap,
                    "char_names": CHAR_DISPLAY_NAMES,
                    "export_dir": out_dir,
                    "mp4_path": mp4_out if os.path.exists(mp4_out) else "",
                    "movie_mode": movie_mode,
                    "dialogue_timeline": timeline_snap,
                }
                Clock.schedule_once(lambda dt: self._finish_export_open(frames_snap, music_snap, scene_meta), 0)
            except Exception as e:
                print("Export thread note:", e)
                Clock.schedule_once(lambda dt: setattr(self, "_is_exporting_now", False), 0)

        threading.Thread(target=_bg_export, daemon=True).start()

    def _finish_export_open(self, frames_snap, music_snap, scene_meta):
        self._is_exporting_now = False
        self._ensure_studio_ui_visible()
        try:
            exp_scr = self.manager.get_screen('export_details')
            exp_scr.prepare_export(frames_snap, music_snap, scene_meta)
            self.manager.current = 'export_details'
        except Exception as e:
            print("Export screen open error:", e)

    def _on_window_resized_sync(self, *args):
        if self.manager and self.manager.current == 'studio':
            self._reposition_actors_on_stage()

    def _reposition_actors_on_stage(self, *args):
        if not self.actors:
            return
        sw = max(120.0, float(self.stage.width))
        sh = max(120.0, float(self.stage.height))
        sx = float(self.stage.x)
        sy = float(self.stage.y)
        count = len(self.actors)
        for i, a in enumerate(self.actors):
            a.scale_val = max(1.35, min(1.65, a.scale_val if a.scale_val > 1.25 else 1.45))
            frac_x = (i + 1.0) / float(count + 1.0)
            a.pos_hint = {}
            a.x = sx + sw * frac_x - a.width * 0.5
            a.y = sy + sh * 0.28
            a._clamp_to_parent()
            a.layout_parts()

    def _register_layer_item(self, kind, label, thumb_path, actor_ref=None, prop_ref=None):
        start_idx = max(0, len(self.frames))
        self.layer_items.append({
            "kind": kind,
            "label": label,
            "thumb": thumb_path,
            "start_frame": start_idx,
            "actor": actor_ref,
            "prop": prop_ref,
        })
        self._apply_layer_z_order()

    def _get_item_widget(self, item):
        if item["kind"] == "bg":
            return getattr(self, "stage_bg_img", None)
        if item["kind"] == "actor":
            return item.get("actor")
        prop = item.get("prop") or {}
        return prop.get("widget")

    def swap_layer_slots(self, idx_a, idx_b):
        if not (0 <= idx_a < len(self.layer_items) and 0 <= idx_b < len(self.layer_items)):
            self.refresh_bottom_layers_strip()
            return
        if idx_a == idx_b:
            self.refresh_bottom_layers_strip()
            return
        self._push_undo_state()
        self.layer_items[idx_a], self.layer_items[idx_b] = self.layer_items[idx_b], self.layer_items[idx_a]
        self._apply_layer_z_order()
        self.refresh_bottom_layers_strip()

    def _apply_layer_z_order(self):
        ordered_widgets = []
        for item in reversed(self.layer_items):
            w = self._get_item_widget(item)
            if w is not None and w.parent is self.stage and w not in ordered_widgets:
                ordered_widgets.append(w)
        for w in ordered_widgets:
            self.stage.remove_widget(w)
            self.stage.add_widget(w)
        if getattr(self, "speech_bubble", None) is not None and self.speech_bubble.parent is self.stage:
            self.stage.remove_widget(self.speech_bubble)
            self.stage.add_widget(self.speech_bubble)

    def go_back_to_home(self, *args):
        if self.current_bg_path or self.actors or self.frames:
            self._save_autosave_draft_now()
        App.get_running_app().movie_mode = "portrait"
        apply_movie_orientation("portrait")
        self.manager.current = 'home'

    def toggle_aspect_ratio(self, *args):
        app = App.get_running_app()
        curr_mode = getattr(app, 'movie_mode', 'portrait')
        new_mode = "landscape" if curr_mode == "portrait" else "portrait"
        app.movie_mode = new_mode
        apply_movie_orientation(new_mode)
        self._apply_studio_layout_for_mode(new_mode)
        self._ensure_studio_ui_visible()

    def _apply_studio_layout_for_mode(self, mode):
        self.stage.size_hint = (1, 1)
        self.stage.pos_hint = {'x': 0, 'y': 0}
        self.vfx_layer.size_hint = (1, 1)
        self.vfx_layer.pos_hint = {'x': 0, 'y': 0}

        if mode == "landscape":
            self.btn_ratio_toggle.text = "16:9"
            self.btn_ratio_toggle.size = (48, 26)
            self.top_quick_bar.size = (48, 40)
            self.top_quick_bar.pos_hint = {'x': 0.015, 'top': 0.985}
            self.left_rail.pos_hint = {'x': 0.015, 'top': 0.875}
            self.btn_export.size = (68, 36)
            self.btn_export.pos_hint = {'right': 0.988, 'top': 0.985}
            self.right_rail.pos_hint = {'right': 0.988, 'y': 0.28}
        else:
            self.btn_ratio_toggle.text = "9:16"
            self.btn_ratio_toggle.size = (30, 42)
            self.top_quick_bar.size = (48, 42)
            self.top_quick_bar.pos_hint = {'x': 0.015, 'top': 0.992}
            self.left_rail.pos_hint = {'x': 0.015, 'top': 0.932}
            self.btn_export.size = (68, 40)
            self.btn_export.pos_hint = {'right': 0.985, 'top': 0.990}
            self.right_rail.pos_hint = {'right': 0.985, 'y': 0.34}

        self._reposition_actors_on_stage()

    def change_stage_background(self, bg_file):
        self._push_undo_state()
        self.current_bg_path = bg_file
        self.current_bg_name = os.path.splitext(os.path.basename(bg_file))[0].replace("bg_", "").split("_", 1)[-1]
        if os.path.exists(bg_file):
            if getattr(self, 'stage_bg_img', None) is None:
                self.stage_bg_img = Image(source=bg_file, size_hint=(1, 1), pos_hint={'x': 0, 'y': 0}, allow_stretch=True, keep_ratio=False)
                self.stage.add_widget(self.stage_bg_img)
            else:
                self.stage_bg_img.source = bg_file
                self.stage_bg_img.reload()
        has_bg_layer = False
        for item in self.layer_items:
            if item["kind"] == "bg":
                item["label"] = f"BG: {self.current_bg_name[:8]}"
                item["thumb"] = bg_file
                has_bg_layer = True
        if not has_bg_layer and bg_file:
            self._register_layer_item("bg", f"BG: {self.current_bg_name[:8]}", bg_file)
        self._apply_layer_z_order()
        self._schedule_autosave_draft()

    def update_stage_characters(self, char_list):
        self._push_undo_state()
        self._hide_zoom_line()
        for a in self.actors:
            self.stage.remove_widget(a)
        self.actors.clear()
        self.layer_items = [it for it in self.layer_items if it["kind"] != "actor"]

        for i, cid in enumerate(char_list):
            actor = BoneRiggedActor(char_id=cid)
            actor.scale_val = 1.45
            actor.studio = self
            self.stage.add_widget(actor)
            self.actors.append(actor)
            cname = CHAR_DISPLAY_NAMES.get(cid, "Hero")
            self._register_layer_item("actor", cname, f"assets/{cid}_happy.png", actor_ref=actor)

        self._reposition_actors_on_stage()
        if self.actors:
            self.select_actor(self.actors[0], enter_edit=False)
        else:
            self.active_actor = None
            self.exit_edit_mode()
        self._ensure_studio_ui_visible()
        self._schedule_autosave_draft()

    def _on_mic_btn_down(self, *args):
        ensure_android_permissions()
        target = self.active_actor or (self.actors[0] if self.actors else None)
        if target:
            self.btn_mic.text = "Rec..."
            self.btn_mic.set_bg((1.0, 0.15, 0.15, 1))
            self.start_hold_mic(target)

    def _on_mic_btn_up(self, *args):
        target = self.active_actor or (self.actors[0] if self.actors else None)
        self.btn_mic.text = "Mic\nHold"
        self.btn_mic.set_bg((0.85, 0.25, 0.25, 0.88))
        if target:
            self.stop_hold_mic(target)

    def hide_between_fx_popup(self, *args):
        self.between_fx_popup.pos_hint = {'center_x': 0.5, 'y': -2}

    def toggle_between_fx_popup(self, *args):
        if self.between_fx_popup.pos_hint['y'] > 0:
            self.hide_between_fx_popup()
        else:
            self._hide_all_popups()
            self.between_fx_popup.pos_hint = {'center_x': 0.5, 'y': 0.35}

    def apply_between_frame_fx(self, fx_name):
        self._push_undo_state()
        self.hide_between_fx_popup()
        if not self.frames:
            return
        idx = self.selected_frame_idx if 0 <= self.selected_frame_idx < len(self.frames) else len(self.frames) - 1
        self.frames[idx]["between_fx"] = fx_name
        next_idx = idx + 1 if idx + 1 < len(self.frames) else idx
        self.select_timeline_frame(next_idx)
        self._preview_between_fx(fx_name)

    def _preview_between_fx(self, fx_name):
        if fx_name == "Flash Cut":
            self.set_screen_vfx("Lightning Flash")
        elif fx_name == "Zoom In":
            for a in self.actors:
                a.scale_val = min(2.2, a.scale_val + 0.15)
                a._clamp_to_parent()
                a.layout_parts()
        elif fx_name == "Shake Hit":
            self.set_screen_vfx("Camera Shake")
        elif fx_name == "Fade Cross":
            self.set_screen_vfx("Soft Glow")
        elif fx_name == "Slide Left":
            self.set_screen_vfx("Speed Lines")
        else:
            self.set_screen_vfx("None (Clear)")

    def _sync_js_buttons_visual(self):
        if self.timeline_mode == "join_armed":
            self.btn_join.set_bg((1, 0.58, 0, 1))
            self.btn_split.set_bg((0.14, 0.14, 0.17, 0.88))
        elif self.timeline_mode == "split":
            self.btn_split.set_bg((0.20, 0.55, 0.95, 1))
            self.btn_join.set_bg((0.14, 0.14, 0.17, 0.88))
        else:
            self.btn_join.set_bg((0.14, 0.14, 0.17, 0.88))
            self.btn_split.set_bg((0.14, 0.14, 0.17, 0.88))

    def arm_join_mode(self, *args):
        self.timeline_mode = "normal" if self.timeline_mode == "join_armed" else "join_armed"
        self._sync_js_buttons_visual()

    def arm_split_mode(self, *args):
        self.timeline_mode = "normal" if self.timeline_mode == "split" else "split"
        self._sync_js_buttons_visual()

    def perform_join_between(self, idx):
        if len(self.frames) < 2:
            self.timeline_mode = "normal"
            self._sync_js_buttons_visual()
            return
        self._push_undo_state()
        left_i = max(0, min(idx, len(self.frames) - 2))
        f1 = self.frames[left_i]
        f2 = self.frames[left_i + 1]
        if os.path.exists(f1["path"]) and os.path.exists(f2["path"]):
            joined_path = f"temp_f_{int(time.time() * 1000)}_join.png"
            blend_two_frames(f1["path"], f2["path"], joined_path)
            merged_w = min(260.0, float(f1.get("length_w", 116.0)) + float(f2.get("length_w", 116.0)) * 0.5)
            self.frames[left_i:left_i + 2] = [{
                "path": joined_path,
                "char_id": f1["char_id"],
                "char_name": f"{f1['char_name'].split()[0]}+{f2['char_name'].split()[0]}",
                "tag": "joined",
                "between_fx": f2.get("between_fx", "None"),
                "length_w": merged_w,
                "poses": f2.get("poses", f1.get("poses", {})),
            }]
            self.selected_frame_idx = left_i
        self.timeline_mode = "normal"
        self._sync_js_buttons_visual()
        self.refresh_timeline_strip()

    def perform_split_at(self, idx):
        if 0 <= idx < len(self.frames):
            self._push_undo_state()
            curr = self.frames[idx]
            if os.path.exists(curr["path"]):
                half_w = max(72.0, float(curr.get("length_w", 116.0)) * 0.5)
                curr["length_w"] = half_w
                split_path = f"temp_f_{int(time.time() * 1000)}_split.png"
                split_frame_file(curr["path"], split_path)
                self.frames.insert(idx + 1, {
                    "path": split_path,
                    "char_id": curr["char_id"],
                    "char_name": curr["char_name"],
                    "tag": "split",
                    "between_fx": "None",
                    "length_w": half_w,
                    "poses": curr.get("poses", {}),
                })
                self.selected_frame_idx = idx + 1
        self.timeline_mode = "normal"
        self._sync_js_buttons_visual()
        self.refresh_timeline_strip()

    def sync_frame_strip_width(self):
        total_w = 8
        for ch in self.frame_strip.children:
            total_w += ch.width + self.frame_strip.spacing
        self.frame_strip.width = total_w

    def _hide_zoom_line(self):
        self.zoom_line.opacity = 0
        self.zoom_line.pos = (-999, -999)

    def toggle_zoom_line(self, *args):
        if not self.active_actor:
            return
        if self.zoom_line.opacity > 0:
            self._hide_zoom_line()
        else:
            self._push_undo_state()
            self.zoom_line.set_from_scale(self.active_actor.scale_val)
            lx = max(self.stage.x + 8, min(self.stage.right - 52, self.active_actor.x - 48))
            ly = max(self.stage.y + 10, min(self.stage.top - 200, self.active_actor.y + 20))
            self.zoom_line.pos = (lx, ly)
            self.zoom_line.opacity = 1

    def _on_zoom_line_change(self, new_scale):
        if self.active_actor:
            self.active_actor.scale_val = new_scale
            self.active_actor._clamp_to_parent()
            self.active_actor.layout_parts()

    def _redraw_border_masks(self, *args):
        self.border_masks.canvas.clear()

    def _update_tl_bg(self, inst, val):
        self.tl_bg.pos, self.tl_bg.size = inst.pos, inst.size

    def _hide_all_bottom_panels(self):
        self.timeline_panel.pos_hint = {'x': 0, 'y': -2}
        self.timeline_panel.opacity = 0
        self.timeline_panel.disabled = True
        self.bottom_layers_panel.pos_hint = {'x': 0, 'y': -2}
        self.bottom_layers_panel.opacity = 0
        self.bottom_layers_panel.disabled = True
        self.edit_panel.pos_hint = {'x': 0, 'y': -2}
        self.edit_panel.opacity = 0
        self.edit_panel.disabled = True

    def _hide_all_popups(self):
        self.add_item_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        self.lib_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        self.between_fx_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': -2}

    def toggle_bottom_layers_panel(self, *args):
        self._hide_zoom_line()
        if self.bottom_layers_panel.pos_hint['y'] >= 0 and self.bottom_layers_panel.opacity > 0:
            self.hide_bottom_layers_panel()
        else:
            self._hide_all_popups()
            self._hide_all_bottom_panels()
            self.lbl_edit_header.opacity = 0
            self.btn_layers.set_bg((1, 0.58, 0, 1))
            self.refresh_bottom_layers_strip()
            self.bottom_layers_panel.pos_hint = {'x': 0, 'y': 0}
            self.bottom_layers_panel.opacity = 1
            self.bottom_layers_panel.disabled = False

    def hide_bottom_layers_panel(self, *args):
        self.bottom_layers_panel.pos_hint = {'x': 0, 'y': -2}
        self.bottom_layers_panel.opacity = 0
        self.bottom_layers_panel.disabled = True
        self.btn_layers.set_bg((0.14, 0.14, 0.17, 0.85))
        self.timeline_panel.pos_hint = {'x': 0, 'y': 0}
        self.timeline_panel.opacity = 1
        self.timeline_panel.disabled = False
        self.js_bar.opacity = 1
        self.js_bar.disabled = False

    def refresh_bottom_layers_strip(self):
        self.layers_strip.clear_widgets()
        track_w = max(240.0, float(self.layers_scroll.width) - 10.0 if self.layers_scroll.width > 20 else 340.0)

        self.layer_items = [
            it for it in self.layer_items
            if not (it["kind"] == "actor" and it.get("actor") not in self.actors)
        ]

        for slot_idx, item in enumerate(self.layer_items):
            slot_widget = DraggableLayerSlot(slot_idx=slot_idx, item=item, track_w=track_w, studio=self)
            self.layers_strip.add_widget(slot_widget)

    def focus_actor_from_layer(self, actor):
        self.hide_bottom_layers_panel()
        self.select_actor(actor, enter_edit=True)

    def toggle_add_item_popup(self, *args):
        self._hide_zoom_line()
        if self.add_item_popup.pos_hint['y'] > 0:
            self.add_item_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        else:
            self.bottom_layers_panel.pos_hint = {'x': 0, 'y': -2}
            self.bottom_layers_panel.opacity = 0
            self.bottom_layers_panel.disabled = True
            self.btn_layers.set_bg((0.14, 0.14, 0.17, 0.85))
            self.lib_popup.pos_hint = {'center_x': 0.5, 'y': -2}
            self.between_fx_popup.pos_hint = {'center_x': 0.5, 'y': -2}
            self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': -2}
            self.add_item_popup.pos_hint = {'center_x': 0.5, 'y': 0.32}

    def go_screen(self, scr):
        self._hide_zoom_line()
        self._hide_all_popups()
        self.manager.current = scr

    def open_library_browser(self, category):
        self._hide_zoom_line()
        self.current_lib_cat = category
        self._hide_all_popups()
        self.bottom_layers_panel.pos_hint = {'x': 0, 'y': -2}
        self.bottom_layers_panel.opacity = 0
        self.bottom_layers_panel.disabled = True
        self.btn_layers.set_bg((0.14, 0.14, 0.17, 0.85))
        self.lib_grid.clear_widgets()

        if category == "memes":
            self.lib_title.text = "Music & Memes"
            for wav in sorted(glob.glob("assets/sfx/*.wav") + glob.glob("assets/sfx/*.mp3")):
                bname = os.path.splitext(os.path.basename(wav))[0].replace("_", " ").upper()
                b = RoundedBtn(text=bname, font_size='10sp', bold=True, bg_color=(0.22, 0.35, 0.65, 1), size_hint_y=None, height=50, radius=8)
                b.bind(on_press=lambda inst, p=wav: self.play_meme_sound(p))
                self.lib_grid.add_widget(b)
        elif category == "stickers":
            self.lib_title.text = "Stickers"
            for sp in sorted(glob.glob("assets/stickers/*.png")):
                card = BoxLayout(orientation='vertical', size_hint_y=None, height=78, padding=4)
                style_focus_shadow_card(card, fill_rgba=(0.08, 0.08, 0.12, 0.24), selected=False, radius=12)
                btn = Button(background_normal=sp, background_down=sp)
                btn.bind(on_press=lambda inst, p=sp: self.spawn_prop_or_sticker(p, drive=False))
                card.add_widget(btn)
                self.lib_grid.add_widget(card)
        elif category == "vehicles":
            self.lib_title.text = "Vehicles"
            for vp in sorted(glob.glob("assets/vehicles/*.png")):
                vname = os.path.splitext(os.path.basename(vp))[0].split("_", 1)[-1].upper()
                card = BoxLayout(orientation='vertical', size_hint_y=None, height=88, padding=3)
                style_focus_shadow_card(card, fill_rgba=(0.08, 0.08, 0.12, 0.24), selected=False, radius=12)
                btn = Button(background_normal=vp, background_down=vp)
                btn.bind(on_press=lambda inst, p=vp: self.spawn_prop_or_sticker(p, drive=True))
                card.add_widget(btn)
                card.add_widget(Label(text=vname, size_hint_y=0.28, font_size='9sp', bold=True))
                self.lib_grid.add_widget(card)
        elif category in ("actions", "actions_all"):
            self.lib_title.text = "Actions"
            for act in LIVE_ACTIONS_25:
                b = RoundedBtn(text=act, font_size='10sp', bold=True, bg_color=(0.85, 0.42, 0.12, 1), size_hint_y=None, height=48, radius=8)
                b.bind(on_press=lambda inst, a=act: self.apply_live_action(a, all_chars=(category == "actions_all")))
                self.lib_grid.add_widget(b)
        elif category == "expressions":
            self.lib_title.text = "Mood"
            for exp in EXPRESSIONS_20:
                b = RoundedBtn(text=exp.upper(), font_size='10sp', bold=True, bg_color=(0.45, 0.25, 0.65, 1), size_hint_y=None, height=48, radius=8)
                b.bind(on_press=lambda inst, e=exp: self.apply_expression(e))
                self.lib_grid.add_widget(b)
        elif category == "vfx":
            self.lib_title.text = "Effects"
            for vfx in SCREEN_VFX_15:
                b = RoundedBtn(text=vfx, font_size='10sp', bold=True, bg_color=(0.18, 0.55, 0.45, 1), size_hint_y=None, height=48, radius=8)
                b.bind(on_press=lambda inst, v=vfx: self.set_screen_vfx(v))
                self.lib_grid.add_widget(b)
        self.lib_popup.pos_hint = {'center_x': 0.5, 'y': 0.24}

    def close_library_browser(self, *args):
        self.lib_popup.pos_hint = {'center_x': 0.5, 'y': -2}

    def import_into_current_library(self, *args):
        if self.current_lib_cat == "memes":
            fpath = pick_file_safe(title="Apna Music/Meme Audio Chunein", filetypes=[("Audio", "*.wav *.mp3")])
            if fpath and os.path.exists(fpath):
                os.makedirs("assets/sfx", exist_ok=True)
                shutil.copy(fpath, f"assets/sfx/custom_{int(time.time())}{os.path.splitext(fpath)[1]}")
        else:
            fpath = pick_file_safe(title="Apna Sticker/Vehicle PNG Chunein", filetypes=[("Images", "*.png *.jpg *.jpeg")])
            if fpath and os.path.exists(fpath):
                folder = "vehicles" if self.current_lib_cat == "vehicles" else "stickers"
                os.makedirs(f"assets/{folder}", exist_ok=True)
                shutil.copy(fpath, f"assets/{folder}/custom_{int(time.time())}.png")
        self.open_library_browser(self.current_lib_cat)

    def play_meme_sound(self, wav_path):
        if os.path.exists(wav_path):
            snd = SoundLoader.load(wav_path)
            if snd:
                snd.play()

    def spawn_prop_or_sticker(self, img_path, drive=False):
        self._push_undo_state()
        self.close_library_browser()
        obj = LiveVehicleWidget(img_path, auto_drive=drive)
        obj.pos = (self.stage.x + 20, self.stage.y + 30 if drive else self.stage.center_y)
        self.stage.add_widget(obj)
        lbl = os.path.splitext(os.path.basename(img_path))[0].split("_", 1)[-1]
        prop_entry = {"path": img_path, "label": lbl, "widget": obj}
        self.scene_props.append(prop_entry)
        self._register_layer_item("prop", lbl[:12], img_path, prop_ref=prop_entry)

    def apply_live_action(self, action_name, all_chars=False):
        self._push_undo_state()
        self.close_library_browser()
        targets = self.actors if all_chars else ([self.active_actor] if self.active_actor else [])
        for a in targets:
            a.live_action = action_name
            if action_name == "Stop Action":
                a.reset_limbs()
                a.layout_parts()

    def apply_expression(self, exp_name):
        self._push_undo_state()
        self.close_library_browser()
        if self.active_actor:
            self.active_actor.mood = exp_name
            self.active_actor.refresh_face()

    def set_screen_vfx(self, vfx_name):
        self._push_undo_state()
        self.close_library_browser()
        self.active_vfx = vfx_name
        self.vfx_particles = [[random.uniform(0, 1), random.uniform(0, 1), random.uniform(4, 10)] for _ in range(40)]

    def _animate_screen_vfx(self, dt):
        draw_screen_vfx(self.vfx_layer, self.stage, self.active_vfx, self.vfx_particles)

    def menu_import_image(self, *args):
        self.toggle_add_item_popup()
        fpath = pick_file_safe(title="Image/GIF Chunein", filetypes=[("Images", "*.png *.jpg *.jpeg *.gif")])
        if fpath and os.path.exists(fpath):
            self._push_undo_state()
            obj = LiveVehicleWidget(fpath, auto_drive=False)
            obj.pos = (self.stage.center_x - 40, self.stage.center_y - 40)
            self.stage.add_widget(obj)
            lbl = os.path.splitext(os.path.basename(fpath))[0][:10]
            prop_entry = {"path": fpath, "label": lbl, "widget": obj}
            self.scene_props.append(prop_entry)
            self._register_layer_item("prop", lbl, fpath, prop_ref=prop_entry)

    def menu_add_text(self, *args):
        self.toggle_add_item_popup()
        self.dialogue_box.pos_hint = {'x': 0.16, 'y': 0.915}

    def apply_dialogue(self, *args):
        self._push_undo_state()
        txt = self.dialogue_input.text.strip()
        if txt and self.active_actor:
            dname = CHAR_DISPLAY_NAMES.get(self.active_actor.char_id, "Hero")
            self.speech_bubble.text = f"[{dname}]: {txt}"
        else:
            self.speech_bubble.text = ""
        self.dialogue_box.pos_hint = {'x': 0.16, 'y': -2}

    def _show_frame_on_stage(self, idx):
        self._clear_playback_overlay()
        if not (0 <= idx < len(self.frames)):
            return
        fr = self.frames[idx]
        self._restore_all_poses(fr.get("poses", {}))

    def _clear_playback_overlay(self):
        ov = getattr(self, "_playback_overlay_img", None)
        if ov is not None and ov.parent is self.stage:
            self.stage.remove_widget(ov)
        self._playback_overlay_img = None

    def setup_scene(self, bg_file, char_list):
        self.setup_blank_scene()
        if bg_file and os.path.exists(bg_file):
            self.change_stage_background(bg_file)
        if char_list:
            self.update_stage_characters(char_list)

    def select_actor(self, actor, enter_edit=True):
        self._hide_zoom_line()
        if enter_edit and self.active_actor is actor and actor.edit_mode:
            self.exit_edit_mode()
            return
        for a in self.actors:
            a.is_selected = False
            a.edit_mode = False
            a.layout_parts()
        self.active_actor = actor
        actor.is_selected = True
        actor.edit_mode = enter_edit
        actor.layout_parts()
        vname, _ = VOICE_PROFILES[actor.voice_idx]
        self.btn_voice.text = f"Voice:\n{vname}"
        if enter_edit:
            self._hide_all_popups()
            self._hide_all_bottom_panels()
            self.btn_layers.set_bg((0.14, 0.14, 0.17, 0.85))
            self.edit_panel.pos_hint = {'x': 0, 'y': 0}
            self.edit_panel.opacity = 1
            self.edit_panel.disabled = False
            self.lbl_edit_header.opacity = 1
            self.lbl_edit_header.text = f"Selected: {CHAR_DISPLAY_NAMES.get(actor.char_id, 'Hero')}"
        else:
            self.exit_edit_mode()

        for a in self.actors:
            a.layout_parts()

    def exit_edit_mode(self, *args):
        self._hide_zoom_line()
        if self.is_recording and self.active_actor:
            self.stop_hold_mic(self.active_actor)
        for a in self.actors:
            a.is_selected = False
            a.edit_mode = False
            a.layout_parts()
        self.edit_panel.pos_hint = {'x': 0, 'y': -2}
        self.edit_panel.opacity = 0
        self.edit_panel.disabled = True
        self.lbl_edit_header.opacity = 0
        if self.bottom_layers_panel.pos_hint['y'] < 0:
            self.timeline_panel.pos_hint = {'x': 0, 'y': 0}
            self.timeline_panel.opacity = 1
            self.timeline_panel.disabled = False

    def cycle_voice_profile(self, *args):
        if self.active_actor:
            self.active_actor.voice_idx = (self.active_actor.voice_idx + 1) % len(VOICE_PROFILES)
            vname, _ = VOICE_PROFILES[self.active_actor.voice_idx]
            self.btn_voice.text = f"Voice:\n{vname}"

    def delete_selected_actor(self, *args):
        self._hide_zoom_line()
        if self.active_actor and self.active_actor in self.actors:
            self._push_undo_state()
            removed = self.active_actor
            self.stage.remove_widget(removed)
            self.actors.remove(removed)
            self.layer_items = [it for it in self.layer_items if it.get("actor") != removed]
            self.active_actor = self.actors[0] if self.actors else None
            self.exit_edit_mode()

    def rotate_selected_actor(self, *args):
        self._hide_zoom_line()
        if self.active_actor:
            self._push_undo_state()
            self.active_actor.rotate_360(45.0)

    def _collect_all_poses(self):
        return {a.char_id: a.get_pose_snapshot() for a in self.actors}

    def _restore_all_poses(self, pose_map):
        if not pose_map:
            return
        for a in self.actors:
            if a.char_id in pose_map:
                a.apply_pose_snapshot(pose_map[a.char_id])

    def _make_slim_wide_frame_card(self, idx, fr, is_selected):
        card = TimelineFrameCard(idx=idx, fr_data=fr, is_selected=is_selected, studio=self)
        w = max(112.0, float(fr.get("length_w", 116.0)))
        h = max(54.0, min(64.0, float(self.frame_scroll.height) - 18.0 if self.frame_scroll.height > 40 else 58.0))
        card.size_hint = (None, None)
        card.size = (w, h)
        return card

    def refresh_timeline_strip(self):
        self.frame_strip.clear_widgets()
        for idx, fr in enumerate(self.frames):
            self.frame_strip.add_widget(self._make_slim_wide_frame_card(idx, fr, idx == self.selected_frame_idx))
        self.sync_frame_strip_width()
        if self.bottom_layers_panel.pos_hint['y'] >= 0 and self.bottom_layers_panel.opacity > 0:
            self.refresh_bottom_layers_strip()

    def select_timeline_frame(self, idx):
        if 0 <= idx < len(self.frames):
            if self.selected_frame_idx == idx:
                self.selected_frame_idx = -1
            else:
                self.selected_frame_idx = idx
                self._restore_all_poses(self.frames[idx].get("poses", {}))
            self.refresh_timeline_strip()

    def capture_frame(self, *args):
        try:
            self._push_undo_state()
        except Exception:
            pass
        try:
            self._hide_zoom_line()
            self._clear_playback_overlay()
        except Exception:
            pass

        poses_snap = {}
        try:
            poses_snap = self._collect_all_poses()
        except Exception:
            poses_snap = {}

        os.makedirs("temp_frames", exist_ok=True)
        path = os.path.abspath(f"temp_frames/f_{int(time.time() * 1000)}_{len(self.frames)}.png")
        saved_ok = False
        try:
            if PILImage is not None:
                bg_p = self.current_bg_path
                if bg_p and os.path.exists(bg_p):
                    im = PILImage.open(bg_p).convert("RGB").resize((640, 360))
                    im.save(path)
                    saved_ok = True
        except Exception:
            saved_ok = False

        if not saved_ok:
            path = self.current_bg_path or ""

        act_cid = self.active_actor.char_id if self.active_actor else (self.actors[0].char_id if self.actors else "c03_ramu")
        self.frames.append({
            "path": path,
            "char_id": act_cid,
            "char_name": CHAR_DISPLAY_NAMES.get(act_cid, "Hero"),
            "tag": "frame",
            "between_fx": "None",
            "length_w": 116.0,
            "poses": poses_snap,
        })
        self.selected_frame_idx = -1
        try:
            self.refresh_timeline_strip()
        except Exception:
            pass

    def _stop_playback_and_show_ui(self):
        self.is_playing_smooth = False
        Clock.unschedule(self._step_smooth_playback)
        self._clear_playback_overlay()
        self.btn_play.text = "Play"
        self._restore_controls_after_playback()
        for a in self.actors:
            a.layout_parts()

    def start_preview(self, *args):
        self._hide_zoom_line()
        if self.is_playing_smooth:
            self._stop_playback_and_show_ui()
            return
        if not self.frames:
            return

        if self.last_voice_path and os.path.exists(self.last_voice_path):
            try:
                snd = SoundLoader.load(self.last_voice_path)
                if snd:
                    snd.play()
            except Exception:
                pass

        for a in self.actors:
            a.edit_mode = False
            a.is_selected = False
            a.live_action = "Stop Action"
            a.layout_parts()

        self._hide_all_controls_for_playback()
        self.is_playing_smooth = True
        self.btn_play.text = "Stop"
        self._play_sub_step = 0
        self._play_total_sub_steps = 16

        if 0 <= self.selected_frame_idx < len(self.frames):
            self._play_pair_idx = self.selected_frame_idx
            self._play_end_idx = self.selected_frame_idx
        else:
            self._play_pair_idx = 0
            self._play_end_idx = len(self.frames) - 1

        self._show_frame_on_stage(self._play_pair_idx)
        Clock.schedule_interval(self._step_smooth_playback, 0.04)

    def _apply_tween_step(self):
        if self._play_pair_idx >= self._play_end_idx or self._play_pair_idx >= len(self.frames) - 1:
            return
        fr_a = self.frames[self._play_pair_idx]
        fr_b = self.frames[self._play_pair_idx + 1]
        raw_t = self._play_sub_step / float(max(1, self._play_total_sub_steps))
        t = raw_t * raw_t * (3.0 - 2.0 * raw_t)
        for a in self.actors:
            snap_a = fr_a.get("poses", {}).get(a.char_id)
            snap_b = fr_b.get("poses", {}).get(a.char_id)
            if snap_a and snap_b:
                try:
                    a.apply_interpolated_pose(snap_a, snap_b, t)
                except Exception:
                    a.apply_pose_snapshot(snap_b if t >= 0.5 else snap_a)
                xa = snap_a.get("x", a.x)
                ya = snap_a.get("y", a.y)
                xb = snap_b.get("x", xa)
                yb = snap_b.get("y", ya)
                a.pos_hint = {}
                a.x = xa + (xb - xa) * t
                a.y = ya + (yb - ya) * t
                sa = snap_a.get("scale_val", a.scale_val)
                sb = snap_b.get("scale_val", sa)
                a.scale_val = sa + (sb - sa) * t
                dx_step = xb - xa
                if abs(dx_step) > 0.5:
                    self._apply_directional_tilt_mirror(a, dx_step)
                a.layout_parts()
            elif snap_b:
                a.apply_pose_snapshot(snap_b)

    def _step_smooth_playback(self, dt):
        if not self.is_playing_smooth or not self.frames:
            self._stop_playback_and_show_ui()
            return

        if self._play_pair_idx == self._play_end_idx:
            self._show_frame_on_stage(self._play_pair_idx)
            self._play_sub_step += 1
            if self._play_sub_step > self._play_total_sub_steps:
                self._stop_playback_and_show_ui()
                self.refresh_timeline_strip()
            return

        self._apply_tween_step()
        self._play_sub_step += 1
        if self._play_sub_step > self._play_total_sub_steps:
            self._play_sub_step = 0
            if self._play_pair_idx + 1 >= self._play_end_idx:
                end_fr = self.frames[min(self._play_end_idx, len(self.frames) - 1)]
                self._restore_all_poses(end_fr.get("poses", {}))
                self._stop_playback_and_show_ui()
                self.refresh_timeline_strip()
                return
            self._play_pair_idx += 1

    def audio_callback(self, indata, frames, time_info, status):
        if self.is_recording:
            self.audio_chunks.append(indata.copy())
            self.current_volume = float(np.linalg.norm(indata) / np.sqrt(max(1, len(indata))))

    def start_hold_mic(self, actor):
        if self.is_recording:
            return
        self.is_recording = True
        self._rec_start_clock = max(0.0, time.time() - self._scene_start_clock)
        self.audio_chunks = []
        self.current_volume = 0.0
        self.rec_tick_count = 0
        actor.is_speaking = True
        actor.refresh_face()
        actor.layout_parts()
        self.stream = None
        if sd is not None:
            try:
                dev_info = sd.query_devices(kind='input')
                self.sample_rate = int(dev_info.get('default_samplerate', 44100))
                self.stream = sd.InputStream(samplerate=self.sample_rate, channels=1, callback=self.audio_callback)
                self.stream.start()
            except Exception as e:
                print("Mic fallback:", e)
                self.stream = None
        Clock.schedule_interval(self.live_record_tick, 0.08)

    def stop_hold_mic(self, actor):
        if not self.is_recording:
            return
        self.is_recording = False
        rec_end = max(self._rec_start_clock + 0.3, time.time() - self._scene_start_clock)
        self.dialogue_timeline.append({
            "char_id": actor.char_id,
            "start": round(self._rec_start_clock, 2),
            "end": round(rec_end, 2),
        })
        Clock.unschedule(self.live_record_tick)
        if getattr(self, 'stream', None):
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
        actor.is_speaking = False
        self.current_volume = 0.0
        actor.refresh_face()
        actor.layout_parts()
        self.process_audio()

    def live_record_tick(self, dt):
        if not self.is_recording:
            return
        self.rec_tick_count += 1
        speaking = (self.current_volume > 0.012)
        if self.active_actor:
            if self.active_actor.is_speaking != speaking:
                self.active_actor.is_speaking = speaking
                self.active_actor.refresh_face()

    def process_audio(self):
        if not self.audio_chunks:
            return
        audio = np.concatenate(self.audio_chunks, axis=0).astype(np.float32)
        vname, pitch_factor = VOICE_PROFILES[self.active_actor.voice_idx] if self.active_actor else ("Ladka", 1.0)

        if abs(pitch_factor - 1.0) > 0.01:
            old_len = len(audio)
            new_len = max(1, int(old_len / pitch_factor))
            src_x = np.arange(old_len, dtype=np.float32)
            dst_x = np.linspace(0, old_len - 1, new_len, dtype=np.float32)
            shifted = np.interp(dst_x, src_x, audio.flatten())
            audio = np.interp(np.linspace(0, new_len - 1, old_len, dtype=np.float32),
                              np.arange(new_len, dtype=np.float32), shifted).reshape(-1, 1)

        flat = audio.flatten()
        if vname in ("Dada", "Dadi"):
            t = np.arange(len(flat), dtype=np.float32) / float(max(1, self.sample_rate))
            flat = flat * (0.88 + 0.12 * np.sin(2.0 * np.pi * 5.5 * t))
        elif vname in ("Bacha", "Bachi", "Ladki", "Aunty"):
            flat = np.tanh(flat * 1.15) * 0.92

        out_wav = "temp_voice.wav"
        write_wav_safe(out_wav, self.sample_rate, np.int16(np.clip(flat, -1.0, 1.0) * 32767))
        self.last_voice_path = out_wav
        
