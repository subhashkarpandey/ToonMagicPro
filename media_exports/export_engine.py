import os
import json
import shutil
import subprocess
import time
import threading
from PIL import Image as PILImage

try:
    from moviepy import ImageSequenceClip, AudioFileClip, CompositeAudioClip
except Exception:
    try:
        from moviepy.editor import ImageSequenceClip, AudioFileClip, CompositeAudioClip
    except Exception:
        ImageSequenceClip = None
        AudioFileClip = None
        CompositeAudioClip = None

from kivy.app import App
from kivy.utils import platform
from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.graphics import Color, Rectangle, RoundedRectangle, Line
from kivy.clock import Clock, mainthread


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
        self._pv_temp_path = os.path.abspath("media_exports/temp_pv_frame.png")
        self.scene_meta = {
            "bg_path": "assets/bg_01_village.png",
            "char_ids": ["c03_ramu", "c04_sethji"],
            "active_char_id": "c03_ramu",
            "char_names": {},
            "dialogue_timeline": [],
            "movie_mode": False,
        }

        self.root = FloatLayout()
        with self.root.canvas.before:
            Color(0.06, 0.06, 0.07, 1)
            self.bg_rect = Rectangle(size=self.root.size, pos=self.root.pos)
        self.root.bind(
            pos=lambda i, v: setattr(self.bg_rect, 'pos', v),
            size=lambda i, v: setattr(self.bg_rect, 'size', v),
        )

        btn_back = RoundedBtn(
            text="<-", font_size='18sp', bold=True, bg_color=(0.14, 0.14, 0.16, 1), radius=12,
            size_hint=(0.10, 0.08), pos_hint={'x': 0.03, 'y': 0.89}
        )
        btn_back.bind(on_press=self.go_back_to_studio)
        self.root.add_widget(btn_back)

        self.root.add_widget(Label(
            text="Add details • 16:9 Full HD", font_size='18sp', bold=True,
            pos_hint={'center_x': 0.5, 'y': 0.92}
        ))

        self.btn_top_export = RoundedBtn(
            text="Export", font_size='15sp', bold=True, bg_color=(1, 0.58, 0, 1), radius=20,
            size_hint=(0.18, 0.075), pos_hint={'x': 0.79, 'y': 0.89}
        )
        self.btn_top_export.bind(on_press=self.start_export_render)
        self.root.add_widget(self.btn_top_export)

        self.preview_box = FloatLayout(size_hint=(0.44, 0.40), pos_hint={'x': 0.05, 'y': 0.36})
        with self.preview_box.canvas.before:
            Color(0.14, 0.14, 0.16, 1)
            self.pv_rect = RoundedRectangle(pos=self.preview_box.pos, size=self.preview_box.size, radius=[12])
        self.preview_box.bind(
            pos=lambda i, v: setattr(self.pv_rect, 'pos', v),
            size=lambda i, v: setattr(self.pv_rect, 'size', v),
        )
        self.preview_img = Image(
            size_hint=(0.96, 0.94), pos_hint={'center_x': 0.5, 'center_y': 0.5},
            allow_stretch=True, keep_ratio=True
        )
        self.preview_box.add_widget(self.preview_img)
        self.root.add_widget(self.preview_box)

        self.btn_preview = RoundedBtn(
            text="Preview Mode", font_size='13sp', bold=True,
            bg_color=(0.18, 0.65, 0.35, 1), radius=14,
            size_hint=(0.44, 0.075), pos_hint={'x': 0.05, 'y': 0.25}
        )
        self.btn_preview.bind(on_press=self.toggle_preview)
        self.root.add_widget(self.btn_preview)

        name_bar = BoxLayout(
            orientation='horizontal', spacing=8, padding=[14, 6],
            size_hint=(0.42, 0.11), pos_hint={'x': 0.53, 'y': 0.66}
        )
        with name_bar.canvas.before:
            Color(0.14, 0.14, 0.16, 1)
            name_bar.r = RoundedRectangle(pos=name_bar.pos, size=name_bar.size, radius=[16])
        name_bar.bind(
            pos=lambda i, v: setattr(name_bar.r, 'pos', v),
            size=lambda i, v: setattr(name_bar.r, 'size', v),
        )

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
            text="Movie Mode\n(Auto-Cut)", font_size='12sp', bold=True,
            bg_color=(0.18, 0.18, 0.22, 1), border_col=(0.4, 0.7, 1, 1), radius=12
        )
        self.btn_mode_movie.bind(on_press=lambda x: self.set_export_style("movie_angles"))

        mode_bar.add_widget(self.btn_mode_normal)
        mode_bar.add_widget(self.btn_mode_movie)
        self.root.add_widget(mode_bar)

        self.lbl_status = Label(
            text="16:9 Full HD • Ready to Export",
            font_size='12sp',
            color=(1, 0.78, 0.35, 1),
            halign='left',
            valign='top',
            size_hint=(0.44, 0.14),
            pos_hint={'x': 0.53, 'y': 0.27},
        )
        self.lbl_status.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], val[1])))
        self.root.add_widget(self.lbl_status)

        self.ready_modal = FloatLayout(size_hint=(0.82, 0.84), pos_hint={'center_x': 0.5, 'y': -2})
        with self.ready_modal.canvas.before:
            Color(0.10, 0.10, 0.12, 0.99)
            self.rm_rect = RoundedRectangle(pos=self.ready_modal.pos, size=self.ready_modal.size, radius=[22])
        self.ready_modal.bind(
            pos=lambda i, v: setattr(self.rm_rect, 'pos', v),
            size=lambda i, v: setattr(self.rm_rect, 'size', v),
        )

        btn_modal_close = RoundedBtn(
            text="X", font_size='16sp', bold=True, bg_color=(0.2, 0.2, 0.24, 1), radius=16,
            size_hint=(0.09, 0.10), pos_hint={'x': 0.88, 'y': 0.86}
        )
        btn_modal_close.bind(on_press=self.close_ready_modal)
        self.ready_modal.add_widget(btn_modal_close)

        self.ready_modal.add_widget(Label(
            text="Your video is ready, save it in your gallery",
            font_size='17sp', bold=True, pos_hint={'center_x': 0.5, 'y': 0.84}
        ))

        self.modal_thumb = Image(
            size_hint=(0.44, 0.44), pos_hint={'center_x': 0.5, 'y': 0.36},
            allow_stretch=True, keep_ratio=True
        )
        self.ready_modal.add_widget(self.modal_thumb)

        self.lbl_modal_title = Label(
            text="My Movie 0", font_size='15sp', bold=True,
            pos_hint={'center_x': 0.5, 'y': 0.28}
        )
        self.ready_modal.add_widget(self.lbl_modal_title)

        btn_share = RoundedBtn(
            text="Folder", font_size='14sp', bold=True,
            bg_color=(0.12, 0.12, 0.14, 1), border_col=(0.95, 0.45, 0.2, 1), radius=20,
            size_hint=(0.26, 0.12), pos_hint={'x': 0.16, 'y': 0.10}
        )
        btn_share.bind(on_press=self.open_video_folder)
        self.ready_modal.add_widget(btn_share)

        self.btn_save_gallery = RoundedBtn(
            text="Save to Gallery", font_size='14sp', bold=True,
            bg_color=(1, 0.58, 0, 1), radius=20,
            size_hint=(0.38, 0.12), pos_hint={'x': 0.46, 'y': 0.10}
        )
        self.btn_save_gallery.bind(on_press=self.save_to_videos_gallery)
        self.ready_modal.add_widget(self.btn_save_gallery)

        self.root.add_widget(self.ready_modal)
        self.add_widget(self.root)

    def _get_export_folder(self):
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
            app = App.get_running_app()
            if app and getattr(app, "user_data_dir", ""):
                candidates.append(os.path.join(app.user_data_dir, "exported_movies"))
            for path in candidates:
                try:
                    os.makedirs(path, exist_ok=True)
                    test_p = os.path.join(path, ".perm_test")
                    with open(test_p, "w", encoding="utf-8") as f:
                        f.write("ok")
                    os.remove(test_p)
                    return path
                except Exception:
                    continue
            app = App.get_running_app()
            if app and getattr(app, "user_data_dir", ""):
                ud = os.path.join(app.user_data_dir, "exported_movies")
                os.makedirs(ud, exist_ok=True)
                return ud
        out_dir = os.path.abspath("media_exports/exports")
        os.makedirs(out_dir, exist_ok=True)
        return out_dir

    def set_export_style(self, style):
        self.export_style = style
        if style == "normal":
            self.btn_mode_normal.set_bg((1, 0.58, 0, 1))
            self.btn_mode_movie.set_bg((0.18, 0.18, 0.22, 1))
            self.lbl_status.text = "As Created • 16:9 Full HD"
        else:
            self.btn_mode_movie.set_bg((0.18, 0.55, 0.95, 1))
            self.btn_mode_normal.set_bg((0.18, 0.18, 0.22, 1))
            self.lbl_status.text = "Movie Mode • Auto-Cut & Speaker Zoom"
        self._refresh_preview_now()

    def _refresh_preview_now(self):
        if not self.frames:
            return
        try:
            os.makedirs("media_exports", exist_ok=True)
            im0 = self._compose_16_9_frame(0, target_w=640, target_h=360)
            im0.save(self._pv_temp_path)
            self.preview_img.source = self._pv_temp_path
            self.preview_img.reload()
            self.modal_thumb.source = self._pv_temp_path
            self.modal_thumb.reload()
        except Exception:
            pass

    def _get_live_frame_for_slot(self, idx, target_char_slot, n_chars):
        if not self.frames:
            return None
        target_cids = self.scene_meta.get("char_ids") or []
        if target_char_slot < len(target_cids):
            want_cid = target_cids[target_char_slot]
            matching = [
                f for f in self.frames
                if isinstance(f, dict) and f.get("char_id") == want_cid and os.path.exists(f.get("path", ""))
            ]
            if matching:
                chosen = matching[idx % len(matching)]
                return PILImage.open(chosen["path"]).convert("RGB")
        item = self.frames[idx % len(self.frames)]
        p = item["path"] if isinstance(item, dict) else item
        return PILImage.open(p).convert("RGB") if p and os.path.exists(p) else None

    def _crop_16_9_focus(self, base_im, focus_slot, n_chars, is_wide, target_w, target_h):
        if base_im is None:
            return PILImage.new("RGB", (target_w, target_h), (14, 15, 20))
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
            bg_p = self.scene_meta.get("bg_path", "")
            if bg_p and os.path.exists(bg_p):
                return PILImage.open(bg_p).convert("RGB").resize((target_w, target_h), PILImage.Resampling.LANCZOS)
            return PILImage.new("RGB", (target_w, target_h), (12, 14, 18))

        if self.export_style == "normal":
            item = self.frames[idx % len(self.frames)]
            p = item["path"] if isinstance(item, dict) else item
            base = PILImage.open(p).convert("RGB") if p and os.path.exists(p) else None
            return self._crop_16_9_focus(base, 0, 1, True, target_w, target_h)

        n_chars = max(2, len(self.scene_meta.get("char_ids") or ["c03_ramu", "c04_sethji"]))
        frames_per_step = 16
        block_size = frames_per_step * 3
        total_cycle = n_chars * block_size
        pos_in_cycle = idx % total_cycle
        speaker_slot = pos_in_cycle // block_size
        step_type = (pos_in_cycle % block_size) // frames_per_step
        listener_slot = (speaker_slot + 1) % n_chars

        if step_type == 0:
            return self._crop_16_9_focus(
                self._get_live_frame_for_slot(idx, speaker_slot, n_chars), speaker_slot, n_chars, False, target_w, target_h
            )
        elif step_type == 1:
            return self._crop_16_9_focus(
                self._get_live_frame_for_slot(idx, listener_slot, n_chars), listener_slot, n_chars, False, target_w, target_h
            )
        else:
            return self._crop_16_9_focus(
                self._get_live_frame_for_slot(idx, speaker_slot, n_chars), speaker_slot, n_chars, True, target_w, target_h
            )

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
            self.lbl_status.text = "No frame found!"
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
        for f in (frames_list or []):
            if isinstance(f, dict) and os.path.exists(f.get("path", "")):
                self.frames.append(f)
            elif isinstance(f, str) and os.path.exists(f):
                self.frames.append({"path": f, "char_id": "c03_ramu", "char_name": "Hero"})
        self.music_on = music_on
        if scene_meta:
            self.scene_meta.update(scene_meta)
        if self.scene_meta.get("movie_mode"):
            self.export_style = "movie_angles"
        self.movie_title_input.text = f"My Movie {self.movie_count}"
        self.set_export_style(self.export_style)
        self.ready_modal.pos_hint = {'center_x': 0.5, 'y': -2}
        self._refresh_preview_now()

    def start_export_render(self, *args):
        self.stop_preview()
        if self.is_rendering or not self.frames:
            return
        self.is_rendering = True
        self.btn_top_export.text = "Exporting..."
        self.lbl_status.text = "Exporting 1920x1080 Full HD..."
        threading.Thread(target=self._render_worker, daemon=True).start()

    def _save_mobile_safe_package(self, out_root, safe_name, total_f, fhd_w, fhd_h):
        proj_dir = os.path.join(out_root, f"{safe_name.replace(' ', '_')}_{int(time.time())}")
        os.makedirs(proj_dir, exist_ok=True)
        saved_list = []
        for idx in range(total_f):
            out_im = self._compose_16_9_frame(idx, target_w=fhd_w, target_h=fhd_h)
            fp = os.path.join(proj_dir, f"frame_{idx + 1:03d}.png")
            out_im.save(fp)
            saved_list.append(os.path.basename(fp))
        manifest_path = os.path.join(proj_dir, "movie_project.json")
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump({
                "title": safe_name,
                "style": self.export_style,
                "resolution": f"{fhd_w}x{fhd_h}",
                "frames": saved_list,
            }, mf, indent=2)
        return proj_dir

    def _render_worker(self):
        try:
            safe_name = "".join(c for c in self.movie_title_input.text if c.isalnum() or c in (" ", "_", "-")).strip()
            if not safe_name:
                safe_name = f"My_Movie_{int(time.time())}"

            export_root = self._get_export_folder()
            temp_dir = os.path.join(export_root, f"_tmp_{int(time.time())}")
            os.makedirs(temp_dir, exist_ok=True)
            out_mp4 = os.path.join(export_root, f"{safe_name.replace(' ', '_')}_1080p.mp4")

            fhd_w, fhd_h = 1920, 1080
            n_chars = max(2, len(self.scene_meta.get("char_ids") or ["c03_ramu", "c04_sethji"]))
            total_f = (n_chars * 48) if self.export_style == "movie_angles" else len(self.frames)

            if ImageSequenceClip is not None:
                norm_paths = []
                for idx in range(total_f):
                    out_im = self._compose_16_9_frame(idx, target_w=fhd_w, target_h=fhd_h)
                    np_path = os.path.join(temp_dir, f"frame_{idx:04d}.png")
                    out_im.save(np_path)
                    norm_paths.append(np_path)

                clip = ImageSequenceClip(norm_paths, fps=30)
                audio_clips = []
                voice_p = os.path.abspath("temp_voice.wav")
                if AudioFileClip is not None and os.path.exists(voice_p) and os.path.getsize(voice_p) > 100:
                    try:
                        vc = AudioFileClip(voice_p)
                        dur = min(clip.duration, vc.duration)
                        if dur > 0:
                            audio_clips.append(vc.subclipped(0, dur))
                    except Exception:
                        pass
                music_p = os.path.abspath("assets/bg_music.mp3")
                if AudioFileClip is not None and self.music_on and os.path.exists(music_p):
                    try:
                        mc = AudioFileClip(music_p)
                        dur = min(clip.duration, mc.duration)
                        if dur > 0:
                            audio_clips.append(mc.subclipped(0, dur).with_volume_scaled(0.25))
                    except Exception:
                        pass

                final_clip = clip.with_audio(CompositeAudioClip(audio_clips)) if (audio_clips and CompositeAudioClip is not None) else clip
                try:
                    final_clip.write_videofile(
                        out_mp4,
                        fps=30,
                        codec="libx264",
                        audio_codec="aac",
                        bitrate="12000k",
                        ffmpeg_params=["-crf", "16", "-pix_fmt", "yuv420p"],
                        logger=None,
                    )
                except Exception:
                    final_clip.write_videofile(out_mp4, fps=30, codec="libx264", audio_codec="aac", logger=None)

                final_clip.close()
                for ac in audio_clips:
                    try:
                        ac.close()
                    except Exception:
                        pass
                clip.close()
                shutil.rmtree(temp_dir, ignore_errors=True)
                self._on_render_done(out_mp4, error_msg="")
            else:
                # Mobile/no-moviepy fallback: save Full HD frames + manifest into phone/device storage
                pkg_dir = self._save_mobile_safe_package(export_root, safe_name, total_f, fhd_w, fhd_h)
                shutil.rmtree(temp_dir, ignore_errors=True)
                self._on_render_done(pkg_dir, error_msg="")
        except Exception as exc:
            try:
                export_root = self._get_export_folder()
                safe_name = "".join(c for c in self.movie_title_input.text if c.isalnum() or c in (" ", "_", "-")).strip() or f"My_Movie_{int(time.time())}"
                pkg_dir = self._save_mobile_safe_package(export_root, safe_name, max(1, len(self.frames)), 1920, 1080)
                self._on_render_done(pkg_dir, error_msg="")
            except Exception:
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
        self.lbl_status.text = f"Saved: {os.path.basename(out_mp4)}"
        self.lbl_modal_title.text = self.movie_title_input.text
        self.btn_save_gallery.text = "Save to Gallery"
        self.ready_modal.pos_hint = {'center_x': 0.5, 'y': 0.08}

    def save_to_videos_gallery(self, *args):
        if self.final_mp4_path and os.path.exists(self.final_mp4_path):
            target_root = self._get_export_folder()
            if os.path.isdir(self.final_mp4_path):
                dst = os.path.join(target_root, os.path.basename(self.final_mp4_path))
                if os.path.abspath(self.final_mp4_path) != os.path.abspath(dst):
                    shutil.copytree(self.final_mp4_path, dst, dirs_exist_ok=True)
            else:
                os.makedirs(target_root, exist_ok=True)
                dst = os.path.join(target_root, os.path.basename(self.final_mp4_path))
                if os.path.abspath(self.final_mp4_path) != os.path.abspath(dst):
                    shutil.copy2(self.final_mp4_path, dst)
            self.btn_save_gallery.text = "Saved!"

    def open_video_folder(self, *args):
        target_dir = os.path.dirname(self.final_mp4_path) if self.final_mp4_path else self._get_export_folder()
        os.makedirs(target_dir, exist_ok=True)
        if os.name == 'nt':
            try:
                os.startfile(target_dir)
            except Exception:
                pass
        else:
            self.lbl_status.text = f"Path: {target_dir}"

    def close_ready_modal(self, *args):
        self.stop_preview()
        self.ready_modal.pos_hint = {'center_x': 0.5, 'y': -2}
        self.manager.current = 'studio'
        
