import os
import json
from kivy.app import App
from kivy.core.window import Window
from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.image import Image
from kivy.clock import Clock

from media_exports.export_engine import RoundedBtn
from characters.actor_rig import BoneRiggedActor
from app_shell.ui_theme import (
    ensure_android_permissions, attach_blur_wallpaper_bg,
    style_frosted_panel, apply_movie_orientation, attach_full_screen_root
)
from app_shell.draft_and_export import AUTOSAVE_DRAFT_FILE


class SplashScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        root = FloatLayout()
        attach_full_screen_root(self, root)
        attach_blur_wallpaper_bg(root, center_shadow=False)
        root.add_widget(Label(
            text="[b][color=ff6200]ToonMagic[/color][/b]\n[size=14][color=e5e5e5]Create Your Own Cartoon Movies[/color][/size]",
            markup=True, font_size='28sp', halign='center', pos_hint={'center_x': 0.5, 'center_y': 0.68}
        ))
        if os.path.exists("assets/splash_art.png"):
            root.add_widget(Image(source="assets/splash_art.png", size_hint=(0.56, 0.34), pos_hint={'center_x': 0.5, 'center_y': 0.45}))
        bar_box = BoxLayout(orientation='horizontal', spacing=6, size_hint=(0.52, 0.007), pos_hint={'center_x': 0.5, 'center_y': 0.31})
        self.segments = []
        for i in range(4):
            seg = Button(background_normal='', background_color=(1, 1, 1, 1) if i == 0 else (0.35, 0.35, 0.38, 1))
            bar_box.add_widget(seg)
            self.segments.append(seg)
        root.add_widget(bar_box)
        self.add_widget(root)
        self.step = 0

    def on_enter(self):
        ensure_android_permissions()
        App.get_running_app().movie_mode = "portrait"
        apply_movie_orientation("portrait")
        self.step = 0
        Clock.schedule_interval(self.animate_loader, 0.3)

    def animate_loader(self, dt):
        self.step += 1
        if self.step < 4:
            self.segments[self.step].background_color = (1, 1, 1, 1)
        else:
            Clock.unschedule(self.animate_loader)
            self.manager.current = 'home'


