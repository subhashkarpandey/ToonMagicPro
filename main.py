from kivy.config import Config
from kivy.utils import platform

if platform not in ('android', 'ios'):
    Config.set('graphics', 'width', '390')
    Config.set('graphics', 'height', '844')
    Config.set('graphics', 'resizable', '0')

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, FadeTransition

from app_shell.app_structure import (
    SplashScreen, HomeScreen, CreateNewScreen,
    BgSelectScreen, CharSelectScreen, StudioScreen, ProfileScreen
)
from media_exports.export_engine import ExportDetailsScreen


class ToonMagicProApp(App):
    movie_mode = "portrait"

    def build(self):
        sm = ScreenManager(transition=FadeTransition())
        sm.add_widget(SplashScreen(name='splash'))
        sm.add_widget(HomeScreen(name='home'))
        sm.add_widget(CreateNewScreen(name='create_new'))
        sm.add_widget(BgSelectScreen(name='bg_select'))
        sm.add_widget(CharSelectScreen(name='char_select'))
        sm.add_widget(StudioScreen(name='studio'))
        sm.add_widget(ProfileScreen(name='profile'))
        sm.add_widget(ExportDetailsScreen(name='export_details'))
        return sm


if __name__ == '__main__':
    ToonMagicProApp().run()
    
