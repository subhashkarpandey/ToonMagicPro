import os
import shutil
from PIL import Image as PILImage
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.graphics import Color, RoundedRectangle
from kivy.clock import Clock


class TimelineFrameCard(FloatLayout):
    def __init__(self, idx, fr_data, is_selected, studio, **kwargs):
        super().__init__(**kwargs)
        self.idx = idx
        self.fr_data = fr_data
        self.is_selected = is_selected
        self.studio = studio
        self.size_hint = (None, None)
        self.length_w = float(fr_data.get("length_w", 78.0))
        self.size = (self.length_w, 86.0)

        self._hold_timer = None
        self._is_holding = False
        self._drag_resize = False
        self._join_hold_done = False

        self.card_bg = BoxLayout(orientation='vertical', size=self.size, pos=self.pos, padding=3, spacing=2)
        with self.card_bg.canvas.before:
            Color(1, 0.55, 0, 1) if self.is_selected else Color(0.18, 0.18, 0.22, 1)
            self.r = RoundedRectangle(pos=self.card_bg.pos, size=self.card_bg.size, radius=[8])
        self.add_widget(self.card_bg)

        top_meta = BoxLayout(orientation='horizontal', spacing=2, size_hint_y=0.32)
        cid = fr_data.get("char_id", "c03_ramu")
        cname = fr_data.get("char_name", "Hero").split()[0][:7]
        face_p = f"assets/{cid}_happy.png"
        if os.path.exists(face_p):
            top_meta.add_widget(Image(source=face_p, size_hint_x=0.35, allow_stretch=True))
        top_meta.add_widget(Label(text=f"F{idx+1}:{cname}", font_size='9sp', bold=True, size_hint_x=0.65))
        self.card_bg.add_widget(top_meta)

        self.thumb_img = Image(source=fr_data["path"], size_hint_y=0.68, allow_stretch=True)
        self.thumb_img.reload()
        self.card_bg.add_widget(self.thumb_img)
        self.bind(pos=self._sync_children, size=self._sync_children)

    def _sync_children(self, *args):
        self.card_bg.pos = self.pos
        self.card_bg.size = self.size
        self.r.pos = self.pos
        self.r.size = self.size

    def _on_hold_ready(self, dt):
        self._is_holding = True
        if self.studio.timeline_mode == "join_armed" and not self._join_hold_done:
            self._join_hold_done = True
            self.studio.perform_join_between(self.idx)
        else:
            self._drag_resize = True

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        if self.studio.timeline_mode == "split":
            self.studio.perform_split_at(self.idx)
            return True
        self._is_holding = False
        self._drag_resize = False
        self._join_hold_done = False
        if self._hold_timer:
            Clock.unschedule(self._hold_timer)
        self._hold_timer = Clock.schedule_once(self._on_hold_ready, 0.22)
        return True

    def on_touch_move(self, touch):
        if self._drag_resize:
            new_w = max(46.0, min(220.0, self.width + touch.dx * 1.4))
            self.width = new_w
            self.fr_data["length_w"] = new_w
            self.studio.sync_frame_strip_width()
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if self._hold_timer:
            Clock.unschedule(self._hold_timer)
            self._hold_timer = None
        if self.collide_point(*touch.pos) and not self._is_holding and not self._drag_resize:
            self.studio.select_timeline_frame(self.idx)
        self._is_holding = False
        self._drag_resize = False
        return super().on_touch_up(touch)


def blend_two_frames(path1, path2, out_path):
    try:
        im1 = PILImage.open(path1).convert("RGB")
        im2 = PILImage.open(path2).convert("RGB").resize(im1.size)
        PILImage.blend(im1, im2, alpha=0.5).save(out_path)
    except Exception:
        if os.path.exists(path1):
            shutil.copy2(path1, out_path)
    return out_path


def split_frame_file(src_path, out_path):
    if os.path.exists(src_path):
        shutil.copy2(src_path, out_path)
    return out_path
