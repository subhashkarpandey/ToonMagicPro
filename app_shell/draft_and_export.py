import os
import json
import shutil
import subprocess
import time
import numpy as np
from kivy.app import App
from kivy.utils import platform
from kivy.graphics import Fbo, ClearColor, ClearBuffers, Scale, Translate
from app_shell.ui_theme import ensure_android_permissions

AUTOSAVE_DRAFT_FILE = os.path.abspath("autosave_draft.json")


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
    
