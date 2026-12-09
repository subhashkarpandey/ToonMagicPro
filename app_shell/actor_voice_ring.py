import os
import time
from kivy.core.audio import SoundLoader
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.button import Button
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.clock import Clock

from media_exports.export_engine import RoundedBtn
from characters.actor_rig import VOICE_PROFILES
from app_shell.studio_buttons import ProPngButton, PNG_BTN_DIR


def _make_ring_action_btn(btn_key, text, font_size, bg_color, radius):
    n_path = os.path.join(PNG_BTN_DIR, f"btn_{btn_key}_normal.png")
    p_path = os.path.join(PNG_BTN_DIR, f"btn_{btn_key}_pressed.png")
    if os.path.exists(n_path) and os.path.exists(p_path):
        return ProPngButton(btn_key=btn_key)
    return RoundedBtn(text=text, font_size=font_size, bold=True, bg_color=bg_color, radius=radius)


class CharacterVoiceRingOverlay(FloatLayout):
    """Hold-to-record circular button with anti-clockwise thin blue ring, double-click move, and post-record panel."""

    def __init__(self, studio, **kwargs):
        super().__init__(**kwargs)
        self.studio = studio
        self.size_hint = (None, None)
        self.size = (236, 84)
        self.pos = (-999, -999)
        self.opacity = 0
        self.disabled = True

        self._ring_phase = 0.0
        self._holding = False
        self._hold_trigger_ev = None
        self._move_mode_active = False
        self._dragging = False
        self._last_tap_time = 0.0
        self._down_pos = (0.0, 0.0)
        self._orig_pos = (0.0, 0.0)
        self._preview_sound = None
        self._show_post_controls = False

        self.ring_btn_box = FloatLayout(size_hint=(None, None), size=(68, 68), pos=(8, 8))
        self.ring_btn_box.bind(pos=self._redraw_ring, size=self._redraw_ring)

        char_img = self._get_active_char_image()
        self.char_logo = Image(
            source=char_img,
            size_hint=(None, None),
            size=(52, 52),
            pos=(16, 16),
            allow_stretch=True,
            keep_ratio=True,
        )
        self.ring_btn_touch = Button(
            text="",
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0),
            size_hint=(None, None),
            size=(68, 68),
            pos=(8, 8),
        )
        self.ring_btn_touch.bind(
            on_touch_down=self._on_ring_touch_down,
            on_touch_move=self._on_ring_touch_move,
            on_touch_up=self._on_ring_touch_up,
        )

        self.side_bar = BoxLayout(
            orientation="horizontal",
            spacing=5,
            padding=[6, 4],
            size_hint=(None, None),
            size=(154, 40),
            pos=(80, 22),
            opacity=0,
            disabled=True,
        )
        self.side_bar.bind(pos=self._redraw_side_border, size=self._redraw_side_border)

        self.btn_listen = _make_ring_action_btn("play", "Play", "9sp", (0.18, 0.55, 0.88, 0.88), 14)
        self.btn_listen.bind(on_press=self._on_listen_voice)

        self.btn_voice_edit = _make_ring_action_btn("voice", "Voice", "9sp", (0.55, 0.30, 0.78, 0.88), 14)
        self.btn_voice_edit.bind(on_press=self._on_cycle_voice)

        self.btn_ok = RoundedBtn(
            text="OK", font_size="9sp", bold=True,
            bg_color=(0.18, 0.68, 0.36, 0.88), radius=14
        )
        self.btn_ok.bind(on_press=self._on_confirm_voice)

        self.btn_cancel = RoundedBtn(
            text="X", font_size="10sp", bold=True,
            bg_color=(0.85, 0.25, 0.25, 0.88), radius=14
        )
        self.btn_cancel.bind(on_press=self._on_cancel_voice)

        for b in (self.btn_listen, self.btn_voice_edit, self.btn_ok, self.btn_cancel):
            self.side_bar.add_widget(b)

        self.add_widget(self.ring_btn_box)
        self.add_widget(self.char_logo)
        self.add_widget(self.side_bar)
        self.add_widget(self.ring_btn_touch)

        self.bind(pos=self._sync_children_pos, size=self._sync_children_pos)
        Clock.schedule_interval(self._tick_ring_light, 0.05)

    def _set_post_controls_visible(self, visible):
        self._show_post_controls = bool(visible)
        self.side_bar.opacity = 1.0 if self._show_post_controls else 0.0
        self.side_bar.disabled = not self._show_post_controls
        self._redraw_side_border()

    def _redraw_side_border(self, *args):
        self.side_bar.canvas.before.clear()
        if not self._show_post_controls:
            return
        with self.side_bar.canvas.before:
            Color(0.10, 0.12, 0.16, 0.22)
            RoundedRectangle(pos=self.side_bar.pos, size=self.side_bar.size, radius=[16])
            Color(0.45, 0.82, 1.0, 0.45)
            Line(
                rounded_rectangle=(
                    self.side_bar.x, self.side_bar.y,
                    self.side_bar.width, self.side_bar.height, 16
                ),
                width=1.2,
            )

    def _get_active_char_image(self):
        actor = self.studio.active_actor or (self.studio.actors[0] if self.studio.actors else None)
        if actor:
            p = f"assets/{actor.char_id}_{actor.mood}.png"
            if os.path.exists(p):
                return p
            p2 = f"assets/{actor.char_id}_happy.png"
            if os.path.exists(p2):
                return p2
        return "assets/c03_ramu_happy.png"

    def _sync_children_pos(self, *args):
        ox, oy = self.x, self.y
        self.ring_btn_box.pos = (ox + 8, oy + 8)
        self.char_logo.pos = (ox + 16, oy + 16)
        self.ring_btn_touch.pos = (ox + 8, oy + 8)
        self.side_bar.pos = (ox + 80, oy + 22)
        self._redraw_ring()
        self._redraw_side_border()

    def attach_to_active_actor(self):
        actor = self.studio.active_actor or (self.studio.actors[0] if self.studio.actors else None)
        if not actor:
            self.hide_ring()
            return
        self.char_logo.source = self._get_active_char_image()
        self.char_logo.reload()
        if hasattr(self.btn_voice_edit, "text"):
            vname = VOICE_PROFILES[actor.voice_idx][0] if VOICE_PROFILES else "Ladka"
            self.btn_voice_edit.text = vname[:6]
        self._set_post_controls_visible(False)

        st = self.studio
        target_x = max(st.stage.x + 12, min(st.stage.right - self.width - 12, actor.center_x - 42))
        target_y = max(st.stage.y + 80, min(st.stage.top - self.height - 55, actor.top + 8))
        self.pos = (target_x, target_y)
        self.opacity = 1
        self.disabled = False
        self._sync_children_pos()

    def hide_ring(self):
        if self._hold_trigger_ev is not None:
            self._hold_trigger_ev.cancel()
            self._hold_trigger_ev = None
        self._holding = False
        self._move_mode_active = False
        self._dragging = False
        self._ring_phase = 0.0
        self._set_post_controls_visible(False)
        self.opacity = 0
        self.disabled = True
        self.pos = (-999, -999)
        self._redraw_ring()

    def _redraw_ring(self, *args):
        self.ring_btn_box.canvas.clear()
        cx = self.ring_btn_box.x + self.ring_btn_box.width * 0.5
        cy = self.ring_btn_box.y + self.ring_btn_box.height * 0.5
        r = min(self.ring_btn_box.width, self.ring_btn_box.height) * 0.5 - 2.0
        with self.ring_btn_box.canvas:
            Color(0.10, 0.11, 0.14, 0.92)
            Ellipse(pos=(cx - r, cy - r), size=(r * 2, r * 2))

            if self._holding:
                shades = [
                    (0.12, 0.52, 1.00, 1.0),
                    (0.05, 0.78, 1.00, 1.0),
                    (0.30, 0.90, 1.00, 1.0),
                    (0.08, 0.60, 0.96, 1.0),
                ]
                seg_span = 84.0
                for idx, col in enumerate(shades):
                    a1 = (self._ring_phase + idx * 90.0) % 360.0
                    a2 = a1 + seg_span
                    Color(*col)
                    Line(circle=(cx, cy, r + 1.2, a1, a2), width=1.8, cap="round")
            elif self._move_mode_active:
                Color(1.0, 0.72, 0.15, 0.85)
                Line(circle=(cx, cy, r + 1.0, 0, 360), width=1.4)
            else:
                Color(0.32, 0.68, 1.0, 0.65)
                Line(circle=(cx, cy, r, 0, 360), width=1.2)

    def _tick_ring_light(self, dt):
        if not self._holding:
            return
        self._ring_phase = (self._ring_phase - 14.0) % 360.0
        self._redraw_ring()

    def _begin_hold_recording(self, dt):
        self._hold_trigger_ev = None
        if self._move_mode_active or self._dragging:
            return
        actor = self.studio.active_actor or (self.studio.actors[0] if self.studio.actors else None)
        if actor:
            self._holding = True
            self._redraw_ring()
            self.studio.start_hold_mic(actor)

    def _on_ring_touch_down(self, instance, touch):
        if not self.ring_btn_touch.collide_point(*touch.pos):
            return False
        touch.grab(self.ring_btn_touch)
        now = time.time()
        dt_tap = now - self._last_tap_time
        self._last_tap_time = now

        self._down_pos = (float(touch.x), float(touch.y))
        self._orig_pos = (float(self.x), float(self.y))
        self._set_post_controls_visible(False)

        if self._hold_trigger_ev is not None:
            self._hold_trigger_ev.cancel()
            self._hold_trigger_ev = None

        if getattr(touch, "is_double_tap", False) or (0.0 < dt_tap <= 0.36):
            self._move_mode_active = True
            self._dragging = True
            self._redraw_ring()
            return True

        self._move_mode_active = False
        self._dragging = False
        self._hold_trigger_ev = Clock.schedule_once(self._begin_hold_recording, 0.18)
        return True

    def _on_ring_touch_move(self, instance, touch):
        if touch.grab_current is not self.ring_btn_touch:
            return False
        if not self._move_mode_active:
            return True
        dx = float(touch.x) - self._down_pos[0]
        dy = float(touch.y) - self._down_pos[1]
        st = self.studio
        nx = max(st.stage.x, min(st.stage.right - self.width, self._orig_pos[0] + dx))
        ny = max(st.stage.y, min(st.stage.top - self.height, self._orig_pos[1] + dy))
        self.pos = (nx, ny)
        self._sync_children_pos()
        return True

    def _on_ring_touch_up(self, instance, touch):
        if touch.grab_current is not self.ring_btn_touch:
            return False
        touch.ungrab(self.ring_btn_touch)

        if self._hold_trigger_ev is not None:
            self._hold_trigger_ev.cancel()
            self._hold_trigger_ev = None

        if self._move_mode_active:
            self._move_mode_active = False
            self._dragging = False
            self._redraw_ring()
            return True

        if self._holding:
            self._holding = False
            self._redraw_ring()
            actor = self.studio.active_actor or (self.studio.actors[0] if self.studio.actors else None)
            if actor:
                self.studio.stop_hold_mic(actor)
            self._set_post_controls_visible(True)
        return True

    def _on_listen_voice(self, *args):
        vp = self.studio.last_voice_path
        if vp and os.path.exists(vp):
            try:
                if self._preview_sound:
                    self._preview_sound.stop()
                snd = SoundLoader.load(vp)
                if snd:
                    self._preview_sound = snd
                    snd.play()
            except Exception:
                pass

    def _on_cycle_voice(self, *args):
        actor = self.studio.active_actor or (self.studio.actors[0] if self.studio.actors else None)
        if not actor or not VOICE_PROFILES:
            return
        self.studio.cycle_voice_profile()
        if hasattr(self.btn_voice_edit, "text"):
            vname = VOICE_PROFILES[actor.voice_idx][0]
            self.btn_voice_edit.text = vname[:6]
        st = self.studio
        if st.audio_chunks:
            st.voice_engine.process_audio()
            self._on_listen_voice()

    def _on_confirm_voice(self, *args):
        self._set_post_controls_visible(False)
        self.studio._push_undo_state()
        self.studio._schedule_autosave_draft()

    def _on_cancel_voice(self, *args):
        self._set_post_controls_visible(False)
        st = self.studio
        st.audio_chunks = []
        st.last_voice_path = ""
        if st.dialogue_timeline:
            st.dialogue_timeline.pop()
        if os.path.exists("temp_voice.wav"):
            try:
                os.remove("temp_voice.wav")
            except Exception:
                pass
            
