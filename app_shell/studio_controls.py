import os
import json
import shutil
import time
import glob
import random
import copy
import threading

from kivy.app import App
from kivy.core.audio import SoundLoader
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.image import Image
from kivy.clock import Clock

from media_exports.export_engine import RoundedBtn
from characters.actor_rig import CHAR_DISPLAY_NAMES, VOICE_PROFILES, EXPRESSIONS_20, LIVE_ACTIONS_25, LiveVehicleWidget
from styles_skills.motion_and_vfx import SCREEN_VFX_15, draw_screen_vfx
from app_shell.ui_theme import ensure_android_permissions, style_focus_shadow_card, apply_movie_orientation, pick_file_safe
from app_shell.draft_and_export import AUTOSAVE_DRAFT_FILE, save_unlimited_movie_package
from app_shell.layer_and_timeline import DraggableLayerSlot


class StudioControlsManager:
    def __init__(self, studio):
        self.studio = studio

    def ensure_ui_visible(self):
        st = self.studio
        if st.is_playing_smooth or st._is_exporting_now:
            return
        for w in (st.top_quick_bar, st.btn_export, st.left_rail, st.right_rail):
            if w is not None:
                w.opacity = 1
                w.disabled = False
        for child in list(st.right_rail.children):
            child.opacity = 1
            child.disabled = False
        if st.bottom_layers_panel.pos_hint['y'] < 0:
            st.timeline_panel.pos_hint = {'x': 0, 'y': 0}
            st.timeline_panel.opacity = 1
            st.timeline_panel.disabled = False

    def hide_all_controls_for_playback(self):
        st = self.studio
        st._hidden_during_play = []
        keep_widgets = {st.btn_play, st.right_rail, st.root}
        for w in st._get_all_ui_chrome_widgets():
            if w is None or w in keep_widgets:
                continue
            st._hidden_during_play.append((w, w.opacity, w.disabled))
            w.opacity = 0
            w.disabled = True
        for child in list(st.right_rail.children):
            if child is not st.btn_play:
                st._hidden_during_play.append((child, child.opacity, child.disabled))
                child.opacity = 0
                child.disabled = True

    def restore_controls_after_playback(self):
        st = self.studio
        for w, prev_op, prev_dis in (st._hidden_during_play or []):
            try:
                w.opacity = prev_op
                w.disabled = prev_dis
            except Exception:
                pass
        st._hidden_during_play = []
        if st._js_buttons_hidden:
            st._set_js_buttons_visibility(True)

    def capture_snapshot(self):
        st = self.studio
        return {
            "bg_path": st.current_bg_path,
            "bg_name": st.current_bg_name,
            "bg_pan_offset": st.bg_pan_offset,
            "char_ids": [a.char_id for a in st.actors],
            "poses": st._collect_all_poses(),
            "dialogue_text": getattr(st, "speech_bubble", None).text if getattr(st, "speech_bubble", None) else "",
            "frames": copy.deepcopy(st.frames),
            "dialogue_timeline": copy.deepcopy(st.dialogue_timeline),
        }

    def apply_snapshot(self, snap):
        st = self.studio
        st._is_restoring_undo = True
        try:
            st.bg_pan_offset = float(snap.get("bg_pan_offset", 0.0))
            bg_p = snap.get("bg_path", "")
            if not bg_p:
                if getattr(st, "stage_bg_img", None) and st.stage_bg_img.parent is st.stage:
                    st.stage.remove_widget(st.stage_bg_img)
                st.stage_bg_img = None
                st.current_bg_path = ""
                st.current_bg_name = ""
                st.layer_items = [it for it in st.layer_items if it["kind"] != "bg"]
            elif bg_p != st.current_bg_path and os.path.exists(bg_p):
                st.change_stage_background(bg_p)
            else:
                st.stage_mgr.sync_bg_box_aspect()

            target_cids = snap.get("char_ids") or []
            curr_cids = [a.char_id for a in st.actors]
            if target_cids != curr_cids:
                st.update_stage_characters(target_cids)

            st._restore_all_poses(snap.get("poses") or {})
            if getattr(st, "speech_bubble", None):
                st.speech_bubble.text = snap.get("dialogue_text", "")
            st.frames = copy.deepcopy(snap.get("frames") or [])
            st.dialogue_timeline = copy.deepcopy(snap.get("dialogue_timeline") or [])
            st.selected_frame_idx = -1
            st.refresh_timeline_strip()
            st._schedule_autosave_draft()
        finally:
            st._is_restoring_undo = False

    def save_mode_project(self, mode_key):
        st = self.studio
        st._projects_by_mode[mode_key] = {
            "current_bg_path": st.current_bg_path,
            "current_bg_name": st.current_bg_name,
            "bg_pan_offset": st.bg_pan_offset,
            "char_ids": [a.char_id for a in st.actors],
            "poses": st._collect_all_poses(),
            "dialogue_text": st.speech_bubble.text if getattr(st, "speech_bubble", None) else "",
            "frames": copy.deepcopy(st.frames),
            "dialogue_timeline": copy.deepcopy(st.dialogue_timeline),
            "last_voice_path": st.last_voice_path,
            "undo_history": copy.deepcopy(st.undo_history),
            "redo_history": copy.deepcopy(st.redo_history),
        }

    def load_mode_project(self, mode_key):
        st = self.studio
        saved = st._projects_by_mode.get(mode_key)
        st._clear_stage_entities_only()
        if not saved:
            st.current_bg_path = ""
            st.current_bg_name = ""
            st.bg_pan_offset = 0.0
            st.frames = []
            st.dialogue_timeline = []
            st.last_voice_path = ""
            st.undo_history = []
            st.redo_history = []
            st.refresh_timeline_strip()
            return

        st._is_restoring_undo = True
        try:
            st.bg_pan_offset = float(saved.get("bg_pan_offset", 0.0))
            bg_p = saved.get("bg_path", "")
            if bg_p and os.path.exists(bg_p):
                st.current_bg_path = bg_p
                st.current_bg_name = saved.get("current_bg_name", "")
                st.stage_bg_img = Image(source=bg_p, allow_stretch=True, keep_ratio=False)
                st.stage.add_widget(st.stage_bg_img)
                st.stage_mgr.sync_bg_box_aspect()
                st._register_layer_item("bg", f"BG: {st.current_bg_name[:8]}", bg_p)

            cids = saved.get("char_ids") or []
            if cids:
                from characters.actor_rig import BoneRiggedActor
                for cid in cids:
                    actor = BoneRiggedActor(char_id=cid)
                    actor.scale_val = 2.05
                    actor.studio = st
                    st.stage.add_widget(actor)
                    st.actors.append(actor)
                    cname = CHAR_DISPLAY_NAMES.get(cid, "Hero")
                    st._register_layer_item("actor", cname, f"assets/{cid}_happy.png", actor_ref=actor)
                st.stage_mgr.reposition_actors()
                st._restore_all_poses(saved.get("poses") or {})
                st.select_actor(st.actors[0], enter_edit=False)

            if getattr(st, "speech_bubble", None):
                st.speech_bubble.text = saved.get("dialogue_text", "")
            st.frames = copy.deepcopy(saved.get("frames") or [])
            st.dialogue_timeline = copy.deepcopy(saved.get("dialogue_timeline") or [])
            st.last_voice_path = saved.get("last_voice_path", "")
            st.undo_history = copy.deepcopy(saved.get("undo_history") or [])
            st.redo_history = copy.deepcopy(saved.get("redo_history") or [])
            st.selected_frame_idx = -1
            st.refresh_timeline_strip()
        finally:
            st._is_restoring_undo = False

    def run_clean_export(self, movie_mode=True):
        st = self.studio
        if st._is_exporting_now:
            return
        st._is_exporting_now = True
        st.export_mode_popup.pos_hint = {'center_x': 0.5, 'y': -2}
        ensure_android_permissions()
        st._hide_zoom_line()
        st.exit_edit_mode()
        if not st.frames:
            st.capture_frame()

        curr_mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        mode_tag = "16x9_Long" if curr_mode == "landscape" else "9x16_Short"
        frames_snap = copy.deepcopy(st.frames)
        bg_snap = st.current_bg_path
        timeline_snap = copy.deepcopy(st.dialogue_timeline)
        char_ids_snap = [a.char_id for a in st.actors]
        active_cid_snap = st.active_actor.char_id if st.active_actor else (st.actors[0].char_id if st.actors else "c03_ramu")
        music_snap = st.music_on

        def _bg_export():
            try:
                out_dir = save_unlimited_movie_package(
                    frames_snap,
                    bg_path=bg_snap,
                    movie_title=f"My_Movie_{mode_tag}",
                    movie_mode=movie_mode,
                    dialogue_timeline=timeline_snap,
                )
                mp4_out = os.path.join(out_dir, "movie_1080p.mp4")
                st._clear_autosave_draft()
                scene_meta = {
                    "bg_path": bg_snap,
                    "char_ids": char_ids_snap,
                    "active_char_id": active_cid_snap,
                    "char_names": CHAR_DISPLAY_NAMES,
                    "export_dir": out_dir,
                    "mp4_path": mp4_out if os.path.exists(mp4_out) else "",
                    "movie_mode": movie_mode,
                    "aspect_mode": curr_mode,
                    "dialogue_timeline": timeline_snap,
                }
                Clock.schedule_once(lambda dt: self._finish_export_open(frames_snap, music_snap, scene_meta), 0)
            except Exception as e:
                print("Export thread note:", e)
                Clock.schedule_once(lambda dt: setattr(st, "_is_exporting_now", False), 0)

        threading.Thread(target=_bg_export, daemon=True).start()

    def _finish_export_open(self, frames_snap, music_snap, scene_meta):
        st = self.studio
        st._is_exporting_now = False
        self.ensure_ui_visible()
        try:
            exp_scr = st.manager.get_screen('export_details')
            exp_scr.prepare_export(frames_snap, music_snap, scene_meta)
            st.manager.current = 'export_details'
        except Exception as e:
            print("Export screen open error:", e)

    def toggle_aspect_ratio(self):
        st = self.studio
        app = App.get_running_app()
        curr_mode = getattr(app, 'movie_mode', 'portrait')
        self.save_mode_project(curr_mode)
        new_mode = "landscape" if curr_mode == "portrait" else "portrait"
        app.movie_mode = new_mode
        st._active_aspect_key = new_mode
        apply_movie_orientation(new_mode)
        st._apply_studio_layout_for_mode(new_mode)
        self.load_mode_project(new_mode)
        self.ensure_ui_visible()

    def open_library_browser(self, category):
        st = self.studio
        st._hide_zoom_line()
        st.current_lib_cat = category
        st._hide_all_popups()
        st.bottom_layers_panel.pos_hint = {'x': 0, 'y': -2}
        st.bottom_layers_panel.opacity = 0
        st.bottom_layers_panel.disabled = True
        st.btn_layers.set_bg((0.14, 0.14, 0.17, 0.90))
        st.lib_grid.clear_widgets()

        if category == "memes":
            st.lib_title.text = "Music & Memes"
            for wav in sorted(glob.glob("assets/sfx/*.wav") + glob.glob("assets/sfx/*.mp3")):
                bname = os.path.splitext(os.path.basename(wav))[0].replace("_", " ").upper()
                b = RoundedBtn(text=bname, font_size='10sp', bold=True, bg_color=(0.22, 0.35, 0.65, 1), size_hint_y=None, height=50, radius=8)
                b.bind(on_press=lambda inst, p=wav: self.play_meme_sound(p))
                st.lib_grid.add_widget(b)
        elif category == "stickers":
            st.lib_title.text = "Stickers"
            for sp in sorted(glob.glob("assets/stickers/*.png")):
                card = BoxLayout(orientation='vertical', size_hint_y=None, height=78, padding=4)
                style_focus_shadow_card(card, fill_rgba=(0.08, 0.08, 0.12, 0.24), selected=False, radius=12)
                btn = Button(background_normal=sp, background_down=sp)
                btn.bind(on_press=lambda inst, p=sp: self.spawn_prop_or_sticker(p, drive=False))
                card.add_widget(btn)
                st.lib_grid.add_widget(card)
        elif category == "vehicles":
            st.lib_title.text = "Vehicles"
            for vp in sorted(glob.glob("assets/vehicles/*.png")):
                vname = os.path.splitext(os.path.basename(vp))[0].split("_", 1)[-1].upper()
                card = BoxLayout(orientation='vertical', size_hint_y=None, height=88, padding=3)
                style_focus_shadow_card(card, fill_rgba=(0.08, 0.08, 0.12, 0.24), selected=False, radius=12)
                btn = Button(background_normal=vp, background_down=vp)
                btn.bind(on_press=lambda inst, p=vp: self.spawn_prop_or_sticker(p, drive=True))
                card.add_widget(btn)
                card.add_widget(Label(text=vname, size_hint_y=0.28, font_size='9sp', bold=True))
                st.lib_grid.add_widget(card)
        elif category in ("actions", "actions_all"):
            st.lib_title.text = "Actions"
            for act in LIVE_ACTIONS_25:
                b = RoundedBtn(text=act, font_size='10sp', bold=True, bg_color=(0.85, 0.42, 0.12, 1), size_hint_y=None, height=48, radius=8)
                b.bind(on_press=lambda inst, a=act: self.apply_live_action(a, all_chars=(category == "actions_all")))
                st.lib_grid.add_widget(b)
        elif category == "expressions":
            st.lib_title.text = "Mood"
            for exp in EXPRESSIONS_20:
                b = RoundedBtn(text=exp.upper(), font_size='10sp', bold=True, bg_color=(0.45, 0.25, 0.65, 1), size_hint_y=None, height=48, radius=8)
                b.bind(on_press=lambda inst, e=exp: self.apply_expression(e))
                st.lib_grid.add_widget(b)
        elif category == "vfx":
            st.lib_title.text = "Effects"
            for vfx in SCREEN_VFX_15:
                b = RoundedBtn(text=vfx, font_size='10sp', bold=True, bg_color=(0.18, 0.55, 0.45, 1), size_hint_y=None, height=48, radius=8)
                b.bind(on_press=lambda inst, v=vfx: self.set_screen_vfx(v))
                st.lib_grid.add_widget(b)
        st.lib_popup.pos_hint = {'center_x': 0.5, 'y': 0.24}

    def import_into_current_library(self):
        st = self.studio
        if st.current_lib_cat == "memes":
            fpath = pick_file_safe(title="Apna Music/Meme Audio Chunein", filetypes=[("Audio", "*.wav *.mp3")])
            if fpath and os.path.exists(fpath):
                os.makedirs("assets/sfx", exist_ok=True)
                shutil.copy(fpath, f"assets/sfx/custom_{int(time.time())}{os.path.splitext(fpath)[1]}")
        else:
            fpath = pick_file_safe(title="Apna Sticker/Vehicle PNG Chunein", filetypes=[("Images", "*.png *.jpg *.jpeg")])
            if fpath and os.path.exists(fpath):
                folder = "vehicles" if st.current_lib_cat == "vehicles" else "stickers"
                os.makedirs(f"assets/{folder}", exist_ok=True)
                shutil.copy(fpath, f"assets/{folder}/custom_{int(time.time())}.png")
        self.open_library_browser(st.current_lib_cat)

    def play_meme_sound(self, wav_path):
        if os.path.exists(wav_path):
            snd = SoundLoader.load(wav_path)
            if snd:
                snd.play()

    def spawn_prop_or_sticker(self, img_path, drive=False):
        st = self.studio
        st._push_undo_state()
        st.close_library_browser()
        obj = LiveVehicleWidget(img_path, auto_drive=drive)
        obj.pos = (st.stage.x + 20, st.stage.y + 30 if drive else st.stage.center_y)
        st.stage.add_widget(obj)
        lbl = os.path.splitext(os.path.basename(img_path))[0].split("_", 1)[-1]
        prop_entry = {"path": img_path, "label": lbl, "widget": obj}
        st.scene_props.append(prop_entry)
        st._register_layer_item("prop", lbl[:12], img_path, prop_ref=prop_entry)

    def apply_live_action(self, action_name, all_chars=False):
        st = self.studio
        st._push_undo_state()
        st.close_library_browser()
        targets = st.actors if all_chars else ([st.active_actor] if st.active_actor else [])
        for a in targets:
            a.live_action = action_name
            if action_name == "Stop Action":
                a.reset_limbs()
                a.layout_parts()

    def apply_expression(self, exp_name):
        st = self.studio
        st._push_undo_state()
        st.close_library_browser()
        if st.active_actor:
            st.active_actor.mood = exp_name
            st.active_actor.refresh_face()

    def set_screen_vfx(self, vfx_name):
        st = self.studio
        st._push_undo_state()
        st.close_library_browser()
        st.active_vfx = vfx_name
        st.vfx_particles = [[random.uniform(0, 1), random.uniform(0, 1), random.uniform(4, 10)] for _ in range(40)]

    def animate_vfx(self, dt):
        st = self.studio
        draw_screen_vfx(st.vfx_layer, st.stage, st.active_vfx, st.vfx_particles)

    def refresh_bottom_layers_strip(self):
        st = self.studio
        st.layers_strip.clear_widgets()
        track_w = max(240.0, float(st.layers_scroll.width) - 10.0 if st.layers_scroll.width > 20 else 340.0)
        st.layer_items = [
            it for it in st.layer_items
            if not (it["kind"] == "actor" and it.get("actor") not in st.actors)
        ]
        for slot_idx, item in enumerate(st.layer_items):
            slot_widget = DraggableLayerSlot(slot_idx=slot_idx, item=item, track_w=track_w, studio=st)
            st.layers_strip.add_widget(slot_widget)
            
