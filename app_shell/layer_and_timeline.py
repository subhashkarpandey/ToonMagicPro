import os
import time
from kivy.core.audio import SoundLoader
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.clock import Clock

from app_shell.ui_theme import style_focus_shadow_card
from characters.actor_rig import CHAR_DISPLAY_NAMES
from timeline_tools.timeline_manager import TimelineFrameCard, blend_two_frames, split_frame_file

try:
    from PIL import Image as PILImage
except Exception:
    PILImage = None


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


class TimelinePlaybackController:
    """Manages frame capture, Join/Split, layer Z-ordering, and smooth tween playback."""

    def __init__(self, studio):
        self.studio = studio

    def make_frame_card(self, idx, fr, is_selected):
        st = self.studio
        card = TimelineFrameCard(idx=idx, fr_data=fr, is_selected=is_selected, studio=st)
        w = max(112.0, float(fr.get("length_w", 116.0)))
        h = max(54.0, min(64.0, float(st.frame_scroll.height) - 18.0 if st.frame_scroll.height > 40 else 58.0))
        card.size_hint = (None, None)
        card.size = (w, h)
        return card

    def refresh_timeline_strip(self):
        st = self.studio
        st.frame_strip.clear_widgets()
        for idx, fr in enumerate(st.frames):
            st.frame_strip.add_widget(self.make_frame_card(idx, fr, idx == st.selected_frame_idx))
        total_w = 8
        for ch in st.frame_strip.children:
            total_w += ch.width + st.frame_strip.spacing
        st.frame_strip.width = total_w
        if st.bottom_layers_panel.pos_hint['y'] >= 0 and st.bottom_layers_panel.opacity > 0:
            st.refresh_bottom_layers_strip()

    def capture_frame(self):
        st = self.studio
        try:
            st._push_undo_state()
        except Exception:
            pass
        try:
            st._hide_zoom_line()
            st._clear_playback_overlay()
        except Exception:
            pass

        poses_snap = {}
        try:
            poses_snap = st._collect_all_poses()
        except Exception:
            poses_snap = {}

        os.makedirs("temp_frames", exist_ok=True)
        path = os.path.abspath(f"temp_frames/f_{int(time.time() * 1000)}_{len(st.frames)}.png")
        saved_ok = False
        try:
            if PILImage is not None:
                bg_p = st.current_bg_path
                if bg_p and os.path.exists(bg_p):
                    im = PILImage.open(bg_p).convert("RGB").resize((640, 360))
                    im.save(path)
                    saved_ok = True
        except Exception:
            saved_ok = False

        if not saved_ok:
            path = st.current_bg_path or ""

        act_cid = st.active_actor.char_id if st.active_actor else (st.actors[0].char_id if st.actors else "c03_ramu")
        st.frames.append({
            "path": path,
            "char_id": act_cid,
            "char_name": CHAR_DISPLAY_NAMES.get(act_cid, "Hero"),
            "tag": "frame",
            "between_fx": "None",
            "length_w": 116.0,
            "poses": poses_snap,
        })
        st.selected_frame_idx = -1
        try:
            self.refresh_timeline_strip()
        except Exception:
            pass

    def perform_join_between(self, idx):
        st = self.studio
        if len(st.frames) < 2:
            st.timeline_mode = "normal"
            st._sync_js_buttons_visual()
            return
        st._push_undo_state()
        left_i = max(0, min(idx, len(st.frames) - 2))
        f1 = st.frames[left_i]
        f2 = st.frames[left_i + 1]
        if os.path.exists(f1["path"]) and os.path.exists(f2["path"]):
            joined_path = f"temp_f_{int(time.time() * 1000)}_join.png"
            blend_two_frames(f1["path"], f2["path"], joined_path)
            merged_w = min(260.0, float(f1.get("length_w", 116.0)) + float(f2.get("length_w", 116.0)) * 0.5)
            st.frames[left_i:left_i + 2] = [{
                "path": joined_path,
                "char_id": f1["char_id"],
                "char_name": f"{f1['char_name'].split()[0]}+{f2['char_name'].split()[0]}",
                "tag": "joined",
                "between_fx": f2.get("between_fx", "None"),
                "length_w": merged_w,
                "poses": f2.get("poses", f1.get("poses", {})),
            }]
            st.selected_frame_idx = left_i
        st.timeline_mode = "normal"
        st._sync_js_buttons_visual()
        self.refresh_timeline_strip()

    def perform_split_at(self, idx):
        st = self.studio
        if 0 <= idx < len(st.frames):
            st._push_undo_state()
            curr = st.frames[idx]
            if os.path.exists(curr["path"]):
                half_w = max(72.0, float(curr.get("length_w", 116.0)) * 0.5)
                curr["length_w"] = half_w
                split_path = f"temp_f_{int(time.time() * 1000)}_split.png"
                split_frame_file(curr["path"], split_path)
                st.frames.insert(idx + 1, {
                    "path": split_path,
                    "char_id": curr["char_id"],
                    "char_name": curr["char_name"],
                    "tag": "split",
                    "between_fx": "None",
                    "length_w": half_w,
                    "poses": curr.get("poses", {}),
                })
                st.selected_frame_idx = idx + 1
        st.timeline_mode = "normal"
        st._sync_js_buttons_visual()
        self.refresh_timeline_strip()

    def stop_playback(self):
        st = self.studio
        st.is_playing_smooth = False
        Clock.unschedule(self.step_smooth_playback)
        st._clear_playback_overlay()
        st.btn_play.text = "Play"
        st._restore_controls_after_playback()
        for a in st.actors:
            a.layout_parts()

    def start_preview(self):
        st = self.studio
        st._hide_zoom_line()
        if st.is_playing_smooth:
            self.stop_playback()
            return
        if not st.frames:
            return

        if st.last_voice_path and os.path.exists(st.last_voice_path):
            try:
                snd = SoundLoader.load(st.last_voice_path)
                if snd:
                    snd.play()
            except Exception:
                pass

        for a in st.actors:
            a.edit_mode = False
            a.is_selected = False
            a.live_action = "Stop Action"
            a.layout_parts()

        st._hide_all_controls_for_playback()
        st.is_playing_smooth = True
        st.btn_play.text = "Stop"
        st._play_sub_step = 0
        st._play_total_sub_steps = 16

        if 0 <= st.selected_frame_idx < len(st.frames):
            st._play_pair_idx = st.selected_frame_idx
            st._play_end_idx = st.selected_frame_idx
        else:
            st._play_pair_idx = 0
            st._play_end_idx = len(st.frames) - 1

        st._show_frame_on_stage(st._play_pair_idx)
        Clock.schedule_interval(self.step_smooth_playback, 0.04)

    def apply_tween_step(self):
        st = self.studio
        if st._play_pair_idx >= st._play_end_idx or st._play_pair_idx >= len(st.frames) - 1:
            return
        fr_a = st.frames[st._play_pair_idx]
        fr_b = st.frames[st._play_pair_idx + 1]
        raw_t = st._play_sub_step / float(max(1, st._play_total_sub_steps))
        t = raw_t * raw_t * (3.0 - 2.0 * raw_t)
        for a in st.actors:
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
                    st._apply_directional_tilt_mirror(a, dx_step)
                a.layout_parts()
            elif snap_b:
                a.apply_pose_snapshot(snap_b)

    def step_smooth_playback(self, dt):
        st = self.studio
        if not st.is_playing_smooth or not st.frames:
            self.stop_playback()
            return

        if st._play_pair_idx == st._play_end_idx:
            st._show_frame_on_stage(st._play_pair_idx)
            st._play_sub_step += 1
            if st._play_sub_step > st._play_total_sub_steps:
                self.stop_playback()
                self.refresh_timeline_strip()
            return

        self.apply_tween_step()
        st._play_sub_step += 1
        if st._play_sub_step > st._play_total_sub_steps:
            st._play_sub_step = 0
            if st._play_pair_idx + 1 >= st._play_end_idx:
                end_fr = st.frames[min(st._play_end_idx, len(st.frames) - 1)]
                st._restore_all_poses(end_fr.get("poses", {}))
                self.stop_playback()
                self.refresh_timeline_strip()
                return
            st._play_pair_idx += 1
            
