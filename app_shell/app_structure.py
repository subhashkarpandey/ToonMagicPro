import os
import json
import time
from kivy.app import App
from kivy.core.window import Window
from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.clock import Clock

from characters.actor_rig import CHAR_DISPLAY_NAMES, VOICE_PROFILES
from app_shell.ui_theme import (
    ClippedStage, ensure_android_permissions, attach_blur_wallpaper_bg,
    apply_movie_orientation, pick_file_safe, attach_full_screen_root
)
from app_shell.audio_lipsync import write_wav_safe, VoiceAndLipSyncEngine
from app_shell.draft_and_export import (
    AUTOSAVE_DRAFT_FILE, AutoCameraDirector, export_clean_full_hd,
    get_customer_export_dir, save_unlimited_movie_package
)
from app_shell.layer_and_timeline import DraggableLayerSlot, TimelinePlaybackController
from app_shell.studio_buttons import FRAME_BETWEEN_EFFECTS, build_studio_ui_widgets
from app_shell.studio_controls import StudioControlsManager
from app_shell.stage_and_bg import StageAndBgManager
try:
    from app_shell.actor_voice_ring import CharacterVoiceRingOverlay
except Exception:
    CharacterVoiceRingOverlay = None
from app_shell.home_and_profile import SplashScreen, ProfileScreen, HomeScreen, CreateNewScreen
from app_shell.selectors import BgSelectScreen, CharSelectScreen


class StudioScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.actors, self.scene_props, self.layer_items, self.frames = [], [], [], []
        self.active_actor, self.selected_frame_idx = None, -1
        self.undo_history, self.redo_history = [], []
        self._is_restoring_undo = self._is_exporting_now = self.is_recording = False
        self.audio_chunks, self.current_volume, self.music_on, self.sample_rate = [], 0.0, True, 44100
        self.last_voice_path, self.dialogue_timeline = "", []
        self._rec_start_clock, self._scene_start_clock = 0.0, time.time()
        self.current_bg_path, self.current_bg_name, self.bg_pan_offset = "", "", 0.0
        self._projects_by_mode, self._active_aspect_key = {}, "portrait"
        self.active_vfx, self.vfx_particles, self.timeline_mode = "None (Clear)", [], "normal"
        self._js_buttons_hidden, self._last_js_zone_tap, self._hidden_during_play = False, 0.0, []
        self.is_playing_smooth, self._play_pair_idx, self._play_end_idx = False, 0, 0
        self._play_sub_step, self._play_total_sub_steps = 0, 16

        self.voice_engine = VoiceAndLipSyncEngine(self)
        self.timeline_ctrl = TimelinePlaybackController(self)
        self.ctrl = StudioControlsManager(self)
        self.stage_mgr = StageAndBgManager(self)

        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)
        self.stage = ClippedStage(size_hint=(1, 1), pos_hint={'x': 0, 'y': 0})
        self.stage.bind(on_touch_down=self._on_stage_touch_down, on_touch_move=self._on_stage_touch_move, on_touch_up=self._on_stage_touch_up)
        self.root.add_widget(self.stage)
        self.speech_bubble = Label(text="", font_size='12sp', bold=True, color=(1, 1, 1, 1), size_hint=(0.88, 0.14), pos_hint={'center_x': 0.5, 'y': 0.80})
        self.stage.add_widget(self.speech_bubble)
        self.vfx_layer = ClippedStage(size_hint=(1, 1), pos_hint={'x': 0, 'y': 0})
        self.root.add_widget(self.vfx_layer)
        Clock.schedule_interval(lambda dt: self.ctrl.animate_vfx(dt), 0.08)
        self.border_masks = FloatLayout(size_hint=(1, 1), pos_hint={'x': 0, 'y': 0})
        self.border_masks.bind(pos=lambda *a: self.border_masks.canvas.clear(), size=lambda *a: self.border_masks.canvas.clear())
        self.root.add_widget(self.border_masks)
        Window.bind(size=self._on_window_resized_sync)
        build_studio_ui_widgets(self)
        self.voice_ring = CharacterVoiceRingOverlay(self) if CharacterVoiceRingOverlay else None
        if self.voice_ring:
            self.root.add_widget(self.voice_ring)
        self.current_lib_cat = "stickers"
        self.add_widget(self.root)

    def _ensure_studio_ui_visible(self): self.ctrl.ensure_ui_visible()
    def on_enter(self): self.ctrl.ensure_ui_visible(); self.stage_mgr.sync_bg_box_aspect()
    def _set_js_buttons_visibility(self, hidden):
        self._js_buttons_hidden = bool(hidden)
        for b in (self.btn_join, self.btn_split, self.btn_between_fx):
            b.opacity, b.disabled = (0.0 if hidden else 1.0), hidden

    def _on_timeline_panel_touch_down(self, instance, touch):
        if touch.y > (self.timeline_panel.y + self.timeline_panel.height * 0.45): return False
        now, dt_tap = time.time(), time.time() - self._last_js_zone_tap
        self._last_js_zone_tap = now
        if getattr(touch, "is_double_tap", False) or (0.0 < dt_tap <= 0.36):
            self._set_js_buttons_visibility(not self._js_buttons_hidden); return True
        return False

    def _get_all_ui_chrome_widgets(self):
        ws = [ch for ch in self.root.children if ch is not self.stage] + [
            self.top_quick_bar, self.top_export_bar, self.btn_export, self.left_rail, self.right_rail,
            self.timeline_panel, self.bottom_layers_panel, self.edit_panel, self.zoom_line,
            self.dialogue_box, self.border_masks, self.vfx_layer, self.lbl_edit_header]
        return ws

    def _hide_all_controls_for_playback(self):
        self.ctrl.hide_all_controls_for_playback()
        if getattr(self, "voice_ring", None): self.voice_ring.hide_ring()

    def _restore_controls_after_playback(self): self.ctrl.restore_controls_after_playback()
    def _apply_directional_tilt_mirror(self, actor, dx): self.stage_mgr.apply_directional_tilt_mirror(actor, dx)

    def _on_stage_touch_down(self, instance, touch):
        if self.bottom_layers_panel.pos_hint['y'] >= 0 and self.bottom_layers_panel.opacity > 0: self.hide_bottom_layers_panel()
        if not self.stage.collide_point(*touch.pos): return False
        self._push_undo_state()
        for a in reversed(self.actors):
            if a.collide_point(*touch.pos):
                touch.ud.update({'touched_actor': a, 'was_editing': bool(a.edit_mode), 'down_pos': tuple(touch.pos), 'last_x': float(touch.x)})
                return False
        touch.ud.update({'panning_bg': True, 'last_x': float(touch.x)})
        if self.edit_panel.pos_hint['y'] >= 0 and self.edit_panel.opacity > 0: self.exit_edit_mode()
        return False

    def _on_stage_touch_move(self, instance, touch):
        actor = touch.ud.get('touched_actor')
        if actor is not None:
            dx = float(touch.x) - float(touch.ud.get('last_x', touch.x))
            touch.ud['last_x'] = float(touch.x)
            self._apply_directional_tilt_mirror(actor, dx)
            if getattr(self, "voice_ring", None): self.voice_ring.attach_to_active_actor()
        elif touch.ud.get('panning_bg'):
            dx = float(touch.x) - float(touch.ud.get('last_x', touch.x))
            touch.ud['last_x'] = float(touch.x)
            self.bg_pan_offset += dx
            self.stage_mgr.sync_bg_box_aspect()
        return False

    def _on_stage_touch_up(self, instance, touch):
        actor = touch.ud.get('touched_actor')
        if actor is not None:
            dx, dy = abs(touch.x - touch.ud.get('down_pos', (0, 0))[0]), abs(touch.y - touch.ud.get('down_pos', (0, 0))[1])
            if dx < 10 and dy < 10 and touch.ud.get('was_editing'): Clock.schedule_once(lambda dt: self.exit_edit_mode(), 0.02)
            self._schedule_autosave_draft()
        return False

    def _get_open_ui_overlay(self):
        for name, w in [("lib_popup", self.lib_popup), ("add_item_popup", self.add_item_popup), ("between_fx_popup", self.between_fx_popup), ("export_mode_popup", self.export_mode_popup)]:
            if w.pos_hint['y'] > 0: return name
        if self.bottom_layers_panel.pos_hint['y'] >= 0 and self.bottom_layers_panel.opacity > 0: return "bottom_layers_panel"
        if self.edit_panel.pos_hint['y'] >= 0 and self.edit_panel.opacity > 0: return "edit_panel"
        return ""

    def _close_ui_overlay(self, name):
        actions = {"lib_popup": self.close_library_browser, "between_fx_popup": self.hide_between_fx_popup, "bottom_layers_panel": self.hide_bottom_layers_panel, "edit_panel": self.exit_edit_mode}
        if name in actions: actions[name]()
        elif name in ("add_item_popup", "export_mode_popup"): getattr(self, name).pos_hint = {'center_x': 0.5, 'y': -2}

    def _reopen_ui_overlay(self, name):
        self._hide_all_popups(); self._hide_all_bottom_panels()
        pos_map = {"add_item_popup": 0.32, "between_fx_popup": 0.35, "export_mode_popup": 0.42}
        if name in pos_map: getattr(self, name).pos_hint = {'center_x': 0.5, 'y': pos_map[name]}
        elif name == "lib_popup": self.ctrl.open_library_browser(self.current_lib_cat)
        elif name == "bottom_layers_panel": self.toggle_bottom_layers_panel()
        elif name == "edit_panel" and self.active_actor: self.select_actor(self.active_actor, enter_edit=True)

    def _push_undo_state(self):
        if self._is_restoring_undo: return
        self.undo_history.append(self.ctrl.capture_snapshot())
        if len(self.undo_history) > 60: self.undo_history.pop(0)
        self.redo_history.clear(); self._schedule_autosave_draft()

    def _schedule_autosave_draft(self): Clock.unschedule(self._save_autosave_draft_now); Clock.schedule_once(self._save_autosave_draft_now, 0.35)
    def _save_autosave_draft_now(self, *args):
        try:
            with open(AUTOSAVE_DRAFT_FILE, "w", encoding="utf-8") as f: json.dump(self.ctrl.capture_snapshot(), f, ensure_ascii=False, indent=2)
        except Exception: pass
    def _clear_autosave_draft(self):
        Clock.unschedule(self._save_autosave_draft_now)
        try:
            if os.path.exists(AUTOSAVE_DRAFT_FILE): os.remove(AUTOSAVE_DRAFT_FILE)
        except Exception: pass

    def _clear_stage_entities_only(self):
        for a in list(self.actors):
            if a.parent is self.stage: self.stage.remove_widget(a)
        for p in list(self.scene_props):
            w = p.get("widget") if isinstance(p, dict) else None
            if w is not None and w.parent is self.stage: self.stage.remove_widget(w)
        if getattr(self, "stage_bg_img", None) is not None and self.stage_bg_img.parent is self.stage: self.stage.remove_widget(self.stage_bg_img)
        self.actors.clear(); self.scene_props.clear(); self.layer_items.clear(); self.active_actor = None; self.stage_bg_img = None

    def setup_blank_scene(self):
        self._hide_zoom_line(); self._clear_playback_overlay()
        if getattr(self, "voice_ring", None): self.voice_ring.hide_ring()
        self.dialogue_timeline, self.undo_history, self.redo_history = [], [], []
        self._scene_start_clock, self.current_bg_path, self.current_bg_name, self.bg_pan_offset = time.time(), "", "", 0.0
        mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        self._active_aspect_key = mode
        try: apply_movie_orientation(mode)
        except Exception: pass
        self._clear_stage_entities_only(); self.frames.clear(); self.selected_frame_idx = -1; self.timeline_mode = "normal"
        self._sync_js_buttons_visual(); self.refresh_timeline_strip(); self._apply_studio_layout_for_mode(mode)
        if getattr(self, "speech_bubble", None) is None:
            self.speech_bubble = Label(text="", font_size='12sp', bold=True, color=(1, 1, 1, 1), size_hint=(0.88, 0.14), pos_hint={'center_x': 0.5, 'y': 0.80})
            self.stage.add_widget(self.speech_bubble)
        else:
            self.speech_bubble.text = ""
            if self.speech_bubble.parent is not self.stage: self.stage.add_widget(self.speech_bubble)
        self.exit_edit_mode(); self._ensure_studio_ui_visible()

    def load_draft_data(self, data):
        self.setup_blank_scene(); self._is_restoring_undo = True
        try:
            self.bg_pan_offset = float(data.get("bg_pan_offset", 0.0))
            if data.get("bg_path") and os.path.exists(data["bg_path"]): self.change_stage_background(data["bg_path"])
            if data.get("char_ids"): self.update_stage_characters(data["char_ids"])
            self._restore_all_poses(data.get("poses") or {})
            if getattr(self, "speech_bubble", None): self.speech_bubble.text = data.get("dialogue_text", "")
            self.frames, self.dialogue_timeline = data.get("frames") or [], data.get("dialogue_timeline") or []
            self.refresh_timeline_strip()
        finally: self._is_restoring_undo = False

    def undo_last_action(self, *args):
        open_ui = self._get_open_ui_overlay()
        if open_ui: self._close_ui_overlay(open_ui); self.redo_history.append({"kind": "ui", "name": open_ui}); return
        if not self.undo_history: return
        curr = self.ctrl.capture_snapshot(); prev = self.undo_history.pop()
        self.redo_history.append({"kind": "state", "snap": curr}); self.ctrl.apply_snapshot(prev)

    def redo_last_action(self, *args):
        if not self.redo_history: return
        item = self.redo_history.pop()
        if item.get("kind") == "ui": self._reopen_ui_overlay(item.get("name", "")); return
        if item.get("snap"): self.undo_history.append(self.ctrl.capture_snapshot()); self.ctrl.apply_snapshot(item["snap"])

    def toggle_export_mode_popup(self, *args):
        if self.export_mode_popup.pos_hint['y'] > 0: self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        else: self._hide_all_popups(); self.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': 0.42}

    def run_clean_export(self, movie_mode=True): self.ctrl.run_clean_export(movie_mode=movie_mode)
    def _on_window_resized_sync(self, *args):
        if self.manager and self.manager.current == 'studio':
            self.stage_mgr.sync_bg_box_aspect(); self.stage_mgr.reposition_actors()
            if getattr(self, "voice_ring", None) and self.voice_ring.opacity > 0: self.voice_ring.attach_to_active_actor()

    def _register_layer_item(self, kind, label, thumb_path, actor_ref=None, prop_ref=None):
        entry = {"kind": kind, "label": label, "thumb": thumb_path, "start_frame": max(0, len(self.frames)), "actor": actor_ref, "prop": prop_ref}
        if kind == "bg":
            self.layer_items = [it for it in self.layer_items if it["kind"] != "bg"] + [entry]
        else:
            bgs = [it for it in self.layer_items if it["kind"] == "bg"]
            self.layer_items = [it for it in self.layer_items if it["kind"] != "bg"] + [entry] + bgs
        self._apply_layer_z_order()

    def swap_layer_slots(self, idx_a, idx_b):
        if not (0 <= idx_a < len(self.layer_items) and 0 <= idx_b < len(self.layer_items)) or idx_a == idx_b:
            self.refresh_bottom_layers_strip(); return
        self._push_undo_state()
        self.layer_items[idx_a], self.layer_items[idx_b] = self.layer_items[idx_b], self.layer_items[idx_a]
        self._apply_layer_z_order(); self.refresh_bottom_layers_strip()

    def _apply_layer_z_order(self):
        ordered = []
        for item in reversed(self.layer_items):
            w = getattr(self, "stage_bg_img", None) if item["kind"] == "bg" else (item.get("actor") if item["kind"] == "actor" else (item.get("prop") or {}).get("widget"))
            if w is not None and w.parent is self.stage and w not in ordered: ordered.append(w)
        for w in ordered: self.stage.remove_widget(w); self.stage.add_widget(w)
        if getattr(self, "speech_bubble", None) is not None and self.speech_bubble.parent is self.stage:
            self.stage.remove_widget(self.speech_bubble); self.stage.add_widget(self.speech_bubble)

    def go_back_to_home(self, *args):
        if self.current_bg_path or self.actors or self.frames: self._save_autosave_draft_now()
        App.get_running_app().movie_mode = "portrait"; apply_movie_orientation("portrait"); self.manager.current = 'home'

    def toggle_aspect_ratio(self, *args): self.ctrl.toggle_aspect_ratio()

    def _apply_studio_layout_for_mode(self, mode):
        self.stage.size_hint, self.stage.pos_hint = (1, 1), {'x': 0, 'y': 0}
        self.vfx_layer.size_hint, self.vfx_layer.pos_hint = (1, 1), {'x': 0, 'y': 0}
        if mode == "landscape":
            self.btn_ratio_toggle.text, self.btn_ratio_toggle.size = "16:9", (54, 42)
            self.top_quick_bar.size, self.top_quick_bar.pos_hint = (56, 46), {'x': 0.015, 'top': 0.985}
            self.top_export_bar.size, self.top_export_bar.pos_hint = (144, 42), {'right': 0.988, 'top': 0.985}
            self.left_rail.pos_hint = {'x': 0.015, 'top': 0.875}
            self.right_rail.pos_hint = {'right': 0.988, 'top': 0.875}
        else:
            self.btn_ratio_toggle.text, self.btn_ratio_toggle.size = "9:16", (46, 46)
            self.top_quick_bar.size, self.top_quick_bar.pos_hint = (56, 48), {'x': 0.015, 'top': 0.992}
            self.top_export_bar.size, self.top_export_bar.pos_hint = (136, 46), {'right': 0.985, 'top': 0.990}
            self.left_rail.pos_hint = {'x': 0.015, 'top': 0.925}
            self.right_rail.pos_hint = {'right': 0.985, 'top': 0.895}
        self.stage_mgr.sync_bg_box_aspect(); self.stage_mgr.reposition_actors()

    def change_stage_background(self, bg_file): self.stage_mgr.change_background(bg_file)
    def update_stage_characters(self, char_list): self.stage_mgr.update_characters(char_list)

    def _on_mic_btn_down(self, *args):
        ensure_android_permissions(); target = self.active_actor or (self.actors[0] if self.actors else None)
        if target: self.start_hold_mic(target)

    def _on_mic_btn_up(self, *args):
        target = self.active_actor or (self.actors[0] if self.actors else None)
        if target: self.stop_hold_mic(target)

    def hide_between_fx_popup(self, *args): self.between_fx_popup.pos_hint = {'center_x': 0.5, 'y': -2}
    def toggle_between_fx_popup(self, *args):
        if self.between_fx_popup.pos_hint['y'] > 0: self.hide_between_fx_popup()
        else: self._hide_all_popups(); self.between_fx_popup.pos_hint = {'center_x': 0.5, 'y': 0.35}

    def apply_between_frame_fx(self, fx_name):
        self._push_undo_state(); self.hide_between_fx_popup()
        if not self.frames: return
        idx = self.selected_frame_idx if 0 <= self.selected_frame_idx < len(self.frames) else len(self.frames) - 1
        self.frames[idx]["between_fx"] = fx_name
        self.select_timeline_frame(idx + 1 if idx + 1 < len(self.frames) else idx)
        if fx_name == "Flash Cut": self.set_screen_vfx("Lightning Flash")
        elif fx_name == "Zoom In":
            for a in self.actors: a.scale_val = min(2.4, a.scale_val + 0.15); a._clamp_to_parent(); a.layout_parts()
        elif fx_name == "Shake Hit": self.set_screen_vfx("Camera Shake")
        elif fx_name == "Fade Cross": self.set_screen_vfx("Soft Glow")
        elif fx_name == "Slide Left": self.set_screen_vfx("Speed Lines")
        else: self.set_screen_vfx("None (Clear)")

    def _sync_js_buttons_visual(self):
        self.btn_join.set_bg((1, 0.58, 0, 1) if self.timeline_mode == "join_armed" else (0.14, 0.14, 0.17, 0.90))
        self.btn_split.set_bg((0.20, 0.55, 0.95, 1) if self.timeline_mode == "split" else (0.14, 0.14, 0.17, 0.90))

    def arm_join_mode(self, *args): self.timeline_mode = "normal" if self.timeline_mode == "join_armed" else "join_armed"; self._sync_js_buttons_visual()
    def arm_split_mode(self, *args): self.timeline_mode = "normal" if self.timeline_mode == "split" else "split"; self._sync_js_buttons_visual()
    def perform_join_between(self, idx): self.timeline_ctrl.perform_join_between(idx)
    def perform_split_at(self, idx): self.timeline_ctrl.perform_split_at(idx)

    def _hide_zoom_line(self): self.zoom_line.opacity, self.zoom_line.pos = 0, (-999, -999)
    def toggle_zoom_line(self, *args):
        if not self.active_actor: return
        if self.zoom_line.opacity > 0: self._hide_zoom_line()
        else:
            self._push_undo_state(); self.zoom_line.set_from_scale(self.active_actor.scale_val)
            self.zoom_line.pos = (max(self.stage.x + 8, min(self.stage.right - 52, self.active_actor.x - 48)), max(self.stage.y + 10, min(self.stage.top - 200, self.active_actor.y + 20)))
            self.zoom_line.opacity = 1

    def _on_zoom_line_change(self, new_scale):
        if self.active_actor: self.active_actor.scale_val = new_scale; self.active_actor._clamp_to_parent(); self.active_actor.layout_parts()

    def _hide_all_bottom_panels(self):
        for p in (self.timeline_panel, self.bottom_layers_panel, self.edit_panel): p.pos_hint, p.opacity, p.disabled = {'x': 0, 'y': -2}, 0, True

    def _hide_all_popups(self):
        for p in (self.add_item_popup, self.lib_popup, self.between_fx_popup, self.export_mode_popup): p.pos_hint = {'center_x': 0.5, 'y': -2}

    def toggle_bottom_layers_panel(self, *args):
        self._hide_zoom_line()
        if self.bottom_layers_panel.pos_hint['y'] >= 0 and self.bottom_layers_panel.opacity > 0: self.hide_bottom_layers_panel()
        else:
            self._hide_all_popups(); self._hide_all_bottom_panels(); self.lbl_edit_header.opacity = 0
            self.btn_layers.set_bg((1, 0.58, 0, 1)); self.refresh_bottom_layers_strip()
            self.bottom_layers_panel.pos_hint, self.bottom_layers_panel.opacity, self.bottom_layers_panel.disabled = {'x': 0, 'y': 0}, 1, False

    def hide_bottom_layers_panel(self, *args):
        self.bottom_layers_panel.pos_hint, self.bottom_layers_panel.opacity, self.bottom_layers_panel.disabled = {'x': 0, 'y': -2}, 0, True
        self.btn_layers.set_bg((0.14, 0.14, 0.17, 0.90))
        self.timeline_panel.pos_hint, self.timeline_panel.opacity, self.timeline_panel.disabled = {'x': 0, 'y': 0}, 1, False
        self.js_bar.opacity, self.js_bar.disabled = 1, False

    def refresh_bottom_layers_strip(self): self.ctrl.refresh_bottom_layers_strip()
    def focus_actor_from_layer(self, actor): self.hide_bottom_layers_panel(); self.select_actor(actor, enter_edit=True)

    def toggle_add_item_popup(self, *args):
        self._hide_zoom_line()
        if self.add_item_popup.pos_hint['y'] > 0: self.add_item_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        else: self._hide_all_popups(); self.hide_bottom_layers_panel(); self.add_item_popup.pos_hint = {'center_x': 0.5, 'y': 0.32}

    def go_screen(self, scr): self._hide_zoom_line(); self._hide_all_popups(); self.manager.current = scr
    def open_library_browser(self, category): self.ctrl.open_library_browser(category)
    def close_library_browser(self, *args): self.lib_popup.pos_hint = {'center_x': 0.5, 'y': -2}
    def import_into_current_library(self, *args): self.ctrl.import_into_current_library()
    def play_meme_sound(self, wav_path): self.ctrl.play_meme_sound(wav_path)
    def spawn_prop_or_sticker(self, img_path, drive=False): self.ctrl.spawn_prop_or_sticker(img_path, drive=drive)
    def apply_live_action(self, action_name, all_chars=False): self.ctrl.apply_live_action(action_name, all_chars=all_chars)
    def apply_expression(self, exp_name): self.ctrl.apply_expression(exp_name)
    def set_screen_vfx(self, vfx_name): self.ctrl.set_screen_vfx(vfx_name)

    def menu_import_image(self, *args):
        self.toggle_add_item_popup()
        fpath = pick_file_safe(title="Image/GIF Chunein", filetypes=[("Images", "*.png *.jpg *.jpeg *.gif")])
        if fpath and os.path.exists(fpath):
            from characters.actor_rig import LiveVehicleWidget
            self._push_undo_state(); obj = LiveVehicleWidget(fpath, auto_drive=False)
            obj.pos = (self.stage.center_x - 40, self.stage.center_y - 40); self.stage.add_widget(obj)
            lbl = os.path.splitext(os.path.basename(fpath))[0][:10]; prop_entry = {"path": fpath, "label": lbl, "widget": obj}
            self.scene_props.append(prop_entry); self._register_layer_item("prop", lbl, fpath, prop_ref=prop_entry)

    def menu_add_text(self, *args): self.toggle_add_item_popup(); self.dialogue_box.pos_hint = {'x': 0.16, 'y': 0.915}
    def apply_dialogue(self, *args):
        self._push_undo_state(); txt = self.dialogue_input.text.strip()
        self.speech_bubble.text = f"[{CHAR_DISPLAY_NAMES.get(self.active_actor.char_id, 'Hero')}]: {txt}" if (txt and self.active_actor) else ""
        self.dialogue_box.pos_hint = {'x': 0.16, 'y': -2}

    def _show_frame_on_stage(self, idx):
        self._clear_playback_overlay()
        if 0 <= idx < len(self.frames): self._restore_all_poses(self.frames[idx].get("poses", {}))

    def _clear_playback_overlay(self):
        ov = getattr(self, "_playback_overlay_img", None)
        if ov is not None and ov.parent is self.stage: self.stage.remove_widget(ov)
        self._playback_overlay_img = None

    def setup_scene(self, bg_file, char_list):
        self.setup_blank_scene()
        if bg_file and os.path.exists(bg_file): self.change_stage_background(bg_file)
        if char_list: self.update_stage_characters(char_list)

    def select_actor(self, actor, enter_edit=True):
        self._hide_zoom_line()
        if enter_edit and self.active_actor is actor and actor.edit_mode: self.exit_edit_mode(); return
        for a in self.actors: a.is_selected = a.edit_mode = False; a.layout_parts()
        self.active_actor = actor; actor.is_selected = True; actor.edit_mode = enter_edit; actor.layout_parts()
        if getattr(self, "voice_ring", None): self.voice_ring.attach_to_active_actor()
        if enter_edit:
            self._hide_all_popups(); self._hide_all_bottom_panels(); self.btn_layers.set_bg((0.14, 0.14, 0.17, 0.90))
            self.edit_panel.pos_hint, self.edit_panel.opacity, self.edit_panel.disabled = {'x': 0, 'y': 0}, 1, False
            self.lbl_edit_header.opacity, self.lbl_edit_header.text = 1, f"Selected: {CHAR_DISPLAY_NAMES.get(actor.char_id, 'Hero')}"
        else: self.exit_edit_mode()
        for a in self.actors: a.layout_parts()

    def exit_edit_mode(self, *args):
        self._hide_zoom_line()
        if self.is_recording and self.active_actor: self.stop_hold_mic(self.active_actor)
        for a in self.actors: a.is_selected = a.edit_mode = False; a.layout_parts()
        self.edit_panel.pos_hint, self.edit_panel.opacity, self.edit_panel.disabled = {'x': 0, 'y': -2}, 0, True
        self.lbl_edit_header.opacity = 0
        if self.bottom_layers_panel.pos_hint['y'] < 0:
            self.timeline_panel.pos_hint, self.timeline_panel.opacity, self.timeline_panel.disabled = {'x': 0, 'y': 0}, 1, False

    def cycle_voice_profile(self, *args):
        if self.active_actor:
            self.active_actor.voice_idx = (self.active_actor.voice_idx + 1) % len(VOICE_PROFILES)

    def delete_selected_actor(self, *args):
        self._hide_zoom_line()
        if self.active_actor and self.active_actor in self.actors:
            self._push_undo_state(); removed = self.active_actor; self.stage.remove_widget(removed); self.actors.remove(removed)
            self.layer_items = [it for it in self.layer_items if it.get("actor") != removed]
            self.active_actor = self.actors[0] if self.actors else None; self.exit_edit_mode()
            if getattr(self, "voice_ring", None):
                if self.active_actor: self.voice_ring.attach_to_active_actor()
                else: self.voice_ring.hide_ring()

    def rotate_selected_actor(self, *args):
        self._hide_zoom_line()
        if self.active_actor: self._push_undo_state(); self.active_actor.rotate_360(45.0)

    def _collect_all_poses(self): return {a.char_id: a.get_pose_snapshot() for a in self.actors}
    def _restore_all_poses(self, pose_map):
        if pose_map:
            for a in self.actors:
                if a.char_id in pose_map: a.apply_pose_snapshot(pose_map[a.char_id])

    def refresh_timeline_strip(self): self.timeline_ctrl.refresh_timeline_strip()
    def select_timeline_frame(self, idx):
        if 0 <= idx < len(self.frames):
            self.selected_frame_idx = -1 if self.selected_frame_idx == idx else idx
            if self.selected_frame_idx >= 0: self._restore_all_poses(self.frames[idx].get("poses", {}))
            self.refresh_timeline_strip()

    def capture_frame(self, *args): self.timeline_ctrl.capture_frame()
    def start_preview(self, *args): self.timeline_ctrl.start_preview()
    def start_hold_mic(self, actor): self.voice_engine.start_hold_mic(actor)
    def stop_hold_mic(self, actor): self.voice_engine.stop_hold_mic(actor)
    
