import os
import glob
import shutil
import time
from kivy.app import App
from kivy.uix.screenmanager import Screen
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.clock import Clock

from media_exports.export_engine import RoundedBtn
from characters.actor_rig import CHAR_DISPLAY_NAMES, EXPRESSIONS_20
from app_shell.ui_theme import (
    attach_blur_wallpaper_bg, style_focus_shadow_card,
    apply_movie_orientation, pick_file_safe, attach_full_screen_root
)


class BgSelectScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected_bg_path = ""
        self.selected_bg_title = ""
        self.card_height = 120.0
        self.all_cards = []
        self.cards = {}
        self.root_layout = FloatLayout()
        attach_full_screen_root(self, self.root_layout)
        attach_blur_wallpaper_bg(self.root_layout, center_shadow=False)

        self.btn_back = RoundedBtn(
            text="<-", font_size='14sp', bg_color=(0.16, 0.16, 0.2, 1), radius=9,
            size_hint=(0.11, 0.055), pos_hint={'x': 0.03, 'y': 0.91}
        )
        self.btn_back.bind(on_press=self.cancel_and_return_studio)
        self.root_layout.add_widget(self.btn_back)
        self.lbl_header = Label(text="Change Background (25+)", font_size='16sp', bold=True, pos_hint={'center_x': 0.52, 'y': 0.44})
        self.root_layout.add_widget(self.lbl_header)

        self.scroll = ScrollView(size_hint=(0.94, 0.65), pos_hint={'x': 0.03, 'y': 0.21})
        self.grid = GridLayout(cols=3, spacing=10, size_hint_y=None, padding=6)
        self.grid.bind(minimum_height=self.grid.setter('height'))
        self.scroll.bind(size=self._sync_nine_card_layout)
        self.scroll.add_widget(self.grid)
        self.root_layout.add_widget(self.scroll)

        self.lbl_status = Label(
            text='Select a background', font_size='13sp', bold=True,
            color=(1.0, 0.72, 0.22, 1), pos_hint={'center_x': 0.34, 'y': -0.37}
        )
        self.root_layout.add_widget(self.lbl_status)
        self.btn_next = RoundedBtn(
            text="Done", font_size='14sp', bold=True, bg_color=(1, 0.55, 0, 1), radius=10,
            size_hint=(0.24, 0.058), pos_hint={'x': 0.73, 'y': 0.095}
        )
        self.btn_next.bind(on_press=self.apply_and_return_studio)
        self.root_layout.add_widget(self.btn_next)
        self.add_widget(self.root_layout)

    def cancel_and_return_studio(self, *args):
        self.manager.current = 'studio'

    def apply_and_return_studio(self, *args):
        studio = self.manager.get_screen('studio')
        if self.selected_bg_path:
            studio.change_stage_background(self.selected_bg_path)
        self.manager.current = 'studio'

    def _sync_nine_card_layout(self, *args):
        self.grid.cols = 3
        avail_h = float(self.scroll.height) - float(self.grid.padding[1] + self.grid.padding[3]) - 2.0 * float(self.grid.spacing[1])
        if avail_h > 30:
            new_h = max(48.0, avail_h / 3.0)
            if abs(new_h - self.card_height) > 0.5:
                self.card_height = new_h
                for card in self.all_cards:
                    card.height = self.card_height

    def on_enter(self):
        mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        apply_movie_orientation(mode)
        if mode == "landscape":
            self.btn_back.size_hint = (0.08, 0.085)
            self.btn_next.size_hint = (0.16, 0.09)
            self.btn_next.pos_hint = {'x': 0.81, 'y': 0.07}
        else:
            self.btn_back.size_hint = (0.11, 0.055)
            self.btn_next.size_hint = (0.24, 0.058)
            self.btn_next.pos_hint = {'x': 0.73, 'y': 0.095}
        self._sync_nine_card_layout()
        self.populate_backgrounds()
        Clock.schedule_once(self._sync_nine_card_layout, 0.05)

    def populate_backgrounds(self):
        self.grid.clear_widgets()
        self.cards.clear()
        self.all_cards.clear()
        self.grid.cols = 3

        import_box = BoxLayout(orientation='vertical', padding=5, spacing=4, size_hint_y=None, height=self.card_height)
        style_focus_shadow_card(import_box, fill_rgba=(0.12, 0.12, 0.16, 0.28), selected=False, radius=16)
        btn_import_card = RoundedBtn(
            text="+\nImport BG", font_size='10sp', bold=True,
            bg_color=(1, 0.72, 0.05, 1), color=(0.1, 0.1, 0.1, 1), radius=9
        )
        btn_import_card.bind(on_press=self.import_custom_bg)
        import_box.add_widget(btn_import_card)
        self.grid.add_widget(import_box)
        self.all_cards.append(import_box)

        bg_names = {
            "bg_01_village": "Gaon Subah", "bg_02_sunset": "Nadi Sham", "bg_03_jungle": "Jungle Jharna",
            "bg_04_desert": "Registan", "bg_05_space": "Antariksh", "bg_06_ocean": "Samundar",
            "bg_07_school": "School Class", "bg_08_hospital": "Hospital", "bg_09_police": "Police Thana",
            "bg_10_railway": "Railway Station", "bg_11_mountain": "Pahad Choti", "bg_12_rain": "Barish Gali",
            "bg_13_diwali": "Diwali Raat", "bg_14_castle": "Bhootiya Mahal", "bg_15_farm": "Khet Khaliyan",
            "bg_16_kitchen": "Rasoi Ghar", "bg_17_bedroom": "Bedroom", "bg_18_temple": "Mandir Aangan",
            "bg_19_stadium": "Cricket Ground", "bg_20_mela": "Mela Park", "bg_21_camp": "Jungle Camp",
            "bg_22_bus": "Bus Adda", "bg_23_garden": "City Garden", "bg_24_candy": "Candy World",
            "bg_25_lab": "Sci-Fi Lab"
        }
        for fpath in sorted(glob.glob("assets/bg_*.png") + glob.glob("assets/custom_bg_*.*")):
            base = os.path.splitext(os.path.basename(fpath))[0]
            label_title = bg_names.get(base, "My Custom BG")
            card = BoxLayout(orientation='vertical', padding=5, spacing=3, size_hint_y=None, height=self.card_height)
            is_sel = (fpath == self.selected_bg_path)
            style_focus_shadow_card(
                card,
                fill_rgba=(0.18, 0.13, 0.08, 0.34) if is_sel else (0.08, 0.08, 0.12, 0.22),
                selected=is_sel,
                radius=16,
            )
            btn_img = Button(background_normal=fpath, background_down=fpath)
            btn_img.bind(on_press=lambda inst, p=fpath, t=label_title: self.select_bg(p, t))
            card.add_widget(btn_img)
            lbl_text = f"✓ {label_title}" if is_sel else label_title
            lbl = Label(
                text=lbl_text,
                size_hint_y=0.25,
                font_size='10sp',
                bold=True,
                color=(1.0, 0.78, 0.28, 1) if is_sel else (0.96, 0.97, 1.0, 1),
                shorten=True,
                shorten_from='right',
            )
            card.add_widget(lbl)
            self.grid.add_widget(card)
            self.cards[fpath] = card
            self.all_cards.append(card)

    def select_bg(self, path, title):
        self.selected_bg_path = path
        self.selected_bg_title = title
        self.lbl_status.text = f"Selected: {title}"
        self.populate_backgrounds()
        self._sync_nine_card_layout()

    def import_custom_bg(self, *args):
        file_path = pick_file_safe(title="Apna Background Chunein", filetypes=[("Images", "*.png *.jpg *.jpeg *.webp")])
        if file_path and os.path.exists(file_path):
            ext = os.path.splitext(file_path)[1]
            os.makedirs("assets", exist_ok=True)
            dest = f"assets/custom_bg_{int(time.time())}{ext}"
            shutil.copy(file_path, dest)
            self.selected_bg_path = dest
            self.selected_bg_title = "Custom BG"
            self.lbl_status.text = "Selected: Custom BG"
            self.populate_backgrounds()
            self._sync_nine_card_layout()


class CharSelectScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected_chars = []
        self.card_h = 120.0
        self.all_cards = []
        self.char_cards = {}
        self.root = FloatLayout()
        attach_full_screen_root(self, self.root)
        attach_blur_wallpaper_bg(self.root, center_shadow=False)

        self.btn_back = RoundedBtn(
            text="<-", font_size='14sp', bg_color=(0.16, 0.16, 0.2, 1), radius=9,
            size_hint=(0.11, 0.055), pos_hint={'x': 0.03, 'y': 0.91}
        )
        self.btn_back.bind(on_press=self.cancel_and_return_studio)
        self.root.add_widget(self.btn_back)
        self.lbl_title = Label(text="Select Upto 10 Characters (38)", font_size='16sp', bold=True, pos_hint={'center_x': 0.46, 'y': 0.44})
        self.root.add_widget(self.lbl_title)
        self.btn_pro = RoundedBtn(
            text="38 Pro", font_size='11sp', bold=True, bg_color=(1, 0.58, 0.05, 1), radius=10,
            size_hint=(0.16, 0.055), pos_hint={'x': 0.81, 'y': 0.91}
        )
        self.root.add_widget(self.btn_pro)
        self.scroll = ScrollView(size_hint=(0.94, 0.65), pos_hint={'x': 0.03, 'y': 0.21})
        self.grid = GridLayout(cols=3, spacing=10, size_hint_y=None, padding=6)
        self.grid.bind(minimum_height=self.grid.setter('height'))
        self.scroll.bind(size=self._sync_nine_card_layout)
        self.scroll.add_widget(self.grid)
        self.root.add_widget(self.scroll)
        self.lbl_count = Label(
            text="Selected: 0 characters", font_size='13sp', bold=True,
            color=(1.0, 0.72, 0.22, 1), pos_hint={'x': -0.25, 'y': -0.37}
        )
        self.root.add_widget(self.lbl_count)
        self.btn_next = RoundedBtn(
            text="Done", font_size='14sp', bold=True, bg_color=(1, 0.55, 0, 1), radius=10,
            size_hint=(0.24, 0.058), pos_hint={'x': 0.73, 'y': 0.095}
        )
        self.btn_next.bind(on_press=self.apply_and_return_studio)
        self.root.add_widget(self.btn_next)
        self.add_widget(self.root)

    def _sync_nine_card_layout(self, *args):
        self.grid.cols = 3
        avail_h = float(self.scroll.height) - float(self.grid.padding[1] + self.grid.padding[3]) - 2.0 * float(self.grid.spacing[1])
        if avail_h > 30:
            new_h = max(48.0, avail_h / 3.0)
            if abs(new_h - self.card_h) > 0.5:
                self.card_h = new_h
                for card in self.all_cards:
                    card.height = self.card_h

    def on_enter(self):
        studio = self.manager.get_screen('studio')
        self.selected_chars = [a.char_id for a in studio.actors]
        self.lbl_count.text = f"Selected: {len(self.selected_chars)} characters"

        mode = getattr(App.get_running_app(), 'movie_mode', 'portrait')
        apply_movie_orientation(mode)
        if mode == "landscape":
            self.btn_back.size_hint = (0.08, 0.085)
            self.btn_next.size_hint = (0.16, 0.09)
            self.btn_next.pos_hint = {'x': 0.81, 'y': 0.07}
        else:
            self.btn_back.size_hint = (0.11, 0.055)
            self.btn_pro.size_hint = (0.16, 0.055)
            self.btn_pro.pos_hint = {'x': 0.81, 'y': 0.91}
            self.lbl_count.pos_hint = {'x': -0.22, 'y': -0.37}
            self.btn_next.size_hint = (0.24, 0.058)
            self.btn_next.pos_hint = {'x': 0.73, 'y': 0.095}
        self._sync_nine_card_layout()
        self.build_character_grid()
        Clock.schedule_once(self._sync_nine_card_layout, 0.05)

    def build_character_grid(self):
        self.grid.clear_widgets()
        self.char_cards.clear()
        self.all_cards.clear()
        self.grid.cols = 3
        create_box = BoxLayout(orientation='vertical', padding=5, spacing=4, size_hint_y=None, height=self.card_h)
        style_focus_shadow_card(create_box, fill_rgba=(0.12, 0.12, 0.16, 0.28), selected=False, radius=16)
        btn_create = RoundedBtn(text="+\nCreate\nCharacter", font_size='10sp', bold=True, bg_color=(0.18, 0.18, 0.22, 1), radius=9)
        btn_create.bind(on_press=self.import_custom_character)
        create_box.add_widget(btn_create)
        self.grid.add_widget(create_box)
        self.all_cards.append(create_box)

        for img_path in sorted(glob.glob("assets/c*_happy.png") + glob.glob("assets/custom_char_*_happy.png")):
            cid = os.path.basename(img_path).replace("_happy.png", "")
            cname = CHAR_DISPLAY_NAMES.get(cid, cid.replace("custom_char_", "My Char "))
            card = BoxLayout(orientation='vertical', padding=5, spacing=3, size_hint_y=None, height=self.card_h)
            is_sel = (cid in self.selected_chars)
            style_focus_shadow_card(
                card,
                fill_rgba=(0.18, 0.13, 0.08, 0.34) if is_sel else (0.08, 0.08, 0.12, 0.22),
                selected=is_sel,
                radius=16,
            )
            btn_char = Button(background_normal=img_path, background_down=img_path)
            btn_char.bind(on_press=lambda inst, c=cid: self.toggle_char(c))
            card.add_widget(btn_char)
            lbl_text = f"✓ {cname}" if is_sel else cname
            lbl = Label(
                text=lbl_text,
                size_hint_y=0.25,
                font_size='10sp',
                bold=True,
                color=(1.0, 0.78, 0.28, 1) if is_sel else (0.96, 0.97, 1.0, 1),
                shorten=True,
                shorten_from='right',
            )
            card.add_widget(lbl)
            self.grid.add_widget(card)
            self.char_cards[cid] = card
            self.all_cards.append(card)

    def toggle_char(self, cid):
        if cid in self.selected_chars:
            self.selected_chars.remove(cid)
        else:
            if len(self.selected_chars) < 10:
                self.selected_chars.append(cid)
            else:
                self.lbl_count.text = "Max 10 characters allowed!"
                return
        self.lbl_count.text = f"Selected: {len(self.selected_chars)} characters"
        self.build_character_grid()
        self._sync_nine_card_layout()

    def import_custom_character(self, *args):
        file_path = pick_file_safe(title="Apna Cartoon PNG Chunein", filetypes=[("PNG Image", "*.png *.jpg *.jpeg")])
        if file_path and os.path.exists(file_path):
            cid = f"custom_char_{int(time.time())}"
            os.makedirs("assets", exist_ok=True)
            for suffix in EXPRESSIONS_20:
                shutil.copy(file_path, f"assets/{cid}_{suffix}.png")
            if len(self.selected_chars) < 10:
                self.selected_chars.append(cid)
            self.lbl_count.text = f"Selected: {len(self.selected_chars)} characters"
            self.build_character_grid()
            self._sync_nine_card_layout()

    def cancel_and_return_studio(self, *args):
        self.manager.current = 'studio'

    def apply_and_return_studio(self, *args):
        studio = self.manager.get_screen('studio')
        studio.update_stage_characters(self.selected_chars)
        self.manager.current = 'studio'
