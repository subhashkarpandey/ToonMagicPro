import os
import shutil
import time
import threading
from PIL import Image as PILImage

try:
    from moviepy import ImageSequenceClip, AudioFileClip, CompositeAudioClip
except Exception:
    ImageSequenceClip = None
    AudioFileClip = None
    CompositeAudioClip = None

from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.clock import Clock, mainthread


class RoundedBtn(Button):
    def __init__(self, bg_color=(1, 0.55, 0, 1), radius=14, border_col=None, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_down = ''
        self.background_color = (0, 0, 0, 0)
        self.bg_col = bg_color
        self.border_col = border_col
        self.rad = [radius]
        self.bind(pos=self.update_bg, size=self.update_bg)

    def set_bg(self, col):
        self.bg_col = col
        self.update_bg()

    def update_bg(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.bg_col)
            RoundedRectangle(pos=self.pos, size=self.size, radius=self.rad)
            if self.border_col:
                Color(*self.border_col)
                Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self.rad[0]), width=1.6)


class ExportDetailsScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.frames = []
        self.music_on = True
        self.export_style = "normal"
        self.movie_count = 0
        self.final_mp4_path = ""
        self.is_rendering = False
        self.is_previewing = False
        self.preview_idx = 0
        self._pv_temp_path = "media_exports/temp_pv_frame.png"
        self.scene_meta = {
            "bg_path": "assets/bg_01_village.png",
            "char_ids": ["c03_ramu", "c04_sethji"],
            "active_char_id": "c03_ramu",
            "char_names": {},
        }

        self.root = FloatLayout()
        with self.root.canvas.before:
            Color(0.06, 0.06, 0.07, 1)
            Rectangle(size=(2500, 2500), pos=(0, 0))

        btn_back = RoundedBtn(text="<-", font_size='18sp', bold=True, bg_color=(0.14, 0.14, 0.16, 1), radius=12,
                              size_hint=(0.10, 0.08), pos_hint={'x': 0.03, 'y': 0.89})
        btn_back.bind(on_press=self.go_back_to_studio)
        self.root.add_widget(btn_back)

        self.root.add_widget(Label(text="Add details • 16:9 Full HD", font_size='18sp', bold=True,
                                   pos_hint={'center_x': 0.5, 'y': 0.43}))

        self.btn_top_export = RoundedBtn(
            text="Export", font_size='15sp', bold=True, bg_color=(1, 0.58, 0, 1), radius=20,
            size_hint=(0.16, 0.075), pos_hint={'x': 0.81, 'y': 0.89}
        )
        self.btn_top_export.bind(on_press=self.start_export_render)
        self.root.add_widget(self.btn_top_export)

        self.preview_box = FloatLayout(size_hint=(0.44, 0.40), pos_hint={'x': 0.05, 'y': 0.36})
        with self.preview_box.canvas.before:
            Color(0.14, 0.14, 0.16, 1)
            self.pv_rect = RoundedRectangle(pos=self.preview_box.pos, size=self.preview_box.size, radius=[12])
        self.preview_box.bind(pos=lambda i, v: setattr(self.pv_rect, 'pos', v),
                              size=lambda i, v: setattr(self.pv_rect, 'size', v))
        self.preview_img = Image(size_hint=(0.96, 0.94), pos_hint={'center_x': 0.5, 'center_y': 0.5})
        self.preview_box.add_widget(self.preview_img)
        self.root.add_widget(self.preview_box)

        self.btn_preview = RoundedBtn(
            text="Preview Mode", font_size='13sp', bold=True,
            bg_color=(0.18, 0.65, 0.35, 1), radius=14,
            size_hint=(0.44, 0.075), pos_hint={'x': 0.05, 'y': 0.25}
        )
        self.btn_preview.bind(on_press=self.toggle_preview)
        self.root.add_widget(self.btn_preview)

        name_bar = BoxLayout(orientation='horizontal', spacing=8, padding=[14, 6],
                             size_hint=(0.42, 0.11), pos_hint={'x': 0.53, 'y': 0.66})
        with name_bar.canvas.before:
            Color(0.14, 0.14, 0.16, 1)
            name_bar.r = RoundedRectangle(pos=name_bar.pos, size=name_bar.size, radius=[16])
        name_bar.bind(pos=lambda i, v: setattr(name_bar.r, 'pos', v),
                      size=lambda i, v: setattr(name_bar.r, 'size', v))

        self.movie_title_input = TextInput(
            text="My Movie 0", multiline=False, font_size='16sp',
            background_normal='', background_active='', background_color=(0, 0, 0, 0),
            foreground_color=(1, 1, 1, 1), cursor_color=(1, 0.6, 0, 1)
        )
        lbl_edit = Label(text="Edit", font_size='12sp', color=(0.8, 0.8, 0.8, 1), size_hint_x=0.25)
        name_bar.add_widget(self.movie_title_input)
        name_bar.add_widget(lbl_edit)
        self.root.add_widget(name_bar)

        mode_bar = BoxLayout(orientation='horizontal', spacing=8, size_hint=(0.42, 0.12), pos_hint={'x': 0.53, 'y': 0.46})
        self.btn_mode_normal = RoundedBtn(
            text="As Created\n(16:9)", font_size='12sp', bold=True,
            bg_color=(1, 0.58, 0, 1), radius=12
        )
        self.btn_mode_normal.bind(on_press=lambda x: self.set_export_style("normal"))

        self.btn_mode_movie = RoundedBtn(
            text="Movie Mode\n(16:9 Loop)", font_size='12sp', bold=True,
            bg_color=(0.18, 0.18, 0.22, 1), border_col=(0.4, 0.7, 1, 1), radius=12
        )
        self.btn_mode_movie.bind(on_press=lambda x: self.set_export_style("movie_angles"))

        mode_bar.add_widget(self.btn_mode_normal)
        mode_bar.add_widget(self.btn_mode_movie)
        self.root.add_widget(mode_bar)

        self.lbl_status = Label(
            text="16:9 Full HD • Preview dekh kar Export dabayein", font_size='12sp', color=(1, 0.78, 0.35, 1),
            pos_hint={'center_x': 0.74, 'y': -0.14}
        )
        self.root.add_widget(self.lbl_status)

        self.ready_modal = FloatLayout(size_hint=(0.82, 0.84), pos_hint={'center_x': 0.5, 'y': -2})
        with self.ready_modal.canvas.before:
            Color(0.10, 0.10, 0.12, 0.99)
            self.rm_rect = RoundedRectangle(pos=self.ready_modal.pos, size=self.ready_modal.size, radius=[22])
        self.ready_modal.bind(pos=lambda i, v: setattr(self.rm_rect, 'pos', v),
                              size=lambda i, v: setattr(self.rm_rect, 'size', v))

        btn_modal_close = RoundedBtn(text="X", font_size='16sp', bold=True, bg_color=(0.2, 0.2, 0.24, 1), radius=16,
                                     size_hint=(0.09, 0.10), pos_hint={'x': 0.88, 'y': 0.86})
        btn_modal_close.bind(on_press=self.close_ready_modal)
        self.ready_modal.add_widget(btn_modal_close)

        self.ready_modal.add_widget(Label(
            text="Your video is ready, save it in your gallery",
            font_size='19sp', bold=True, pos_hint={'center_x': 0.48, 'y': 0.38}
        ))

        self.modal_thumb = Image(size_hint=(0.44, 0.44), pos_hint={'center_x': 0.5, 'y': 0.34})
        self.ready_modal.add_widget(self.modal_thumb)

        self.lbl_modal_title = Label(
            text="My Movie 0", font_size='15sp', bold=True,
            pos_hint={'center_x': 0.38, 'y': -0.11}
        )
        self.ready_modal.add_widget(self.lbl_modal_title)

        btn_share = RoundedBtn(
            text="Share", font_size='15sp', bold=True,
            bg_color=(0.12, 0.12, 0.14, 1), border_col=(0.95, 0.45, 0.2, 1), radius=24,
            size_hint=(0.26, 0.13), pos_hint={'x': 0.16, 'y': 0.12}
        )
        btn_share.bind(on_press=self.open_video_folder)
        self.ready_modal.add_widget(btn_share)

        self.btn_save_gallery = RoundedBtn(
            text="Save to Gallery", font_size='15sp', bold=True,
            bg_color=(1, 0.58, 0, 1), radius=24,
            size_hint=(0.36, 0.13), pos_hint={'x': 0.46, 'y': 0.12}
        )
        self.btn_save_gallery.bind(on_press=self.save_to_videos_gallery)
        self.ready_modal.add_widget(self.btn_save_gallery)

        self.root.add_widget(self.ready_modal)
        self.add_widget(self.root)

    def set_export_style(self, style):
        self.export_style = style
        if style == "normal":
            self.btn_mode_normal.set_bg((1, 0.58, 0, 1))
            self.btn_mode_movie.set_bg((0.18, 0.18, 0.22, 1))
            self.lbl_status.text = "As Created • 16:9 Full HD"
        else:
            self.btn_mode_movie.set_bg((0.18, 0.55, 0.95, 1))
            self.btn_mode_normal.set_bg((0.18, 0.18, 0.22, 1))
            self.lbl_status.text = "Movie Loop (Speaker + 2s Listener + Both/All)"

    def _get_live_frame_for_slot(self, idx, target_char_slot, n_chars):
        if not self.frames:
            return None
        target_cids = self.scene_meta.get("char_ids") or []
        if target_char_slot < len(target_cids):
            want_cid = target_cids[target_char_slot]
            matching = [f for f in self.frames if isinstance(f, dict) and f.get("char_id") == want_cid and os.path.exists(f.get("path", ""))]
            if matching:
                chosen = matching[idx % len(matching)]
                return PILImage.open(chosen["path"]).convert("RGB")
        item = self.frames[idx % len(self.frames)]
        p = item["path"] if isinstance(item, dict) else item
        return PILImage.open(p).convert("RGB") if os.path.exists(p) else None

    def _crop_16_9_focus(self, base_im, focus_slot, n_chars, is_wide, target_w, target_h):
        sw, sh = base_im.size
        ar = 16.0 / 9.0
        if is_wide or n_chars <= 1:
            win_w = float(sw)
            win_h = win_w / ar
            if win_h > sh:
                win_h = float(sh)
                win_w = win_h * ar
            cx = sw * 0.5
            cy = sh * 0.52
        else:
            frac = focus_slot / max(1, n_chars - 1)
            cx = sw * (0.26 + frac * 0.48)
            cy = sh * 0.44
            win_w = sw * 0.54
            win_h = win_w / ar
            if win_h > sh:
                win_h = float(sh)
                win_w = win_h * ar
        x1 = max(0.0, min(float(sw) - win_w, cx - win_w * 0.5))
        y1 = max(0.0, min(float(sh) - win_h, cy - win_h * 0.5))
        x2 = min(float(sw), x1 + win_w)
        y2 = min(float(sh), y1 + win_h)
        return base_im.crop((int(x1), int(y1), int(x2), int(y2))).resize((target_w, target_h), PILImage.Resampling.LANCZOS)

    def _compose_16_9_frame(self, idx, target_w=1920, target_h=1080):
        if not self.frames:
            return PILImage.new("RGB", (target_w, target_h), (12, 14, 18))
        if self.export_style == "normal":
            item = self.frames[idx % len(self.frames)]
            p = item["path"] if isinstance(item, dict) else item
            return self._crop_16_9_focus(PILImage.open(p).convert("RGB"), 0, 1, True, target_w, target_h)

        n_chars = max(2, len(self.scene_meta.get("char_ids") or ["c03_ramu", "c04_sethji"]))
        frames_per_step = 16
        block_size = frames_per_step * 3
        total_cycle = n_chars * block_size
        pos_in_cycle = idx % total_cycle
        speaker_slot = pos_in_cycle // block_size
        step_type = (pos_in_cycle % block_size) // frames_per_step
        listener_slot = (speaker_slot + 1) % n_chars

        if step_type == 0:
            return self._crop_16_9_focus(self._get_live_frame_for_slot(idx, speaker_slot, n_chars), speaker_slot, n_chars, False, target_w, target_h)
        elif step_type == 1:
            return self._crop_16_9_focus(self._get_live_frame_for_slot(idx, listener_slot, n_chars), listener_slot, n_chars, False, target_w, target_h)
        else:
            return self._crop_16_9_focus(self._get_live_frame_for_slot(idx, speaker_slot, n_chars), speaker_slot, n_chars, True, target_w, target_h)

    def stop_preview(self):
        self.is_previewing = False
        Clock.unschedule(self._step_preview)
        self.btn_preview.text = "Preview Mode"
        self.btn_preview.set_bg((0.18, 0.65, 0.35, 1))

    def toggle_preview(self, *args):
        if self.is_previewing:
            self.stop_preview()
            return
        if not self.frames:
            self.lbl_status.text = "Koi frame nahi mila!"
            return
        os.makedirs("media_exports", exist_ok=True)
        self.is_previewing = True
        self.preview_idx = 0
        self.btn_preview.text = "Stop Preview"
        self.btn_preview.set_bg((0.85, 0.25, 0.25, 1))
        self._step_preview(0)
        Clock.schedule_interval(self._step_preview, 0.12)

    def _step_preview(self, dt):
        if not self.frames:
            self.stop_preview()
            return
        n_chars = max(2, len(self.scene_meta.get("char_ids") or ["c03_ramu", "c04_sethji"]))
        total_steps = (n_chars * 48) if self.export_style == "movie_angles" else len(self.frames)
        im = self._compose_16_9_frame(self.preview_idx, target_w=640, target_h=360)
        im.save(self._pv_temp_path)
        self.preview_img.source = self._pv_temp_path
        self.preview_img.reload()
        self.preview_idx += 1
        if self.preview_idx >= total_steps:
            self.stop_preview()

    def go_back_to_studio(self, *args):
        self.stop_preview()
        if not self.is_rendering:
            self.manager.current = 'studio'

    def prepare_export(self, frames_list, music_on=True, scene_meta=None):
        self.stop_preview()
        os.makedirs("media_exports", exist_ok=True)
        self.frames = []
        for f in frames_list:
            if isinstance(f, dict) and os.path.exists(f.get("path", "")):
                self.frames.append(f)
            elif isinstance(f, str) and os.path.exists(f):
                self.frames.append({"path": f, "char_id": "c03_ramu", "char_name": "Hero"})
        self.music_on = music_on
        if scene_meta:
            self.scene_meta = scene_meta
        self.movie_title_input.text = f"My Movie {self.movie_count}"
        self.set_export_style(self.export_style)
        self.ready_modal.pos_hint = {'center_x': 0.5, 'y': -2}
        if self.frames:
            im0 = self._compose_16_9_frame(0, target_w=640, target_h=360)
            im0.save(self._pv_temp_path)
            self.preview_img.source = self._pv_temp_path
            self.preview_img.reload()
            self.modal_thumb.source = self._pv_temp_path
            self.modal_thumb.reload()

    def start_export_render(self, *args):
        self.stop_preview()
        if self.is_rendering or not self.frames:
            return
        if ImageSequenceClip is None:
            self.lbl_status.text = "Video export is only available on PC right now"
            return
        self.is_rendering = True
        self.btn_top_export.text = "Rendering..."
        self.lbl_status.text = "16:9 Full HD video ban rahi hai..."
        threading.Thread(target=self._render_worker, daemon=True).start()

    def _render_worker(self):
        try:
            safe_name = "".join(c for c in self.movie_title_input.text if c.isalnum() or c in (" ", "_", "-")).strip()
            if not safe_name:
                safe_name = f"My_Movie_{int(time.time())}"
            os.makedirs("media_exports/exports", exist_ok=True)
            os.makedirs("media_exports/temp_render_frames", exist_ok=True)
            out_mp4 = os.path.abspath(os.path.join("media_exports/exports", f"{safe_name.replace(' ', '_')}_1080p.mp4"))

            fhd_w, fhd_h = 1920, 1080
            n_chars = max(2, len(self.scene_meta.get("char_ids") or ["c03_ramu", "c04_sethji"]))
            total_f = (n_chars * 48) if self.export_style == "movie_angles" else len(self.frames)

            norm_paths = []
            for idx in range(total_f):
                out_im = self._compose_16_9_frame(idx, target_w=fhd_w, target_h=fhd_h)
                np_path = os.path.join("media_exports/temp_render_frames", f"frame_{idx:04d}.png")
                out_im.save(np_path)
                norm_paths.append(np_path)

            clip = ImageSequenceClip(norm_paths, fps=8)
            audio_clips = []
            if AudioFileClip is not None and os.path.exists("temp_voice.wav") and os.path.getsize("temp_voice.wav") > 100:
                try:
                    vc = AudioFileClip("temp_voice.wav")
                    dur = min(clip.duration, vc.duration)
                    if dur > 0:
                        audio_clips.append(vc.subclipped(0, dur))
                except Exception:
                    pass
            if AudioFileClip is not None and self.music_on and os.path.exists("assets/bg_music.mp3"):
                try:
                    mc = AudioFileClip("assets/bg_music.mp3")
                    dur = min(clip.duration, mc.duration)
                    if dur > 0:
                        audio_clips.append(mc.subclipped(0, dur).with_volume_scaled(0.25))
                except Exception:
                    pass

            if audio_clips and CompositeAudioClip is not None:
                final_clip = clip.with_audio(CompositeAudioClip(audio_clips))
            else:
                final_clip = clip
            final_clip.write_videofile(out_mp4, fps=8, codec="libx264", audio_codec="aac", logger=None)
            final_clip.close()
            for ac in audio_clips:
                try:
                    ac.close()
                except Exception:
                    pass
            clip.close()
            shutil.rmtree("media_exports/temp_render_frames", ignore_errors=True)
            self._on_render_done(out_mp4, error_msg="")
        except Exception as exc:
            shutil.rmtree("media_exports/temp_render_frames", ignore_errors=True)
            self._on_render_done("", error_msg=str(exc))

    @mainthread
    def _on_render_done(self, out_mp4, error_msg=""):
        self.is_rendering = False
        self.btn_top_export.text = "Export"
        if error_msg or not out_mp4:
            self.lbl_status.text = f"Error: {error_msg[:45]}"
            return
        self.final_mp4_path = out_mp4
        self.movie_count += 1
        self.lbl_status.text = "16:9 Full HD Video Ready!"
        self.lbl_modal_title.text = self.movie_title_input.text
        self.btn_save_gallery.text = "Save to Gallery"
        self.ready_modal.pos_hint = {'center_x': 0.5, 'y': 0.08}

    def save_to_videos_gallery(self, *args):
        if self.final_mp4_path and os.path.exists(self.final_mp4_path):
            videos_dir = os.path.join(os.path.expanduser("~"), "Videos", "ToonMagic")
            os.makedirs(videos_dir, exist_ok=True)
            shutil.copy2(self.final_mp4_path, os.path.join(videos_dir, os.path.basename(self.final_mp4_path)))
            self.btn_save_gallery.text = "Saved in Gallery!"

    def open_video_folder(self, *args):
        videos_dir = os.path.join(os.path.expanduser("~"), "Videos", "ToonMagic")
        os.makedirs(videos_dir, exist_ok=True)
        if os.name == 'nt':
            os.startfile(videos_dir)

    def close_ready_modal(self, *args):
        self.stop_preview()
        self.ready_modal.pos_hint = {'center_x': 0.5, 'y': -2}
        self.manager.current = 'studio'
        