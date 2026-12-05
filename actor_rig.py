import os
import random
import math
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.scatter import Scatter
from kivy.graphics import Color, Line, Ellipse, RoundedRectangle, PushMatrix, PopMatrix, Rotate
from kivy.clock import Clock

try:
    from ui_theme import RoundedBtn
except Exception:
    try:
        from media_exports.export_engine import RoundedBtn
    except Exception:
        from kivy.uix.button import Button as RoundedBtn

CHAR_DISPLAY_NAMES = {
    "c01_dadaji": "Dada Ji", "c02_dadima": "Dadi Ma", "c03_ramu": "Kisan Ramu",
    "c04_sethji": "Seth Ji", "c05_pooja": "Pooja Ji", "c06_rani": "Rani Didi",
    "c07_chhotu": "Chhotu", "c08_pinky": "Pinky", "c09_veer": "Insp. Veer",
    "c10_priya": "Dr. Priya", "c11_aarav": "Aarav", "c12_meera": "Meera",
    "c13_chacha": "Chacha Ji", "c14_aunty": "Rekha Aunty", "c15_dev": "Prof. Dev",
    "c16_kavya": "Kavya", "c17_bunty": "Chef Bunty", "c18_harpreet": "Harpreet",
    "c19_advraj": "Adv. Raj", "c20_munna": "Munna", "c21_tina": "Tina",
    "c22_sunita": "Sunita Ji", "c23_vikram": "Vikram", "c24_zoya": "Sci. Zoya",
    "c25_kabir": "Kabir", "c26_nanaji": "Nana Ji", "c27_nanima": "Nani Ma",
    "c28_rohan": "Rohan", "c29_ananya": "Ananya", "c30_sam": "Jadugar Sam",
    "c31_pandit": "Pandit Ji", "c32_robo": "Robo Max",
    "c33_cow": "Gaay", "c34_buffalo": "Bhains", "c35_dog": "Kutta",
    "c36_goat": "Bakri", "c37_elephant": "Hathi", "c38_snake": "Saanp",
}

CHAR_PALETTE = {
    "c01_dadaji": ((0.88, 0.71, 0.58), (0.97, 0.96, 0.92), (0.94, 0.93, 0.89)),
    "c02_dadima": ((0.90, 0.73, 0.61), (0.88, 0.45, 0.19), (0.80, 0.37, 0.13)),
    "c03_ramu": ((0.83, 0.63, 0.50), (0.97, 0.77, 0.16), (0.97, 0.96, 0.94)),
    "c04_sethji": ((0.90, 0.72, 0.60), (0.98, 0.69, 0.20), (0.43, 0.73, 0.88)),
    "c05_pooja": ((0.95, 0.77, 0.65), (0.92, 0.21, 0.37), (0.82, 0.13, 0.29)),
    "c06_rani": ((0.94, 0.76, 0.64), (0.17, 0.60, 0.72), (0.11, 0.49, 0.60)),
    "c07_chhotu": ((0.94, 0.77, 0.65), (0.92, 0.25, 0.21), (0.17, 0.33, 0.60)),
    "c08_pinky": ((0.96, 0.80, 0.69), (0.96, 0.37, 0.60), (1.0, 0.72, 0.84)),
    "c09_veer": ((0.84, 0.65, 0.52), (0.68, 0.56, 0.35), (0.60, 0.49, 0.29)),
    "c10_priya": ((0.95, 0.78, 0.66), (0.97, 0.98, 1.0), (0.17, 0.45, 0.64)),
    "c11_aarav": ((0.92, 0.74, 0.61), (0.19, 0.52, 0.86), (0.16, 0.20, 0.29)),
    "c12_meera": ((0.95, 0.78, 0.67), (0.88, 0.25, 0.52), (0.96, 0.92, 0.94)),
    "c13_chacha": ((0.86, 0.67, 0.54), (0.29, 0.60, 0.41), (0.94, 0.93, 0.90)),
    "c14_aunty": ((0.91, 0.73, 0.61), (0.72, 0.16, 0.32), (0.64, 0.12, 0.27)),
    "c15_dev": ((0.88, 0.69, 0.58), (0.45, 0.31, 0.23), (0.21, 0.19, 0.18)),
    "c16_kavya": ((0.90, 0.72, 0.60), (0.17, 0.68, 0.60), (0.15, 0.21, 0.33)),
    "c17_bunty": ((0.94, 0.76, 0.62), (0.98, 0.98, 1.0), (0.17, 0.18, 0.21)),
    "c18_harpreet": ((0.89, 0.70, 0.58), (0.21, 0.49, 0.80), (0.96, 0.96, 0.97)),
    "c19_advraj": ((0.87, 0.69, 0.57), (0.13, 0.14, 0.16), (0.13, 0.14, 0.16)),
    "c20_munna": ((0.89, 0.70, 0.58), (0.25, 0.72, 0.37), (0.19, 0.23, 0.33)),
    "c21_tina": ((0.95, 0.78, 0.67), (0.96, 0.80, 0.21), (0.25, 0.45, 0.72)),
    "c22_sunita": ((0.93, 0.75, 0.63), (0.17, 0.60, 0.49), (0.13, 0.50, 0.41)),
    "c23_vikram": ((0.82, 0.63, 0.51), (0.17, 0.18, 0.21), (0.13, 0.17, 0.27)),
    "c24_zoya": ((0.94, 0.76, 0.64), (0.94, 0.96, 0.98), (0.17, 0.33, 0.49)),
    "c25_kabir": ((0.87, 0.69, 0.56), (0.90, 0.37, 0.17), (0.16, 0.18, 0.24)),
    "c26_nanaji": ((0.86, 0.69, 0.57), (0.88, 0.92, 0.96), (0.94, 0.94, 0.94)),
    "c27_nanima": ((0.90, 0.72, 0.61), (0.60, 0.37, 0.72), (0.52, 0.29, 0.64)),
    "c28_rohan": ((0.94, 0.76, 0.64), (0.84, 0.21, 0.21), (0.17, 0.19, 0.24)),
    "c29_ananya": ((0.95, 0.77, 0.65), (0.98, 0.56, 0.17), (0.96, 0.94, 0.90)),
    "c30_sam": ((0.90, 0.72, 0.60), (0.33, 0.14, 0.52), (0.14, 0.09, 0.22)),
    "c31_pandit": ((0.90, 0.72, 0.60), (0.96, 0.52, 0.13), (0.97, 0.96, 0.94)),
    "c32_robo": ((0.72, 0.76, 0.82), (0.25, 0.54, 0.84), (0.21, 0.25, 0.31)),
}

