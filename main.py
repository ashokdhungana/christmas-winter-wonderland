"""
Christmas Winter Wonderland 3D — Live Interactive Real-Time Scene
Run directly in VS Code terminal:
    python main.py
"""

import math
import os
import time

from PIL import Image, ImageDraw, ImageFont
from panda3d.core import TransparencyAttrib, loadPrcFileData

# Configure Panda3D before Ursina initialization (silences OpenAL warning & sets title)
loadPrcFileData('', 'audio-library-name null')
loadPrcFileData('', 'window-title Christmas Winter Wonderland 3D')
loadPrcFileData('', 'textures-auto-power-2 #t')

from effects import (
    FairyLightsSystem,
    HUD_120_SHADER,
    PondReflectionManager,
    SmokeSystem,
    SnowSystem,
    UI_UNLIT_120_SHADER,
    WinterAtmosphere,
    install_glsl120_defaults,
)

# Patch Ursina default shaders to GLSL 1.20 before creating Ursina()
install_glsl120_defaults()

from ursina import Color, Entity, Texture, Ursina, Vec3, application, camera, held_keys, mouse, scene, window
from scene_builder import POND_Y, build_winter_wonderland, terrain_height


# ---------------------------------------------------------------------------
# Camera Controller (Auto-Cinematic Orbit + Free Explore Mode)
# ---------------------------------------------------------------------------

class CameraController:
    """Manages Auto-Cinematic scenic orbit and Free Explore (WASD + Mouse) modes."""

    HERO_ANGLE = math.radians(-101.0)
    HERO_RADIUS = 30.0
    HERO_HEIGHT = 6.8

    def __init__(self):
        self.mode = 'auto'
        self.orbit_paused = False
        self.orbit_angle = self.HERO_ANGLE
        self.orbit_radius = self.HERO_RADIUS
        self.orbit_time = 0.0

        self.free_pos = Vec3(0, 6.8, -30.0)
        self.yaw = 0.0
        self.pitch = -6.0
        self.mouse_locked = False

        self._apply_auto_pose(0.0)

    def _apply_auto_pose(self, dt):
        if not self.orbit_paused:
            self.orbit_time += dt
            self.orbit_angle += dt * 0.145

        r = self.orbit_radius + 2.2 * math.sin(self.orbit_time * 0.24)
        h = self.HERO_HEIGHT + 1.6 * math.sin(self.orbit_time * 0.31 + 0.4)
        target = Vec3(0.0, 5.6, -2.5)

        cx = target.x + r * math.cos(self.orbit_angle)
        cz = target.z + r * math.sin(self.orbit_angle)
        ground_y = terrain_height(cx, cz)
        cy = max(ground_y + 2.2, h)

        camera.position = Vec3(cx, cy, cz)
        camera.look_at(target)
        self.free_pos = Vec3(cx, cy, cz)
        self.yaw = camera.rotation_y
        self.pitch = camera.rotation_x

    def reset_hero(self):
        self.orbit_angle = self.HERO_ANGLE
        self.orbit_radius = self.HERO_RADIUS
        self.orbit_time = 0.0
        self.orbit_paused = False
        if self.mode == 'free':
            self.set_mode('auto')
        self._apply_auto_pose(0.0)

    def set_mode(self, mode):
        self.mode = mode
        if mode == 'auto':
            self.set_mouse_lock(False)
            dx = camera.position.x
            dz = camera.position.z + 2.2
            self.orbit_angle = math.atan2(dz, dx)
            self.orbit_radius = max(14.0, min(42.0, math.hypot(dx, dz)))
        else:
            self.free_pos = Vec3(camera.position)
            self.yaw = camera.rotation_y
            self.pitch = camera.rotation_x

    def set_mouse_lock(self, locked):
        self.mouse_locked = locked
        mouse.locked = locked
        mouse.visible = not locked

    def toggle_mode(self):
        self.set_mode('free' if self.mode == 'auto' else 'auto')

    def handle_scroll(self, delta):
        if self.mode == 'auto':
            self.orbit_radius = max(13.0, min(44.0, self.orbit_radius - delta * 1.8))
        else:
            self.free_pos += camera.forward * (delta * 2.0)

    def update(self, dt):
        if self.mode == 'auto':
            self._apply_auto_pose(dt)
            return

        if self.mouse_locked or mouse.left or mouse.right:
            sens = 135.0 if self.mouse_locked else 185.0
            self.yaw += mouse.velocity[0] * sens
            self.pitch -= mouse.velocity[1] * sens
            self.pitch = max(-82.0, min(82.0, self.pitch))

        camera.rotation = (self.pitch, self.yaw, 0.0)

        speed = 11.5 * (2.1 if held_keys['shift'] else 1.0)
        move = Vec3(0, 0, 0)
        if held_keys['w'] or held_keys['up arrow']:
            move += camera.forward
        if held_keys['s'] or held_keys['down arrow']:
            move -= camera.forward
        if held_keys['d'] or held_keys['right arrow']:
            move += camera.right
        if held_keys['a'] or held_keys['left arrow']:
            move -= camera.right
        if held_keys['e']:
            move += Vec3(0, 1, 0)
        if held_keys['q']:
            move -= Vec3(0, 1, 0)

        if move.length() > 0.001:
            move = move.normalized() * speed * dt
            self.free_pos += move

        min_y = max(POND_Y + 0.7, terrain_height(self.free_pos.x, self.free_pos.z) + 0.9)
        if self.free_pos.y < min_y:
            self.free_pos.y = min_y
        self.free_pos.y = min(55.0, self.free_pos.y)

        camera.position = self.free_pos


