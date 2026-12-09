from kivy.uix.floatlayout import FloatLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput

from media_exports.export_engine import RoundedBtn
from app_shell.ui_theme import style_frosted_panel, style_focus_shadow_card, VerticalZoomLine

FRAME_BETWEEN_EFFECTS = [
    "None",
    "Fade Cross",
    "Flash Cut",
    "Zoom In",
    "Slide Left",
    "Shake Hit",
]


def build_studio_ui_widgets(studio):
    """Builds Studio UI widgets with 9:16/16:9 right before Export and 4 equal right-rail buttons."""
    studio.lbl_edit_header = Label(
        text="Edit Character", font_size='15sp', bold=True,
        color=(1.0, 0.76, 0.25, 1), pos_hint={'center_x': 0.5, 'y': 0.455}, opacity=0
    )
    studio.root.add_widget(studio.lbl_edit_header)

    studio.top_quick_bar = BoxLayout(
        orientation='horizontal', spacing=6, size_hint=(None, None), size=(56, 48),
        pos_hint={'x': 0.015, 'top': 0.992}
    )
    btn_back = RoundedBtn(
        text="<-", font_size='16sp', bold=True, bg_color=(0.16, 0.16, 0.20, 0.92),
        radius=10, size_hint=(None, None), size=(56, 46)
    )
    btn_back.bind(on_press=studio.go_back_to_home)
    studio.top_quick_bar.add_widget(btn_back)
    studio.root.add_widget(studio.top_quick_bar)

    # 9:16 / 16:9 toggle placed directly to the left of Export (before Export)
    studio.top_export_bar = BoxLayout(
        orientation='horizontal', spacing=6, size_hint=(None, None), size=(136, 46),
        pos_hint={'right': 0.985, 'top': 0.990}
    )
    studio.btn_ratio_toggle = RoundedBtn(
        text="9:16", font_size='10sp', bold=True, bg_color=(0.22, 0.62, 0.42, 0.94),
        radius=10, size_hint=(None, None), size=(46, 46)
    )
    studio.btn_ratio_toggle.bind(on_press=studio.toggle_aspect_ratio)

    studio.btn_export = RoundedBtn(
        text="Export", font_size='13sp', bold=True, bg_color=(1, 0.58, 0, 0.96), radius=10,
        size_hint=(None, None), size=(84, 46)
    )
    studio.btn_export.bind(on_press=studio.toggle_export_mode_popup)
    studio.top_export_bar.add_widget(studio.btn_ratio_toggle)
    studio.top_export_bar.add_widget(studio.btn_export)
    studio.root.add_widget(studio.top_export_bar)

    # Left column: Undo, Redo, Layers, +Add
    studio.left_rail = BoxLayout(
        orientation='vertical', spacing=6, size_hint=(None, None), size=(62, 254),
        pos_hint={'x': 0.015, 'top': 0.925}
    )
    studio.ur_stack = BoxLayout(orientation='vertical', spacing=5, size_hint_y=None, height=104)
    btn_undo = RoundedBtn(text="Undo", font_size='11sp', bold=True, bg_color=(0.16, 0.16, 0.20, 0.90), radius=10, size_hint_y=None, height=49)
    btn_undo.bind(on_press=studio.undo_last_action)
    btn_redo = RoundedBtn(text="Redo", font_size='11sp', bold=True, bg_color=(0.16, 0.16, 0.20, 0.90), radius=10, size_hint_y=None, height=49)
    btn_redo.bind(on_press=studio.redo_last_action)
    studio.ur_stack.add_widget(btn_undo)
    studio.ur_stack.add_widget(btn_redo)

    studio.btn_layers = RoundedBtn(text="Layers", font_size='10sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.90), radius=12, size_hint_y=None, height=52)
    studio.btn_layers.bind(on_press=studio.toggle_bottom_layers_panel)
    btn_add_item = RoundedBtn(text="+ Add", font_size='10sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.90), radius=12, size_hint_y=None, height=52)
    btn_add_item.bind(on_press=studio.toggle_add_item_popup)
    for w in [studio.ur_stack, studio.btn_layers, btn_add_item]:
        studio.left_rail.add_widget(w)
    studio.root.add_widget(studio.left_rail)

    # Right column: 4 equal buttons (BG, Char, Play, +Frame)
    studio.right_rail = BoxLayout(
        orientation='vertical', spacing=7, size_hint=(None, None), size=(72, 229),
        pos_hint={'right': 0.985, 'top': 0.895}
    )
    btn_bg_side = RoundedBtn(text="BG", font_size='11sp', bold=True, bg_color=(0.20, 0.48, 0.80, 0.92), radius=12, size_hint_y=None, height=52)
    btn_bg_side.bind(on_press=lambda x: studio.go_screen('bg_select'))
    btn_char_side = RoundedBtn(text="Char", font_size='11sp', bold=True, bg_color=(0.85, 0.42, 0.12, 0.92), radius=12, size_hint_y=None, height=52)
    btn_char_side.bind(on_press=lambda x: studio.go_screen('char_select'))
    studio.btn_play = RoundedBtn(text="Play", font_size='11sp', bold=True, bg_color=(0.16, 0.16, 0.19, 0.92), radius=12, size_hint_y=None, height=52)
    studio.btn_play.bind(on_press=studio.start_preview)
    btn_add_f = RoundedBtn(text="+Frame", font_size='10sp', bold=True, bg_color=(0.18, 0.65, 0.35, 0.92), radius=12, size_hint_y=None, height=52)
    btn_add_f.bind(on_press=studio.capture_frame)
    for w in [btn_bg_side, btn_char_side, studio.btn_play, btn_add_f]:
        studio.right_rail.add_widget(w)
    studio.root.add_widget(studio.right_rail)

    studio.btn_voice = studio.btn_play
    studio.btn_mic = btn_add_f

    studio.zoom_line = VerticalZoomLine(on_scale_change=studio._on_zoom_line_change, pos=(-999, -999), opacity=0)
    studio.root.add_widget(studio.zoom_line)

    studio.dialogue_box = BoxLayout(orientation='horizontal', spacing=4, size_hint=(0.68, 0.055), pos_hint={'x': 0.16, 'y': -2})
    studio.dialogue_input = TextInput(hint_text="Dialogue likhein...", multiline=False, font_size='11sp')
    btn_ok_txt = RoundedBtn(text="Set", font_size='11sp', bold=True, bg_color=(0.2, 0.65, 0.35, 1), radius=8, size_hint_x=0.25)
    btn_ok_txt.bind(on_press=studio.apply_dialogue)
    studio.dialogue_box.add_widget(studio.dialogue_input)
    studio.dialogue_box.add_widget(btn_ok_txt)
    studio.root.add_widget(studio.dialogue_box)

    studio.timeline_panel = FloatLayout(size_hint=(1, 0.26), pos_hint={'x': 0, 'y': 0})
    style_frosted_panel(studio.timeline_panel, fill_rgba=(0.06, 0.06, 0.08, 0.38), radius=12)
    studio.timeline_panel.bind(on_touch_down=studio._on_timeline_panel_touch_down)

    studio.frame_scroll = ScrollView(size_hint=(0.94, 0.56), pos_hint={'x': 0.03, 'y': 0.38})
    studio.frame_strip = BoxLayout(orientation='horizontal', spacing=8, size_hint_x=None, padding=4)
    studio.frame_strip.bind(minimum_width=studio.frame_strip.setter('width'))
    studio.frame_scroll.add_widget(studio.frame_strip)
    studio.timeline_panel.add_widget(studio.frame_scroll)

    studio.js_bar = BoxLayout(orientation='horizontal', spacing=10, size_hint=(0.88, 0.25), pos_hint={'center_x': 0.5, 'y': 0.06})
    studio.btn_join = RoundedBtn(text="Join", font_size='12sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.90), radius=10)
    studio.btn_join.bind(on_press=studio.arm_join_mode)
    studio.btn_split = RoundedBtn(text="Split", font_size='12sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.90), radius=10)
    studio.btn_split.bind(on_press=studio.arm_split_mode)
    studio.btn_between_fx = RoundedBtn(text="Frame+FX", font_size='11sp', bold=True, bg_color=(0.14, 0.14, 0.17, 0.90), radius=10)
    studio.btn_between_fx.bind(on_press=studio.toggle_between_fx_popup)
    studio.js_bar.add_widget(studio.btn_join)
    studio.js_bar.add_widget(studio.btn_split)
    studio.js_bar.add_widget(studio.btn_between_fx)
    studio.timeline_panel.add_widget(studio.js_bar)
    studio.root.add_widget(studio.timeline_panel)

    studio.between_fx_popup = FloatLayout(size_hint=(0.82, 0.38), pos_hint={'center_x': 0.5, 'y': -2})
    style_focus_shadow_card(studio.between_fx_popup, fill_rgba=(0.10, 0.10, 0.13, 0.92), selected=True, radius=12)
    studio.between_fx_popup.add_widget(Label(
        text="Frame + Frame Effect", font_size='12sp', bold=True,
        color=(0.88, 0.62, 1, 1), pos_hint={'center_x': 0.36, 'y': 0.41}
    ))
    btn_bfx_close = RoundedBtn(
        text="X", font_size='10sp', bold=True, bg_color=(0.85, 0.25, 0.25, 1),
        radius=8, size_hint=(0.12, 0.14), pos_hint={'x': 0.85, 'y': 0.82}
    )
    btn_bfx_close.bind(on_press=studio.hide_between_fx_popup)
    studio.between_fx_popup.add_widget(btn_bfx_close)
    bfx_grid = GridLayout(cols=3, spacing=6, padding=8, size_hint=(1, 0.76), pos_hint={'x': 0, 'y': 0.03})
    for fx_name in FRAME_BETWEEN_EFFECTS:
        fb = RoundedBtn(text=fx_name, font_size='10sp', bold=True, bg_color=(0.20, 0.18, 0.28, 1), radius=8)
        fb.bind(on_press=lambda inst, fn=fx_name: studio.apply_between_frame_fx(fn))
        bfx_grid.add_widget(fb)
    studio.between_fx_popup.add_widget(bfx_grid)
    studio.root.add_widget(studio.between_fx_popup)

    studio.bottom_layers_panel = FloatLayout(size_hint=(1, 0.28), pos_hint={'x': 0, 'y': -2})
    style_frosted_panel(studio.bottom_layers_panel, fill_rgba=(0.06, 0.06, 0.09, 0.45), radius=12)

    studio.layers_scroll = ScrollView(size_hint=(0.94, 0.88), pos_hint={'x': 0.03, 'y': 0.06})
    studio.layers_strip = GridLayout(cols=1, spacing=6, size_hint_y=None, padding=[2, 4])
    studio.layers_strip.bind(minimum_height=studio.layers_strip.setter('height'))
    studio.layers_scroll.add_widget(studio.layers_strip)
    studio.bottom_layers_panel.add_widget(studio.layers_scroll)
    studio.root.add_widget(studio.bottom_layers_panel)

    studio.edit_panel = FloatLayout(size_hint=(1, 0.24), pos_hint={'x': 0, 'y': -2})
    style_focus_shadow_card(studio.edit_panel, fill_rgba=(0.08, 0.08, 0.11, 0.82), selected=False, radius=12)

    edit_tools = BoxLayout(orientation='horizontal', spacing=4, size_hint=(0.72, 0.50), pos_hint={'x': 0.02, 'y': 0.25})
    btn_del = RoundedBtn(text="Delete", font_size='9sp', bg_color=(0.15, 0.15, 0.18, 1), radius=8)
    btn_del.bind(on_press=studio.delete_selected_actor)
    btn_act = RoundedBtn(text="Actions", font_size='9sp', bold=True, bg_color=(0.25, 0.45, 0.85, 1), radius=8)
    btn_act.bind(on_press=lambda x: studio.open_library_browser("actions"))
    btn_scl = RoundedBtn(text="Scale", font_size='9sp', bg_color=(0.15, 0.15, 0.18, 1), radius=8)
    btn_scl.bind(on_press=studio.toggle_zoom_line)
    btn_exp = RoundedBtn(text="Mood", font_size='9sp', bold=True, bg_color=(0.55, 0.3, 0.75, 1), radius=8)
    btn_exp.bind(on_press=lambda x: studio.open_library_browser("expressions"))
    btn_rot = RoundedBtn(text="Rotate", font_size='9sp', bold=True, bg_color=(0.15, 0.15, 0.18, 1), radius=8)
    btn_rot.bind(on_press=studio.rotate_selected_actor)
    for b in [btn_del, btn_act, btn_scl, btn_exp, btn_rot]:
        edit_tools.add_widget(b)
    studio.edit_panel.add_widget(edit_tools)

    btn_done = RoundedBtn(
        text="Done", font_size='12sp', bold=True, bg_color=(1, 0.58, 0, 1), radius=10,
        size_hint=(0.20, 0.48), pos_hint={'x': 0.77, 'y': 0.26}
    )
    btn_done.bind(on_press=studio.exit_edit_mode)
    studio.edit_panel.add_widget(btn_done)
    studio.root.add_widget(studio.edit_panel)

    studio.add_item_popup = FloatLayout(size_hint=(0.76, 0.60), pos_hint={'center_x': 0.5, 'y': -2})
    style_focus_shadow_card(studio.add_item_popup, fill_rgba=(0.11, 0.11, 0.14, 0.92), selected=True, radius=12)

    pop_grid = GridLayout(cols=3, spacing=8, padding=10, size_hint=(1, 0.84), pos_hint={'x': 0, 'y': 0.14})
    menu_items = [
        ("Add Char", lambda x: studio.go_screen('char_select')),
        ("Background", lambda x: studio.go_screen('bg_select')),
        ("Vehicles", lambda x: studio.open_library_browser("vehicles")),
        ("Add Image", studio.menu_import_image),
        ("Memes/SFX", lambda x: studio.open_library_browser("memes")),
        ("Add Text", studio.menu_add_text),
        ("Actions", lambda x: studio.open_library_browser("actions")),
        ("VFX", lambda x: studio.open_library_browser("vfx")),
        ("Stickers", lambda x: studio.open_library_browser("stickers")),
        ("All Action", lambda x: studio.open_library_browser("actions_all")),
    ]
    for mtitle, mfunc in menu_items:
        mb = RoundedBtn(text=mtitle, font_size='10sp', bold=True, bg_color=(0.17, 0.17, 0.20, 1), radius=8)
        mb.bind(on_press=mfunc)
        pop_grid.add_widget(mb)

    btn_close_pop = RoundedBtn(
        text="Close", font_size='10sp', bold=True, bg_color=(1, 0.55, 0, 1), radius=8,
        size_hint=(0.30, 0.09), pos_hint={'center_x': 0.5, 'y': 0.02}
    )
    btn_close_pop.bind(on_press=studio.toggle_add_item_popup)
    studio.add_item_popup.add_widget(pop_grid)
    studio.add_item_popup.add_widget(btn_close_pop)
    studio.root.add_widget(studio.add_item_popup)

    studio.export_mode_popup = FloatLayout(size_hint=(0.66, 0.20), pos_hint={'center_x': 0.5, 'y': -2})
    style_focus_shadow_card(studio.export_mode_popup, fill_rgba=(0.09, 0.09, 0.13, 0.96), selected=True, radius=10)
    studio.export_mode_popup.add_widget(Label(
        text="Select Export Mode",
        font_size='11sp', bold=True, color=(1.0, 0.76, 0.25, 1),
        pos_hint={'center_x': 0.5, 'y': 0.76}
    ))
    btn_normal_exp = RoundedBtn(
        text="Normal Render", font_size='10sp', bold=True,
        bg_color=(0.18, 0.45, 0.78, 1), radius=8,
        size_hint=(0.43, 0.46), pos_hint={'x': 0.05, 'y': 0.14}
    )
    btn_normal_exp.bind(on_press=lambda x: studio.run_clean_export(movie_mode=False))
    btn_movie_exp = RoundedBtn(
        text="Movie Mode", font_size='10sp', bold=True,
        bg_color=(1.0, 0.58, 0.05, 1), radius=8,
        size_hint=(0.43, 0.46), pos_hint={'x': 0.52, 'y': 0.14}
    )
    btn_movie_exp.bind(on_press=lambda x: studio.run_clean_export(movie_mode=True))
    studio.export_mode_popup.add_widget(btn_normal_exp)
    studio.export_mode_popup.add_widget(btn_movie_exp)
    studio.root.add_widget(studio.export_mode_popup)

    studio.lib_popup = FloatLayout(size_hint=(0.80, 0.68), pos_hint={'center_x': 0.5, 'y': -2})
    style_focus_shadow_card(studio.lib_popup, fill_rgba=(0.09, 0.09, 0.12, 0.94), selected=True, radius=12)

    studio.lib_title = Label(text="Library", font_size='14sp', bold=True, pos_hint={'center_x': 0.35, 'y': 0.44})
    studio.lib_popup.add_widget(studio.lib_title)

    studio.btn_lib_import = RoundedBtn(
        text="+ Import", font_size='10sp', bold=True, bg_color=(0.2, 0.65, 0.35, 1),
        radius=8, size_hint=(0.24, 0.07), pos_hint={'x': 0.56, 'y': 0.905}
    )
    studio.btn_lib_import.bind(on_press=studio.import_into_current_library)
    studio.lib_popup.add_widget(studio.btn_lib_import)

    btn_lib_close = RoundedBtn(
        text="X", font_size='11sp', bold=True, bg_color=(0.85, 0.25, 0.25, 1),
        radius=8, size_hint=(0.11, 0.07), pos_hint={'x': 0.85, 'y': 0.905}
    )
    btn_lib_close.bind(on_press=studio.close_library_browser)
    studio.lib_popup.add_widget(btn_lib_close)

    studio.lib_scroll = ScrollView(size_hint=(0.94, 0.84), pos_hint={'x': 0.03, 'y': 0.03})
    studio.lib_grid = GridLayout(cols=4, spacing=8, size_hint_y=None, padding=4)
    studio.lib_grid.bind(minimum_height=studio.lib_grid.setter('height'))
    studio.lib_scroll.add_widget(studio.lib_grid)
    studio.lib_popup.add_widget(studio.lib_scroll)
    studio.root.add_widget(studio.lib_popup)
    