VOICE_PROFILES = [
    ("Ladka", 0.92),
    ("Ladki", 1.38),
    ("Aunty", 1.25),
    ("Dada", 0.68),
    ("Dadi", 1.15),
    ("Bacha", 1.52),
    ("Bachi", 1.68),
]

EXPRESSIONS_20 = [
    "happy", "angry", "sad", "shock", "laugh", "cry", "wink", "love",
    "fear", "confused", "evil", "sleepy", "cool", "think", "sick", "proud", "shy", "shout", "open", "blink"
]

LIVE_ACTIONS_25 = [
    "Stop Action", "Run (Bhagna)", "Walk (Chalna)", "Slap (Thappad)", "Punch (Maarna)",
    "Jump (Koodna)", "Dance (Naachna)", "Wave Hand", "Nod Head (Haan)", "Shake Head (Na)",
    "Shiver (Kaanpna)", "Kick (Laat)", "Cheer (Khushi)", "Crying Shake", "Laugh Bounce",
    "Tiptoe Sneak", "Fast Sprint", "Dizzy Spin", "Salute", "Push",
    "Sit Bounce", "Fly Float", "Stomp Angry", "Guard Fight", "Victory Pose"
]

FIXED_UARM_LEN = 26.0
FIXED_FARM_LEN = 26.0
FIXED_THIGH_LEN = 30.0
FIXED_SHIN_LEN = 32.0


def _lerp(a, b, t):
    return a + (b - a) * t


def _lock_len(ox, oy, fixed_len):
    dist = math.hypot(ox, oy)
    if dist < 1e-4:
        return [0.0, -fixed_len]
    scale = fixed_len / dist
    return [ox * scale, oy * scale]


def _angle_from_offset(ox, oy):
    return math.degrees(math.atan2(ox, -oy))


def _offset_from_angle(deg, fixed_len):
    rad = math.radians(deg)
    return [math.sin(rad) * fixed_len, -math.cos(rad) * fixed_len]


def _rotate_pt(px, py, cx, cy, deg):
    if abs(deg) < 1e-5:
        return px, py
    rad = math.radians(deg)
    ca = math.cos(rad)
    sa = math.sin(rad)
    dx = px - cx
    dy = py - cy
    return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca


class LimbImage(Image):
    def __init__(self, pivot_ratio=(0.5, 0.15), **kwargs):
        super().__init__(**kwargs)
        self.angle = 0.0
        self.pivot_ratio = pivot_ratio
        self.rot_inst = Rotate(angle=0, origin=(0, 0))
        self.canvas.before.insert(0, PushMatrix())
        self.canvas.before.insert(1, self.rot_inst)
        self.canvas.after.add(PopMatrix())
        self.bind(pos=self._sync_pivot, size=self._sync_pivot)

    def set_angle(self, deg):
        self.angle = deg
        self.rot_inst.angle = deg
        self._sync_pivot()

    def _sync_pivot(self, *args):
        px = self.x + self.width * self.pivot_ratio[0]
        py = self.y + self.height * self.pivot_ratio[1]
        self.rot_inst.origin = (px, py)


