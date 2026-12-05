import random
from kivy.graphics import Color, Line, Rectangle, Ellipse

SCREEN_VFX_15 = [
    "None (Clear)", "Barish (Rain)", "Barf (Snow)", "Bijli (Lightning)", "Aag (Fire Sparks)",
    "Dil (Flying Hearts)", "Phool (Flowers)", "Taare (Stars)", "Dhuan (Smoke)", "Kohra (Fog)",
    "Bhukamp (Shake)", "Raat (Night Mode)", "Party Lights", "Bubbles (Bulbule)", "Fireworks (Patakhe)"
]


def draw_screen_vfx(vfx_layer, stage, active_vfx, vfx_particles):
    if vfx_layer is None:
        return
    try:
        vfx_layer.canvas.clear()
        if not active_vfx or active_vfx == "None (Clear)":
            return
        with vfx_layer.canvas:
            if "Rain" in active_vfx:
                Color(0.75, 0.88, 1.0, 0.8)
                for p in (vfx_particles or []):
                    p[1] -= 0.05
                    if p[1] < 0:
                        p[1] = 1.0
                    px = vfx_layer.x + p[0] * vfx_layer.width
                    py = vfx_layer.y + p[1] * vfx_layer.height
                    Line(points=[px, py, px - 4, py - 14], width=1.6)
            elif "Snow" in active_vfx or "Fog" in active_vfx or "Bubbles" in active_vfx:
                Color(1, 1, 1, 0.85)
                for p in (vfx_particles or []):
                    p[1] -= 0.018
                    if p[1] < 0:
                        p[1] = 1.0
                    px = vfx_layer.x + p[0] * vfx_layer.width
                    py = vfx_layer.y + p[1] * vfx_layer.height
                    Ellipse(pos=(px, py), size=(p[2], p[2]))
            elif "Hearts" in active_vfx or "Fire" in active_vfx or "Flowers" in active_vfx:
                Color(1.0, 0.25, 0.45, 0.85) if "Hearts" in active_vfx else Color(1.0, 0.55, 0.1, 0.85)
                for p in (vfx_particles or []):
                    p[1] += 0.025
                    if p[1] > 1.0:
                        p[1] = 0.0
                    px = vfx_layer.x + p[0] * vfx_layer.width
                    py = vfx_layer.y + p[1] * vfx_layer.height
                    Ellipse(pos=(px, py), size=(p[2] + 3, p[2] + 3))
            elif "Night" in active_vfx:
                Color(0.02, 0.04, 0.18, 0.55)
                Rectangle(pos=vfx_layer.pos, size=vfx_layer.size)
            elif "Lightning" in active_vfx or "Party" in active_vfx:
                if random.random() > 0.7:
                    Color(random.random(), random.random(), 1.0, 0.35)
                    Rectangle(pos=vfx_layer.pos, size=vfx_layer.size)
            elif "Stars" in active_vfx or "Fireworks" in active_vfx:
                Color(1.0, 0.9, 0.2, 0.9)
                for _ in (vfx_particles or []):
                    px = vfx_layer.x + random.random() * vfx_layer.width
                    py = vfx_layer.y + random.random() * vfx_layer.height
                    Ellipse(pos=(px, py), size=(6, 6))
            elif "Shake" in active_vfx and stage is not None:
                stage.pos_hint = {
                    'x': 0.15 + random.uniform(-0.015, 0.015),
                    'y': 0.35 + random.uniform(-0.015, 0.015)
                }
    except Exception:
        pass
    