# ---------------------------------------------------------------------------
# Main Application Bootstrap
# ---------------------------------------------------------------------------

def main():
    app = Ursina(
        title='Christmas Winter Wonderland 3D',
        size=(1280, 720),
        fullscreen=False,
        borderless=False,
        editor_ui_enabled=False,
        development_mode=False,
        vsync=True,
    )

    window.color = Color(8 / 255.0, 15 / 255.0, 36 / 255.0, 1.0)
    camera.overlay.shader = UI_UNLIT_120_SHADER
    camera.overlay.set_shader_input('u_use_texture', 0.0)
    camera.ui_lens.set_film_size(20 * window.aspect_ratio, 20)
    if hasattr(window, 'exit_button') and window.exit_button:
        window.exit_button.enabled = False
    if hasattr(window, 'cog_button') and window.cog_button:
        window.cog_button.enabled = False

    camera.fov = 60
    camera.clip_plane_near = 0.2
    camera.clip_plane_far = 260.0

    atmosphere = WinterAtmosphere()
    fairy_system = FairyLightsSystem()
    scene_refs = build_winter_wonderland(atmosphere, fairy_system)
    atmosphere.bind_scene_root(scene)

    snow_system = SnowSystem(count=1150, bounds_xz=42.0, max_y=26.0)
    smoke_system = SmokeSystem(scene_refs['chimney_tops'], puffs_per_chimney=7)
    pond_reflection = PondReflectionManager(app, scene_refs['pond'], pond_y=POND_Y, resolution=768)

    cam_ctrl = CameraController()

    def _load_hud_font(sz):
        try:
            import ursina
            fpath = os.path.join(os.path.dirname(ursina.__file__), 'fonts', 'OpenSans-Regular.ttf')
            return ImageFont.truetype(fpath, sz)
        except Exception:
            return ImageFont.load_default()

    hud_font_title = _load_hud_font(19)
    hud_font_sub = _load_hud_font(14)

    def _render_hud_texture(status_text, fps_val):
        w, h = 680, 74
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle(
            [2, 2, w - 3, h - 3],
            radius=14,
            fill=(10, 18, 42, 175),
            outline=(135, 172, 232, 110),
            width=2,
        )
        draw.text((18, 12), f'Christmas Winter Wonderland 3D  |  {status_text}  |  {fps_val} FPS', font=hud_font_title, fill=(255, 224, 128, 255))
        draw.text((18, 42), '[Space] Pause   [F] Free Explore (WASD+Drag)   [M] Lock Mouse   [R] Hero View   [H] Hide HUD', font=hud_font_sub, fill=(210, 228, 248, 240))
        return Texture(img, filtering='bilinear')

    hud_badge = Entity(
        parent=camera.ui,
        model='quad',
        position=(-0.47, 0.43),
        scale=(0.76, 0.088),
        texture=_render_hud_texture('AUTO CINEMATIC', 60),
        shader=HUD_120_SHADER,
    )
    hud_badge.setTransparency(TransparencyAttrib.MAlpha)

    state = {
        'elapsed': 0.0,
        'fps_timer': 0.0,
        'fps_frames': 0,
        'fps': 60,
        'hud_visible': True,
    }

    def refresh_hud():
        if cam_ctrl.mode == 'auto':
            status = 'PAUSED' if cam_ctrl.orbit_paused else 'AUTO CINEMATIC'
        else:
            status = 'FREE EXPLORE (LOCKED)' if cam_ctrl.mouse_locked else 'FREE EXPLORE (DRAG LOOK)'
        hud_badge.texture = _render_hud_texture(status, state['fps'])

    def input(key):
        if key == 'space':
            if cam_ctrl.mode == 'auto':
                cam_ctrl.orbit_paused = not cam_ctrl.orbit_paused
            else:
                cam_ctrl.set_mode('auto')
                cam_ctrl.orbit_paused = False
            refresh_hud()
        elif key == 'f':
            cam_ctrl.toggle_mode()
            refresh_hud()
        elif key == 'r':
            cam_ctrl.reset_hero()
            refresh_hud()
        elif key == 'm':
            if cam_ctrl.mode != 'free':
                cam_ctrl.set_mode('free')
            cam_ctrl.set_mouse_lock(not cam_ctrl.mouse_locked)
            refresh_hud()
        elif key == 'h':
            state['hud_visible'] = not state['hud_visible']
            hud_badge.enabled = state['hud_visible']
        elif key == 'scroll up':
            cam_ctrl.handle_scroll(1.0)
        elif key == 'scroll down':
            cam_ctrl.handle_scroll(-1.0)
        elif key == 'escape':
            if cam_ctrl.mouse_locked:
                cam_ctrl.set_mouse_lock(False)
                refresh_hud()
            else:
                application.quit()

    def update():
        dt = min(time.dt, 0.05)
        state['elapsed'] += dt
        t = state['elapsed']

        state['fps_frames'] += 1
        state['fps_timer'] += dt
        if state['fps_timer'] >= 0.5:
            state['fps'] = int(round(state['fps_frames'] / state['fps_timer']))
            state['fps_frames'] = 0
            state['fps_timer'] = 0.0
            refresh_hud()

        cam_ctrl.update(dt)
        atmosphere.update(dt, camera.world_position)
        fairy_system.update(dt)
        snow_system.update(dt)
        smoke_system.update(dt)

        sign = scene_refs['merry_sign']
        sign.y = 13.15 + 0.28 * math.sin(t * 1.15)
        to_cam_x = camera.world_position.x - sign.x
        to_cam_z = camera.world_position.z - sign.z
        sign.rotation_y = math.degrees(math.atan2(to_cam_x, to_cam_z)) + 180.0

        star = scene_refs['star_topper']
        star.rotation_y += dt * 16.0
        halo_s = 3.6 + 0.45 * math.sin(t * 2.8)
        scene_refs['star_halo'].scale = (halo_s, halo_s, halo_s)

        pond_reflection.update()

    import __main__
    __main__.update = update
    __main__.input = input

    app.run()


if __name__ == '__main__':
    main()