class BoneRiggedActor(FloatLayout):
    def __init__(self, char_id="c03_ramu", **kwargs):
        super().__init__(**kwargs)
        self.char_id = char_id
        self.is_animal = any(k in char_id for k in ("cow", "buffalo", "dog", "goat", "elephant", "snake"))
        self.size_hint = (None, None)
        self.size = (145, 160) if self.is_animal else (140, 250)

        self.mood = "happy"
        self.is_speaking = False
        self.is_blinking = False
        self.is_selected = False
        self.edit_mode = False
        self.body_frozen = False
        self.scale_val = 1.0
        self.body_rot_angle = 0.0
        self.neck_off = [0.0, 0.0]
        self.waist_off = [0.0, 0.0]

        if "dada" in char_id or "nana" in char_id:
            self.voice_idx = 3
        elif "dadi" in char_id or "nani" in char_id:
            self.voice_idx = 4
        elif "aunty" in char_id:
            self.voice_idx = 2
        elif "chhotu" in char_id or "aarav" in char_id or "bunty" in char_id or "munna" in char_id:
            self.voice_idx = 5
        elif "pinky" in char_id or "tina" in char_id:
            self.voice_idx = 6
        elif any(k in char_id for k in ("pooja", "rani", "priya", "meera", "kavya", "sunita", "zoya", "ananya")):
            self.voice_idx = 1
        else:
            self.voice_idx = 0

        self.active_bone = None
        self.live_action = "Stop Action"
        self.action_phase = 0.0

        self._hold_ready_to_drag = False
        self._hold_timer = None
        self._touch_moved = False
        self._last_tap_time = 0.0

        self.l_elbow_off = _lock_len(-14, -22, FIXED_UARM_LEN)
        self.l_hand_off = _lock_len(-2, -26, FIXED_FARM_LEN)
        self.r_elbow_off = _lock_len(14, -22, FIXED_UARM_LEN)
        self.r_hand_off = _lock_len(2, -26, FIXED_FARM_LEN)
        self.l_knee_off = _lock_len(-4, -30, FIXED_THIGH_LEN)
        self.l_foot_off = _lock_len(-2, -32, FIXED_SHIN_LEN)
        self.r_knee_off = _lock_len(4, -30, FIXED_THIGH_LEN)
        self.r_foot_off = _lock_len(2, -32, FIXED_SHIN_LEN)

        if not self.is_animal and os.path.exists(f"assets/parts/{char_id}_torso.png"):
            self.modular = True
            head_init = f"assets/parts/{char_id}_head_happy.png"
            if not os.path.exists(head_init):
                head_init = f"assets/{char_id}_happy.png"
            self.torso = LimbImage(source=f"assets/parts/{char_id}_torso.png", pivot_ratio=(0.5, 0.5), size_hint=(None, None), allow_stretch=True)
            self.head = LimbImage(source=head_init, pivot_ratio=(0.5, 0.14), size_hint=(None, None), allow_stretch=True)
            self.add_widget(self.torso)
            self.add_widget(self.head)
        else:
            self.modular = False
            anim_init = f"assets/{char_id}_happy.png"
            self.animal_sprite = LimbImage(source=anim_init if os.path.exists(anim_init) else "", pivot_ratio=(0.5, 0.5), size_hint=(None, None), allow_stretch=True)
            self.add_widget(self.animal_sprite)

        self.head_mic_btn = RoundedBtn(
            text="MIC", font_size='10sp', bold=True,
            bg_color=(0.08, 0.08, 0.10, 0.96), border_col=(1, 0.58, 0, 1), radius=18,
            size_hint=(None, None), size=(36, 36),
            opacity=0, disabled=True, pos=(-999, -999)
        )
        self.head_mic_btn.bind(on_press=self.on_head_mic_click, on_release=self.on_head_mic_release)
        self.add_widget(self.head_mic_btn)

        self.bind(pos=self.layout_parts, size=self.layout_parts)
        self.layout_parts()

        Clock.schedule_interval(self.trigger_blink, random.uniform(2.2, 3.6))
        Clock.schedule_interval(self.step_live_action, 0.05)

    def rotate_360(self, step_deg=45.0):
        self.body_rot_angle = (self.body_rot_angle + step_deg) % 360.0
        self.layout_parts()

    def _enforce_fixed_lengths(self):
        self.l_elbow_off = _lock_len(self.l_elbow_off[0], self.l_elbow_off[1], FIXED_UARM_LEN)
        self.l_hand_off = _lock_len(self.l_hand_off[0], self.l_hand_off[1], FIXED_FARM_LEN)
        self.r_elbow_off = _lock_len(self.r_elbow_off[0], self.r_elbow_off[1], FIXED_UARM_LEN)
        self.r_hand_off = _lock_len(self.r_hand_off[0], self.r_hand_off[1], FIXED_FARM_LEN)
        self.l_knee_off = _lock_len(self.l_knee_off[0], self.l_knee_off[1], FIXED_THIGH_LEN)
        self.l_foot_off = _lock_len(self.l_foot_off[0], self.l_foot_off[1], FIXED_SHIN_LEN)
        self.r_knee_off = _lock_len(self.r_knee_off[0], self.r_knee_off[1], FIXED_THIGH_LEN)
        self.r_foot_off = _lock_len(self.r_foot_off[0], self.r_foot_off[1], FIXED_SHIN_LEN)

    def get_pose_snapshot(self):
        self._enforce_fixed_lengths()
        return {
            "char_id": self.char_id, "pos": (float(self.x), float(self.y)),
            "scale_val": float(self.scale_val), "body_rot_angle": float(self.body_rot_angle),
            "neck_off": list(self.neck_off), "waist_off": list(self.waist_off),
            "mood": self.mood, "head_angle": float(self.head.angle) if self.modular else 0.0,
            "l_elbow_off": list(self.l_elbow_off), "l_hand_off": list(self.l_hand_off),
            "r_elbow_off": list(self.r_elbow_off), "r_hand_off": list(self.r_hand_off),
            "l_knee_off": list(self.l_knee_off), "l_foot_off": list(self.l_foot_off),
            "r_knee_off": list(self.r_knee_off), "r_foot_off": list(self.r_foot_off),
        }

    def apply_pose_snapshot(self, snap):
        if not snap:
            return
        self.scale_val = snap.get("scale_val", 1.0)
        self.body_rot_angle = snap.get("body_rot_angle", 0.0)
        self.neck_off = list(snap.get("neck_off", [0.0, 0.0]))
        self.waist_off = list(snap.get("waist_off", [0.0, 0.0]))
        self.mood = snap.get("mood", "happy")
        self.l_elbow_off = list(snap.get("l_elbow_off", self.l_elbow_off))
        self.l_hand_off = list(snap.get("l_hand_off", self.l_hand_off))
        self.r_elbow_off = list(snap.get("r_elbow_off", self.r_elbow_off))
        self.r_hand_off = list(snap.get("r_hand_off", self.r_hand_off))
        self.l_knee_off = list(snap.get("l_knee_off", self.l_knee_off))
        self.l_foot_off = list(snap.get("l_foot_off", self.l_foot_off))
        self.r_knee_off = list(snap.get("r_knee_off", self.r_knee_off))
        self.r_foot_off = list(snap.get("r_foot_off", self.r_foot_off))
        self._enforce_fixed_lengths()
        if self.modular:
            self.head.set_angle(snap.get("head_angle", 0.0))
        px, py = snap.get("pos", (self.x, self.y))
        self.pos = (px, py)
        self._clamp_to_parent()
        self.refresh_face()
        self.layout_parts()

    def apply_interpolated_pose(self, s1, s2, t):
        t = max(0.0, min(1.0, t))
        ease = t * t * (3.0 - 2.0 * t)
        p1 = s1.get("pos", (self.x, self.y))
        p2 = s2.get("pos", p1)
        nx = _lerp(p1[0], p2[0], ease)
        ny = _lerp(p1[1], p2[1], ease)
        self.scale_val = _lerp(s1.get("scale_val", 1.0), s2.get("scale_val", 1.0), ease)
        self.body_rot_angle = _lerp(s1.get("body_rot_angle", 0.0), s2.get("body_rot_angle", 0.0), ease)
        n1 = s1.get("neck_off", [0.0, 0.0])
        n2 = s2.get("neck_off", [0.0, 0.0])
        w1 = s1.get("waist_off", [0.0, 0.0])
        w2 = s2.get("waist_off", [0.0, 0.0])
        self.neck_off = [_lerp(n1[0], n2[0], ease), _lerp(n1[1], n2[1], ease)]
        self.waist_off = [_lerp(w1[0], w2[0], ease), _lerp(w1[1], w2[1], ease)]

        def _interp_fixed(key, default_off, fixed_len):
            o1 = s1.get(key, default_off)
            o2 = s2.get(key, default_off)
            ang = _lerp(_angle_from_offset(o1[0], o1[1]), _angle_from_offset(o2[0], o2[1]), ease)
            return _offset_from_angle(ang, fixed_len)

        self.l_elbow_off = _interp_fixed("l_elbow_off", self.l_elbow_off, FIXED_UARM_LEN)
        self.l_hand_off = _interp_fixed("l_hand_off", self.l_hand_off, FIXED_FARM_LEN)
        self.r_elbow_off = _interp_fixed("r_elbow_off", self.r_elbow_off, FIXED_UARM_LEN)
        self.r_hand_off = _interp_fixed("r_hand_off", self.r_hand_off, FIXED_FARM_LEN)
        self.l_knee_off = _interp_fixed("l_knee_off", self.l_knee_off, FIXED_THIGH_LEN)
        self.l_foot_off = _interp_fixed("l_foot_off", self.l_foot_off, FIXED_SHIN_LEN)
        self.r_knee_off = _interp_fixed("r_knee_off", self.r_knee_off, FIXED_THIGH_LEN)
        self.r_foot_off = _interp_fixed("r_foot_off", self.r_foot_off, FIXED_SHIN_LEN)
        if self.modular:
            self.head.set_angle(_lerp(s1.get("head_angle", 0.0), s2.get("head_angle", 0.0), ease))
        self.mood = s2.get("mood", "happy") if ease > 0.65 else s1.get("mood", "happy")
        self.pos = (nx, ny)
        self._clamp_to_parent()
        self.refresh_face()
        self.layout_parts()

    def _clamp_to_parent(self):
        if not self.parent:
            return
        w = self.width * self.scale_val
        h = self.height * self.scale_val
        keep_x = w * 0.60
        keep_y = h * 0.60
        min_x = self.parent.x - w + keep_x
        max_x = self.parent.right - keep_x
        min_y = self.parent.y - h + keep_y
        max_y = self.parent.top - keep_y
        if max_x < min_x:
            min_x = max_x = self.parent.x
        if max_y < min_y:
            min_y = max_y = self.parent.y
        self.x = max(min_x, min(max_x, self.x))
        self.y = max(min_y, min(max_y, self.y))

    def trigger_blink(self, dt):
        if self.is_speaking:
            return
        self.is_blinking = True
        self.refresh_face()
        Clock.schedule_once(self._end_blink, 0.18)

    def _end_blink(self, dt):
        self.is_blinking = False
        self.refresh_face()

    def refresh_face(self):
        state = "open" if self.is_speaking else ("blink" if self.is_blinking else self.mood)
        if self.modular:
            p = f"assets/parts/{self.char_id}_head_{state}.png"
            if os.path.exists(p):
                self.head.source = p
                self.head.reload()
        else:
            p = f"assets/{self.char_id}_{state}.png"
            if os.path.exists(p):
                self.animal_sprite.source = p
                self.animal_sprite.reload()

    def reset_limbs(self):
        self.l_elbow_off = _lock_len(-14, -22, FIXED_UARM_LEN)
        self.l_hand_off = _lock_len(-2, -26, FIXED_FARM_LEN)
        self.r_elbow_off = _lock_len(14, -22, FIXED_UARM_LEN)
        self.r_hand_off = _lock_len(2, -26, FIXED_FARM_LEN)
        self.l_knee_off = _lock_len(-4, -30, FIXED_THIGH_LEN)
        self.l_foot_off = _lock_len(-2, -32, FIXED_SHIN_LEN)
        self.r_knee_off = _lock_len(4, -30, FIXED_THIGH_LEN)
        self.r_foot_off = _lock_len(2, -32, FIXED_SHIN_LEN)
        self.neck_off = [0.0, 0.0]
        self.waist_off = [0.0, 0.0]
        self.body_rot_angle = 0.0
        if self.modular:
            self.head.set_angle(0)

    def step_live_action(self, dt):
        if self.live_action == "Stop Action" or self.body_frozen:
            return
        self.action_phase += 0.28
        s = math.sin(self.action_phase)
        c = math.cos(self.action_phase)
        if self.modular:
            if "Run" in self.live_action or "Sprint" in self.live_action:
                spd = 4.5 if "Sprint" in self.live_action else 2.5
                self.l_knee_off = _lock_len(s * 22, -26 + abs(s) * 8, FIXED_THIGH_LEN)
                self.l_foot_off = _lock_len(s * 12 - 4, -28 + max(0, s) * 8, FIXED_SHIN_LEN)
                self.r_knee_off = _lock_len(-s * 22, -26 + abs(c) * 8, FIXED_THIGH_LEN)
                self.r_foot_off = _lock_len(-s * 12 - 4, -28 + max(0, -s) * 8, FIXED_SHIN_LEN)
                self.l_elbow_off = _lock_len(-14 - s * 18, -18, FIXED_UARM_LEN)
                self.l_hand_off = _lock_len(6 - s * 14, -22 + abs(s) * 8, FIXED_FARM_LEN)
                self.r_elbow_off = _lock_len(14 + s * 18, -18, FIXED_UARM_LEN)
                self.r_hand_off = _lock_len(8 + s * 14, -22 + abs(c) * 8, FIXED_FARM_LEN)
                self.head.set_angle(s * 8)
                self.x += spd
                self._clamp_to_parent()
            elif "Walk" in self.live_action or "Sneak" in self.live_action:
                self.l_knee_off = _lock_len(s * 12, -28, FIXED_THIGH_LEN)
                self.l_foot_off = _lock_len(s * 8, -30, FIXED_SHIN_LEN)
                self.r_knee_off = _lock_len(-s * 12, -28, FIXED_THIGH_LEN)
                self.r_foot_off = _lock_len(-s * 8, -30, FIXED_SHIN_LEN)
                self.l_elbow_off = _lock_len(-14 - s * 10, -20, FIXED_UARM_LEN)
                self.r_elbow_off = _lock_len(14 + s * 10, -20, FIXED_UARM_LEN)
                self.x += 1.4
                self._clamp_to_parent()
            elif "Slap" in self.live_action or "Punch" in self.live_action:
                self.r_elbow_off = _lock_len(24, 6 + s * 12, FIXED_UARM_LEN)
                self.r_hand_off = _lock_len(-14 - s * 12, 20 + s * 10, FIXED_FARM_LEN)
                self.head.set_angle(s * 12)
            elif "Jump" in self.live_action or "Bounce" in self.live_action:
                self.y += s * 4.5
                self._clamp_to_parent()
                self.l_elbow_off = _lock_len(-24, 14, FIXED_UARM_LEN)
                self.r_elbow_off = _lock_len(24, 14, FIXED_UARM_LEN)
            elif "Dance" in self.live_action or "Cheer" in self.live_action:
                self.l_elbow_off = _lock_len(-24, 12 + s * 10, FIXED_UARM_LEN)
                self.r_elbow_off = _lock_len(24, 12 - s * 10, FIXED_UARM_LEN)
                self.head.set_angle(s * 15)
            elif "Wave" in self.live_action or "Salute" in self.live_action:
                self.r_elbow_off = _lock_len(26, 8, FIXED_UARM_LEN)
            elif "Nod" in self.live_action:
                self.head.set_angle(s * 18)
            elif "Shake" in self.live_action or "Shiver" in self.live_action:
                self.x += s * 3.5
                self._clamp_to_parent()
                self.head.set_angle(c * 14)
            elif "Kick" in self.live_action or "Stomp" in self.live_action:
                self.r_knee_off = _lock_len(22 + s * 18, -14 + max(0, s) * 18, FIXED_THIGH_LEN)
            else:
                self.head.set_angle(s * 10)
            self.layout_parts()

    def on_head_mic_click(self, *args):
        if hasattr(self, 'studio') and not self.edit_mode:
            self.studio.active_actor = self
            self.studio.start_hold_mic(self)

    def on_head_mic_release(self, *args):
        if hasattr(self, 'studio'):
            self.studio.stop_hold_mic(self)

    def _sync_mic_button_visibility(self, cx):
        st = getattr(self, 'studio', None)
        in_preview = bool(st and getattr(st, 'is_playing_smooth', False))
        in_export = bool(st and st.manager and st.manager.current == 'export_details')
        in_editing = bool(st and getattr(st, 'edit_panel', None) and st.edit_panel.pos_hint.get('y', -2) >= 0)
        show_mic = in_editing and (not in_preview) and (not in_export)

        if show_mic:
            self.head_mic_btn.opacity = 1
            self.head_mic_btn.disabled = False
            top_y = (self.head.top + 4) if self.modular else (self.animal_sprite.top + 4)
            self.head_mic_btn.pos = (cx - 18, top_y)
            if self.is_speaking:
                self.head_mic_btn.set_bg((0.85, 0.12, 0.12, 1))
                self.head_mic_btn.text = "REC"
            else:
                self.head_mic_btn.set_bg((0.08, 0.08, 0.10, 0.96))
                self.head_mic_btn.text = "MIC"
        else:
            self.head_mic_btn.opacity = 0
            self.head_mic_btn.disabled = True
            self.head_mic_btn.pos = (-999, -999)

    def _get_joint_positions(self):
        s = self.scale_val
        w, h = self.width * s, self.height * s
        cx, cy = self.x + w / 2, self.y + h / 2
        rot = self.body_rot_angle
        wx, wy = cx + self.waist_off[0] * s, self.y + 68 * s + self.waist_off[1] * s
        hx = cx + (self.waist_off[0] + self.neck_off[0]) * s
        hy = self.y + 130 * s + (self.waist_off[1] + self.neck_off[1]) * s
        sh_lx, sh_ly = hx - 26 * s, hy + 6 * s
        sh_rx, sh_ry = hx + 26 * s, hy + 6 * s
        hip_lx, hip_ly = wx - 14 * s, wy + 10 * s
        hip_rx, hip_ry = wx + 14 * s, wy + 10 * s
        elb_lx, elb_ly = sh_lx + self.l_elbow_off[0] * s, sh_ly + self.l_elbow_off[1] * s
        elb_rx, elb_ry = sh_rx + self.r_elbow_off[0] * s, sh_ry + self.r_elbow_off[1] * s
        kn_lx, kn_ly = hip_lx + self.l_knee_off[0] * s, hip_ly + self.l_knee_off[1] * s
        kn_rx, kn_ry = hip_rx + self.r_knee_off[0] * s, hip_ry + self.r_knee_off[1] * s

        return {
            "l_elbow": _rotate_pt(elb_lx, elb_ly, cx, cy, rot),
            "l_hand": _rotate_pt(elb_lx + self.l_hand_off[0] * s, elb_ly + self.l_hand_off[1] * s, cx, cy, rot),
            "r_elbow": _rotate_pt(elb_rx, elb_ry, cx, cy, rot),
            "r_hand": _rotate_pt(elb_rx + self.r_hand_off[0] * s, elb_ry + self.r_hand_off[1] * s, cx, cy, rot),
            "l_knee": _rotate_pt(kn_lx, kn_ly, cx, cy, rot),
            "l_foot": _rotate_pt(kn_lx + self.l_foot_off[0] * s, kn_ly + self.l_foot_off[1] * s, cx, cy, rot),
            "r_knee": _rotate_pt(kn_rx, kn_ry, cx, cy, rot),
            "r_foot": _rotate_pt(kn_rx + self.r_foot_off[0] * s, kn_ry + self.r_foot_off[1] * s, cx, cy, rot),
            "neck": _rotate_pt(hx, hy, cx, cy, rot),
            "waist": _rotate_pt(wx, wy + 8 * s, cx, cy, rot),
            "face": _rotate_pt(hx, hy + 56 * s, cx, cy, rot),
            "head": _rotate_pt(hx, hy + 96 * s, cx, cy, rot),
        }

    def layout_parts(self, *args):
        self._enforce_fixed_lengths()
        s = self.scale_val
        w, h = self.width * s, self.height * s
        cx = self.x + w / 2
        cy = self.y + h / 2
        rot = self.body_rot_angle

        skin_c, top_c, bot_c = CHAR_PALETTE.get(self.char_id, ((0.88, 0.70, 0.58), (0.95, 0.75, 0.2), (0.95, 0.95, 0.95)))
        shoe_c = (0.37, 0.20, 0.12) if "ramu" in self.char_id or "dadaji" in self.char_id else (0.18, 0.19, 0.22)

        self.canvas.before.clear()
        self.canvas.after.clear()

        if self.modular:
            wx, wy = cx + self.waist_off[0] * s, self.y + 68 * s + self.waist_off[1] * s
            self.torso.size = (88 * s, 86 * s)
            self.torso.pos = (wx - 44 * s, wy)
            self.torso.set_angle(rot)

            hx = cx + (self.waist_off[0] + self.neck_off[0]) * s
            hy = self.y + 130 * s + (self.waist_off[1] + self.neck_off[1]) * s
            self.head.size = (118 * s, 118 * s)
            self.head.pos = (hx - 59 * s, hy)
            self.head.set_angle(rot)

            neck_x, neck_y = _rotate_pt(hx, hy, cx, cy, rot)
            waist_x, waist_y = _rotate_pt(wx, wy + 8 * s, cx, cy, rot)

            hip_lx, hip_ly = _rotate_pt(wx - 14 * s, wy + 10 * s, cx, cy, rot)
            kn_lx, kn_ly = _rotate_pt(wx - 14 * s + self.l_knee_off[0] * s, wy + 10 * s + self.l_knee_off[1] * s, cx, cy, rot)
            ft_lx, ft_ly = _rotate_pt(wx - 14 * s + (self.l_knee_off[0] + self.l_foot_off[0]) * s,
                                      wy + 10 * s + (self.l_knee_off[1] + self.l_foot_off[1]) * s, cx, cy, rot)

            hip_rx, hip_ry = _rotate_pt(wx + 14 * s, wy + 10 * s, cx, cy, rot)
            kn_rx, kn_ry = _rotate_pt(wx + 14 * s + self.r_knee_off[0] * s, wy + 10 * s + self.r_knee_off[1] * s, cx, cy, rot)
            ft_rx, ft_ry = _rotate_pt(wx + 14 * s + (self.r_knee_off[0] + self.r_foot_off[0]) * s,
                                      wy + 10 * s + (self.r_knee_off[1] + self.r_foot_off[1]) * s, cx, cy, rot)

            sh_lx, sh_ly = _rotate_pt(hx - 26 * s, hy + 6 * s, cx, cy, rot)
            elb_lx, elb_ly = _rotate_pt(hx - 26 * s + self.l_elbow_off[0] * s, hy + 6 * s + self.l_elbow_off[1] * s, cx, cy, rot)
            hd_lx, hd_ly = _rotate_pt(hx - 26 * s + (self.l_elbow_off[0] + self.l_hand_off[0]) * s,
                                      hy + 6 * s + (self.l_elbow_off[1] + self.l_hand_off[1]) * s, cx, cy, rot)

            sh_rx, sh_ry = _rotate_pt(hx + 26 * s, hy + 6 * s, cx, cy, rot)
            elb_rx, elb_ry = _rotate_pt(hx + 26 * s + self.r_elbow_off[0] * s, hy + 6 * s + self.r_elbow_off[1] * s, cx, cy, rot)
            hd_rx, hd_ly_r = _rotate_pt(hx + 26 * s + (self.r_elbow_off[0] + self.r_hand_off[0]) * s,
                                        hy + 6 * s + (self.r_elbow_off[1] + self.r_hand_off[1]) * s, cx, cy, rot)

            with self.canvas.before:
                Color(0.25, 0.28, 0.32, 0.38)
                Ellipse(pos=(cx - 38 * s, self.y - 8 * s), size=(76 * s, 14 * s))
                Color(*bot_c, 1)
                Line(points=[hip_lx, hip_ly, kn_lx, kn_ly], width=7.5 * s, cap='round')
                Line(points=[kn_lx, kn_ly, ft_lx, ft_ly], width=6.8 * s, cap='round')
                Color(*skin_c, 1)
                Ellipse(pos=(ft_lx - 4.5 * s, ft_ly - 5 * s), size=(9 * s, 9 * s))
                Color(*shoe_c, 1)
                RoundedRectangle(pos=(ft_lx - 11 * s, ft_ly - 10 * s), size=(18 * s, 9 * s), radius=[4])
                Color(*bot_c, 1)
                Line(points=[hip_rx, hip_ry, kn_rx, kn_ry], width=7.5 * s, cap='round')
                Line(points=[kn_rx, kn_ry, ft_rx, ft_ry], width=6.8 * s, cap='round')
                Color(*skin_c, 1)
                Ellipse(pos=(ft_rx - 4.5 * s, ft_ry - 5 * s), size=(9 * s, 9 * s))
                Color(*shoe_c, 1)
                RoundedRectangle(pos=(ft_rx - 7 * s, ft_ry - 10 * s), size=(18 * s, 9 * s), radius=[4])

            with self.canvas.after:
                Color(*top_c, 1)
                Line(points=[sh_lx, sh_ly, elb_lx, elb_ly], width=6.5 * s, cap='round')
                Color(*skin_c, 1)
                Line(points=[elb_lx, elb_ly, hd_lx, hd_ly], width=5.5 * s, cap='round')
                Ellipse(pos=(hd_lx - 5.5 * s, hd_ly - 5.5 * s), size=(11 * s, 11 * s))
                Color(*top_c, 1)
                Line(points=[sh_rx, sh_ry, elb_rx, elb_ry], width=6.5 * s, cap='round')
                Color(*skin_c, 1)
                Line(points=[elb_rx, elb_ry, hd_rx, hd_ly_r], width=5.5 * s, cap='round')
                Ellipse(pos=(hd_rx - 5.5 * s, hd_ly_r - 5.5 * s), size=(11 * s, 11 * s))

                if self.edit_mode:
                    jpos = self._get_joint_positions()
                    Color(0.95, 0.25, 0.85, 1)
                    Ellipse(pos=(jpos["head"][0] - 7, jpos["head"][1] - 7), size=(14, 14))
                    Color(1.0, 0.75, 0.15, 1)
                    Ellipse(pos=(neck_x - 6, neck_y - 6), size=(12, 12))
                    Ellipse(pos=(jpos["face"][0] - 6, jpos["face"][1] - 6), size=(12, 12))
                    Color(0.15, 0.85, 0.95, 1)
                    Ellipse(pos=(elb_lx - 6, elb_ly - 6), size=(12, 12))
                    Ellipse(pos=(elb_rx - 6, elb_ry - 6), size=(12, 12))
                    Ellipse(pos=(waist_x - 6, waist_y - 6), size=(12, 12))
                    Color(0.95, 0.30, 0.80, 1)
                    Ellipse(pos=(hd_lx - 7, hd_ly - 7), size=(14, 14))
                    Ellipse(pos=(hd_rx - 7, hd_ly_r - 7), size=(14, 14))
                    Color(0.25, 0.95, 0.45, 1)
                    Ellipse(pos=(kn_lx - 6, kn_ly - 6), size=(12, 12))
                    Ellipse(pos=(kn_rx - 6, kn_ry - 6), size=(12, 12))
                    Ellipse(pos=(ft_lx - 7, ft_ly - 7), size=(14, 14))
                    Ellipse(pos=(ft_rx - 7, ft_ry - 7), size=(14, 14))
        else:
            self.animal_sprite.size = (w, h - 24)
            self.animal_sprite.pos = (self.x, self.y)
            self.animal_sprite.set_angle(rot)

        self._sync_mic_button_visibility(cx)

    def _enable_hold_drag(self, dt):
        self._hold_ready_to_drag = True
        if not self._touch_moved and self.active_bone is None and not self.edit_mode:
            self.active_bone = "body"

    def on_touch_down(self, touch):
        if not self.head_mic_btn.disabled and self.head_mic_btn.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        w, h = self.width * self.scale_val, self.height * self.scale_val
        if (self.x - 35 <= touch.x <= self.x + w + 35) and (self.y - 25 <= touch.y <= self.y + h + 25):
            self._touch_moved = False
            self._hold_ready_to_drag = False
            if self._hold_timer:
                Clock.unschedule(self._hold_timer)

            if self.edit_mode and self.modular:
                joints = self._get_joint_positions()
                best_j, best_d = None, 34.0 * max(0.8, self.scale_val)
                for jname, (jx, jy) in joints.items():
                    dist = math.hypot(touch.x - jx, touch.y - jy)
                    if dist < best_d:
                        best_d = dist
                        best_j = jname
                self.active_bone = best_j if best_j else "head"
                return True

            self._hold_timer = Clock.schedule_once(self._enable_hold_drag, 0.16)
            self.active_bone = None
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if abs(touch.dx) > 1 or abs(touch.dy) > 1:
            self._touch_moved = True
            if self._hold_ready_to_drag and self.active_bone is None and not self.edit_mode:
                self.active_bone = "body"

        if not self.active_bone:
            return super().on_touch_move(touch)

        s = self.scale_val
        dx, dy = touch.dx / s, touch.dy / s
        if self.active_bone == "head":
            self.head.set_angle(max(-45, min(45, self.head.angle - touch.dx * 1.2)))
        elif self.active_bone == "neck":
            self.neck_off[0] = max(-24, min(24, self.neck_off[0] + dx))
            self.neck_off[1] = max(-16, min(20, self.neck_off[1] + dy))
            self.head.set_angle(max(-35, min(35, self.head.angle - touch.dx * 0.8)))
        elif self.active_bone == "waist":
            self.waist_off[0] = max(-26, min(26, self.waist_off[0] + dx))
            self.waist_off[1] = max(-20, min(16, self.waist_off[1] + dy))
        elif self.active_bone == "face":
            self.head.set_angle(max(-35, min(35, self.head.angle - touch.dx * 1.2)))
            if hasattr(self, 'studio') and abs(touch.dy) > 6:
                exps = EXPRESSIONS_20
                cur_i = exps.index(self.mood) if self.mood in exps else 0
                step = 1 if touch.dy > 0 else -1
                self.mood = exps[(cur_i + step) % len(exps)]
                self.refresh_face()
        elif self.active_bone == "l_elbow":
            self.l_elbow_off = _lock_len(self.l_elbow_off[0] + dx, self.l_elbow_off[1] + dy, FIXED_UARM_LEN)
        elif self.active_bone == "l_hand":
            self.l_hand_off = _lock_len(self.l_hand_off[0] + dx, self.l_hand_off[1] + dy, FIXED_FARM_LEN)
        elif self.active_bone == "r_elbow":
            self.r_elbow_off = _lock_len(self.r_elbow_off[0] + dx, self.r_elbow_off[1] + dy, FIXED_UARM_LEN)
        elif self.active_bone == "r_hand":
            self.r_hand_off = _lock_len(self.r_hand_off[0] + dx, self.r_hand_off[1] + dy, FIXED_FARM_LEN)
        elif self.active_bone == "l_knee":
            self.l_knee_off = _lock_len(self.l_knee_off[0] + dx, self.l_knee_off[1] + dy, FIXED_THIGH_LEN)
        elif self.active_bone == "l_foot":
            self.l_foot_off = _lock_len(self.l_foot_off[0] + dx, self.l_foot_off[1] + dy, FIXED_SHIN_LEN)
        elif self.active_bone == "r_knee":
            self.r_knee_off = _lock_len(self.r_knee_off[0] + dx, self.r_knee_off[1] + dy, FIXED_THIGH_LEN)
        elif self.active_bone == "r_foot":
            self.r_foot_off = _lock_len(self.r_foot_off[0] + dx, self.r_foot_off[1] + dy, FIXED_SHIN_LEN)
        elif self.active_bone == "body" and not self.edit_mode:
            self.x += touch.dx
            self.y += touch.dy
            self._clamp_to_parent()
        self.layout_parts()
        return True

    def on_touch_up(self, touch):
        if self._hold_timer:
            Clock.unschedule(self._hold_timer)
            self._hold_timer = None
        if self.is_speaking and hasattr(self, 'studio'):
            self.studio.stop_hold_mic(self)

        w, h = self.width * self.scale_val, self.height * self.scale_val
        inside = (self.x - 35 <= touch.x <= self.x + w + 35) and (self.y - 25 <= touch.y <= self.y + h + 25)
        now = touch.time_end if hasattr(touch, 'time_end') else 0.0
        is_double_tap = (now - self._last_tap_time) < 0.35
        self._last_tap_time = now

        if inside and not self._touch_moved and hasattr(self, 'studio'):
            if is_double_tap:
                self.body_frozen = True
                self.live_action = "Stop Action"
                self.studio.select_actor(self, enter_edit=True)
            elif not self.edit_mode:
                self.studio.select_actor(self, enter_edit=True)

        self._hold_ready_to_drag = False
        self._touch_moved = False
        self.active_bone = None
        return super().on_touch_up(touch)


class LiveVehicleWidget(Scatter):
    def __init__(self, img_path, auto_drive=True, **kwargs):
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (130, 80)
        self.do_rotation = True
        self.do_scale = True
        self.do_translation = True
        self.auto_drive = auto_drive
        if img_path and os.path.exists(img_path):
            self.add_widget(Image(source=img_path, size=self.size, allow_stretch=True))
        if auto_drive:
            Clock.schedule_interval(self._drive_tick, 0.04)

    def _drive_tick(self, dt):
        if not self.parent or not self.auto_drive:
            return
        self.x += 2.8
        if self.x > self.parent.right:
            self.x = self.parent.x - self.width
            