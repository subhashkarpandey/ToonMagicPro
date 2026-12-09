import os
from kivy.app import App
from kivy.core.window import Window
from kivy.uix.image import Image
from characters.actor_rig import CHAR_DISPLAY_NAMES, BoneRiggedActor


class StageAndBgManager:
    def __init__(self, studio):
        self.studio = studio

    def sync_bg_box_aspect(self, *args):
        st = self.studio
        bg_img = getattr(st, "stage_bg_img", None)
        if bg_img is None:
            return
        mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        sw = max(120.0, float(st.stage.width or Window.width or 390))
        sh = max(120.0, float(st.stage.height or Window.height or 844))
        bg_img.size_hint = (None, None)
        if mode == "landscape":
            bg_img.pos = (float(st.stage.x), float(st.stage.y))
            bg_img.size = (sw, sh)
        else:
            full_w = sh * (16.0 / 9.0)
            extra_w = max(0.0, full_w - sw)
            max_pan = extra_w * 0.5
            pan = max(-max_pan, min(max_pan, float(st.bg_pan_offset)))
            st.bg_pan_offset = pan
            bg_x = float(st.stage.x) - (extra_w * 0.5) + pan
            bg_img.pos = (bg_x, float(st.stage.y))
            bg_img.size = (full_w, sh)

    def reposition_actors(self, *args):
        st = self.studio
        if not st.actors:
            return
        sw = max(120.0, float(st.stage.width or Window.width or 390))
        sh = max(120.0, float(st.stage.height or Window.height or 844))
        sx = float(st.stage.x)
        sy = float(st.stage.y)
        count = len(st.actors)
        for i, a in enumerate(st.actors):
            a.scale_val = max(1.85, min(2.35, a.scale_val if a.scale_val > 1.75 else 2.05))
            frac_x = (i + 1.0) / float(count + 1.0)
            a.pos_hint = {}
            a.x = sx + sw * frac_x - a.width * 0.5
            a.y = sy + sh * 0.28
            a._clamp_to_parent()
            a.layout_parts()

    def change_background(self, bg_file):
        st = self.studio
        st._push_undo_state()
        st.current_bg_path = bg_file
        st.current_bg_name = os.path.splitext(os.path.basename(bg_file))[0].replace("bg_", "").split("_", 1)[-1]
        st.bg_pan_offset = 0.0
        if os.path.exists(bg_file):
            if getattr(st, 'stage_bg_img', None) is None:
                st.stage_bg_img = Image(source=bg_file, allow_stretch=True, keep_ratio=False)
                st.stage.add_widget(st.stage_bg_img)
            else:
                st.stage_bg_img.source = bg_file
                st.stage_bg_img.reload()
            self.sync_bg_box_aspect()
        has_bg = False
        for item in st.layer_items:
            if item["kind"] == "bg":
                item["label"] = f"BG: {st.current_bg_name[:8]}"
                item["thumb"] = bg_file
                has_bg = True
        if not has_bg and bg_file:
            st._register_layer_item("bg", f"BG: {st.current_bg_name[:8]}", bg_file)
        st._apply_layer_z_order()
        st._schedule_autosave_draft()

    def update_characters(self, char_list):
        st = self.studio
        st._push_undo_state()
        st._hide_zoom_line()
        for a in st.actors:
            st.stage.remove_widget(a)
        st.actors.clear()
        st.layer_items = [it for it in st.layer_items if it["kind"] != "actor"]

        for cid in char_list:
            actor = BoneRiggedActor(char_id=cid)
            actor.scale_val = 2.05
            actor.studio = st
            st.stage.add_widget(actor)
            st.actors.append(actor)
            cname = CHAR_DISPLAY_NAMES.get(cid, "Hero")
            st._register_layer_item("actor", cname, f"assets/{cid}_happy.png", actor_ref=actor)

        self.reposition_actors()
        if st.actors:
            st.select_actor(st.actors[0], enter_edit=False)
        else:
            st.active_actor = None
            st.exit_edit_mode()
        st._ensure_studio_ui_visible()
        st._schedule_autosave_draft()

    def apply_directional_tilt_mirror(self, actor, dx):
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
        