class ProfileScreen(Screen):
    """Profile page housing Drafts and future Biodata / Gmail Login."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)

        btn_back = RoundedBtn(
            text="<-", font_size='14sp', bold=True, bg_color=(0.16, 0.16, 0.20, 1), radius=10,
            size_hint=(0.12, 0.055), pos_hint={'x': 0.03, 'y': 0.91}
        )
        btn_back.bind(on_press=self.go_home)
        self.root.add_widget(btn_back)

        self.root.add_widget(Label(
            text="Profile", font_size='17sp', bold=True,
            pos_hint={'center_x': 0.5, 'y': 0.935}
        ))

        account_box = FloatLayout(size_hint=(0.90, 0.22), pos_hint={'center_x': 0.5, 'y': 0.65})
        style_frosted_panel(account_box, fill_rgba=(0.10, 0.10, 0.14, 0.88), radius=10)
        account_box.add_widget(Label(
            text="Biodata & Gmail Login\n(Coming Soon)", font_size='12sp', bold=True,
            color=(0.85, 0.86, 0.90, 1), pos_hint={'center_x': 0.36, 'center_y': 0.5}
        ))
        btn_gmail_placeholder = RoundedBtn(
            text="Gmail Login", font_size='10sp', bold=True, bg_color=(0.22, 0.48, 0.86, 1), radius=10,
            size_hint=(0.28, 0.36), pos_hint={'x': 0.68, 'center_y': 0.5}
        )
        btn_gmail_placeholder.bind(on_press=self._on_gmail_placeholder)
        account_box.add_widget(btn_gmail_placeholder)
        self.root.add_widget(account_box)

        self.drafts_section = FloatLayout(size_hint=(0.90, 0.24), pos_hint={'center_x': 0.5, 'y': 0.36})
        style_frosted_panel(self.drafts_section, fill_rgba=(0.10, 0.10, 0.14, 0.92), radius=10)
        self.drafts_section.add_widget(Label(
            text="Drafts", font_size='12sp', bold=True, color=(1.0, 0.76, 0.25, 1),
            size_hint=(0.30, 0.22), pos_hint={'x': 0.03, 'y': 0.74}, halign='left'
        ))

        self.draft_thumb = Image(
            size_hint=(None, None), size=(96, 54), pos_hint={'x': 0.03, 'y': 0.12},
            allow_stretch=True, keep_ratio=True
        )
        self.drafts_section.add_widget(self.draft_thumb)

        self.lbl_draft_info = Label(
            text="No draft", font_size='10sp', bold=True, color=(0.92, 0.92, 0.96, 1),
            halign='left', valign='middle', size_hint=(0.34, 0.58), pos_hint={'x': 0.31, 'y': 0.12}
        )
        self.lbl_draft_info.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], val[1])))
        self.drafts_section.add_widget(self.lbl_draft_info)

        self.btn_draft_edit = RoundedBtn(
            text="16:9 Edit", font_size='9sp', bold=True, bg_color=(0.20, 0.58, 0.95, 1), radius=10,
            size_hint=(None, None), size=(76, 42), pos_hint={'x': 0.65, 'y': 0.18}
        )
        self.btn_draft_edit.bind(on_press=self.resume_saved_draft)
        self.drafts_section.add_widget(self.btn_draft_edit)

        self.btn_draft_del = RoundedBtn(
            text="Del", font_size='9sp', bold=True, bg_color=(0.82, 0.24, 0.24, 1), radius=10,
            size_hint=(None, None), size=(44, 42), pos_hint={'x': 0.85, 'y': 0.18}
        )
        self.btn_draft_del.bind(on_press=self.delete_saved_draft)
        self.drafts_section.add_widget(self.btn_draft_del)
        self.root.add_widget(self.drafts_section)

        self.lbl_prof_status = Label(
            text="", font_size='11sp', color=(1.0, 0.78, 0.35, 1),
            pos_hint={'center_x': 0.5, 'y': 0.26}
        )
        self.root.add_widget(self.lbl_prof_status)
        self.add_widget(self.root)

    def _on_gmail_placeholder(self, *args):
        self.lbl_prof_status.text = "Biodata & Gmail login will be added here"

    def go_home(self, *args):
        self.manager.current = 'home'

    def _refresh_drafts(self):
        if os.path.exists(AUTOSAVE_DRAFT_FILE):
            try:
                with open(AUTOSAVE_DRAFT_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                frames = data.get("frames") or []
                has_content = bool(frames or data.get("bg_path") or data.get("char_ids"))
                if has_content:
                    thumb = ""
                    if frames and os.path.exists(frames[-1].get("path", "")):
                        thumb = frames[-1]["path"]
                    elif os.path.exists(data.get("bg_path", "")):
                        thumb = data["bg_path"]
                    if thumb:
                        self.draft_thumb.source = thumb
                        self.draft_thumb.reload()
                    self.lbl_draft_info.text = f"Draft ({len(frames)}f)"
                    self.btn_draft_edit.disabled = False
                    self.btn_draft_del.disabled = False
                    return
            except Exception:
                pass
        self.draft_thumb.source = ""
        self.lbl_draft_info.text = "No draft"
        self.btn_draft_edit.disabled = True
        self.btn_draft_del.disabled = True

    def on_enter(self):
        App.get_running_app().movie_mode = "portrait"
        apply_movie_orientation("portrait")
        self.lbl_prof_status.text = ""
        self._refresh_drafts()

    def resume_saved_draft(self, *args):
        if not os.path.exists(AUTOSAVE_DRAFT_FILE):
            return
        try:
            with open(AUTOSAVE_DRAFT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            studio = self.manager.get_screen('studio')
            studio.load_draft_data(data)
            self.manager.current = 'studio'
        except Exception as e:
            print("Draft load note:", e)

    def delete_saved_draft(self, *args):
        try:
            if os.path.exists(AUTOSAVE_DRAFT_FILE):
                os.remove(AUTOSAVE_DRAFT_FILE)
        except Exception:
            pass
        self._refresh_drafts()


class HomeScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)

        self.hero_preview = BoneRiggedActor(char_id="c03_ramu")
        self.hero_preview.scale_val = 1.65
        self.root.add_widget(self.hero_preview)

        self.lbl_story = Label(
            text="Click on the add button below\n\nto create your story",
            font_size='15sp',
            halign='center',
            valign='middle',
            color=(0.94, 0.95, 0.98, 1),
            size_hint=(0.90, 0.14),
            pos_hint={'center_x': 0.5, 'center_y': 0.33},
        )
        self.lbl_story.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        self.root.add_widget(self.lbl_story)

        nav_bg = FloatLayout(size_hint=(1, 0.11), pos_hint={'x': 0, 'y': 0})
        style_frosted_panel(nav_bg, fill_rgba=(0.11, 0.11, 0.14, 0.72), radius=14)
        nav_bg.add_widget(Label(text="Feed", font_size='13sp', color=(1, 0.6, 0, 1), bold=True, pos_hint={'center_x': 0.22, 'center_y': 0.5}))
        btn_profile = Button(
            text="Profile", font_size='13sp', color=(0.88, 0.88, 0.92, 1),
            background_normal='', background_color=(0, 0, 0, 0),
            size_hint=(0.30, 0.80), pos_hint={'center_x': 0.78, 'center_y': 0.5}
        )
        btn_profile.bind(on_press=self.open_profile_page)
        nav_bg.add_widget(btn_profile)
        self.root.add_widget(nav_bg)

        btn_plus = RoundedBtn(
            text="+", font_size='28sp', bold=True, bg_color=(1, 0.58, 0, 1), radius=29,
            size_hint=(None, None), size=(58, 58), pos_hint={'center_x': 0.5, 'y': 0.06}
        )
        btn_plus.bind(on_press=self.open_blank_studio)
        self.root.add_widget(btn_plus)
        self.root.bind(pos=self._center_hero_character, size=self._center_hero_character)
        self.add_widget(self.root)

    def _center_hero_character(self, *args):
        rw = float(self.root.width) if self.root.width and self.root.width > 10 else float(Window.width or 390)
        rh = float(self.root.height) if self.root.height and self.root.height > 10 else float(Window.height or 844)
        self.hero_preview.scale_val = 1.65
        self.hero_preview.pos_hint = {}
        self.hero_preview.x = self.root.x + (rw - self.hero_preview.width) * 0.5 - 44.0
        self.hero_preview.y = self.root.y + rh * 0.55 - self.hero_preview.height * 0.35
        self.hero_preview.layout_parts()

    def on_enter(self):
        App.get_running_app().movie_mode = "portrait"
        apply_movie_orientation("portrait")
        Clock.schedule_once(self._center_hero_character, 0.05)

    def open_profile_page(self, *args):
        try:
            if self.manager.has_screen('profile'):
                self.manager.current = 'profile'
        except Exception as e:
            print("Open profile note:", e)

    def open_blank_studio(self, *args):
        try:
            App.get_running_app().movie_mode = "portrait"
            apply_movie_orientation("portrait")
            studio = self.manager.get_screen('studio')
            studio.setup_blank_scene()
            self.manager.current = 'studio'
        except Exception as e:
            print("Open studio safe note:", e)


class CreateNewScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def on_enter(self):
        studio = self.manager.get_screen('studio')
        studio.setup_blank_scene()
        self.manager.current = 'studio'
        
