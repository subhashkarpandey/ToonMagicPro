import os
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.image import Image
from kivy.animation import Animation


class AnimatedPhysicalPngButton(ButtonBehavior, Image):
    """Physical-feel animated button using normal/pressed PNGs with subtle press motion."""

    def __init__(self, btn_key, assets_dir="assets/ui_buttons", **kwargs):
        kwargs.setdefault("allow_stretch", True)
        kwargs.setdefault("keep_ratio", True)
        super().__init__(**kwargs)
        self.btn_key = btn_key
        self.normal_png = os.path.join(assets_dir, f"btn_{btn_key}_normal.png")
        self.pressed_png = os.path.join(assets_dir, f"btn_{btn_key}_pressed.png")
        if not os.path.exists(self.pressed_png):
            self.pressed_png = self.normal_png
        self.source = self.normal_png
        self.reload()
        self._base_pos = None

    def set_bg(self, col):
        return

    def on_press(self):
        if os.path.exists(self.pressed_png):
            self.source = self.pressed_png
            self.reload()
        if self._base_pos is None:
            self._base_pos = tuple(self.pos)
        Animation.cancel_all(self)
        Animation(x=self._base_pos[0], y=self._base_pos[1] - 2.5, opacity=0.95, duration=0.06).start(self)

    def on_release(self):
        if os.path.exists(self.normal_png):
            self.source = self.normal_png
            self.reload()
        Animation.cancel_all(self)
        if self._base_pos is not None:
            Animation(x=self._base_pos[0], y=self._base_pos[1], opacity=1.0, duration=0.08).start(self)
        else:
            Animation(opacity=1.0, duration=0.08).start(self)
            
