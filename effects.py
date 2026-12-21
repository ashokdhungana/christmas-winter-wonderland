"""
Real-time visual effects, GLSL 1.20 winter shaders, planar pond reflection,
falling snow particle system, twinkling fairy lights, and chimney smoke.
"""

import math
import random
import numpy as np
from panda3d.core import (
    BitMask32,
    ClipPlaneAttrib,
    LVecBase3f,
    LVecBase4f,
    PTA_LVecBase4f,
    Plane,
    PlaneNode,
    Texture as PandaTexture,
    TransparencyAttrib,
)
from ursina import Color, Entity, Mesh, Shader, Vec2, Vec3, camera, color, scene


MAX_POINT_LIGHTS = 16


# ---------------------------------------------------------------------------
# GLSL 1.20 Shaders (macOS Apple Silicon + Linux + Windows compatible)
# ---------------------------------------------------------------------------

HUD_120_SHADER = Shader(
    name='hud_120',
    language=Shader.GLSL,
    vertex='''#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;

attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;

varying vec2 v_uv;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    v_uv = p3d_MultiTexCoord0;
}
''',
    fragment='''#version 120
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;

varying vec2 v_uv;

void main() {
    gl_FragColor = texture2D(p3d_Texture0, v_uv) * p3d_ColorScale;
}
''',
)


UI_UNLIT_120_SHADER = Shader(
    name='ui_unlit_120',
    language=Shader.GLSL,
    vertex='''#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform vec2 texture_scale;
uniform vec2 texture_offset;

attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
attribute vec4 p3d_Color;

varying vec2 v_uv;
varying vec4 v_color;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    v_uv = p3d_MultiTexCoord0 * texture_scale + texture_offset;
    v_color = p3d_Color;
}
''',
    fragment='''#version 120
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;
uniform float u_use_texture;

varying vec2 v_uv;
varying vec4 v_color;

void main() {
    vec4 tex_col = mix(vec4(1.0), texture2D(p3d_Texture0, v_uv), u_use_texture);
    gl_FragColor = tex_col * p3d_ColorScale * v_color;
}
''',
    default_input={
        'texture_scale': Vec2(1, 1),
        'texture_offset': Vec2(0, 0),
        'u_use_texture': 1.0,
    },
)


TEXT_120_SHADER = Shader(
    name='text_120',
    language=Shader.GLSL,
    vertex='''#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;

attribute vec4 p3d_Vertex;
attribute vec2 p3d_MultiTexCoord0;
attribute vec4 p3d_Color;

varying vec2 v_uv;
varying vec4 v_color;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    v_uv = p3d_MultiTexCoord0;
    v_color = p3d_Color;
}
''',
    fragment='''#version 120
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;

varying vec2 v_uv;
varying vec4 v_color;

void main() {
    vec4 sample_col = texture2D(p3d_Texture0, v_uv);
    float alpha = sample_col.a;
    vec4 base_col = p3d_ColorScale * v_color;
    gl_FragColor = vec4(base_col.rgb, base_col.a * alpha);
}
''',
)


WINTER_SCENE_SHADER = Shader(
    name='winter_scene_120',
    language=Shader.GLSL,
    vertex='''#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
uniform vec2 u_texture_scale;

attribute vec4 p3d_Vertex;
attribute vec3 p3d_Normal;
attribute vec2 p3d_MultiTexCoord0;
attribute vec4 p3d_Color;

varying vec3 v_world_pos;
varying vec3 v_world_normal;
varying vec2 v_uv;
varying vec4 v_color;

void main() {
    vec4 world_pos = p3d_ModelMatrix * p3d_Vertex;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    v_world_pos = world_pos.xyz;
    v_world_normal = normalize((p3d_ModelMatrix * vec4(p3d_Normal, 0.0)).xyz);
    v_uv = p3d_MultiTexCoord0 * u_texture_scale;
    v_color = p3d_Color;
}
''',
    fragment='''#version 120
uniform sampler2D p3d_Texture0;
uniform vec4 p3d_ColorScale;

uniform float u_use_texture;
uniform float u_specular;
uniform float u_shininess;
uniform float u_emissive;
uniform float u_fog_factor;
uniform float u_snow_sparkle;
uniform float u_time;

uniform vec3 u_camera_pos;
uniform vec3 u_moon_dir;
uniform vec3 u_moon_color;
uniform vec3 u_sky_ambient;
uniform vec3 u_ground_ambient;

uniform vec4 u_light_pos[16];
uniform vec4 u_light_col[16];

uniform vec3 u_fog_color;
uniform float u_fog_start;
uniform float u_fog_end;

varying vec3 v_world_pos;
varying vec3 v_world_normal;
varying vec2 v_uv;
varying vec4 v_color;

float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

void main() {
    vec4 tex_col = mix(vec4(1.0), texture2D(p3d_Texture0, v_uv), u_use_texture);
    vec4 base_rgba = tex_col * p3d_ColorScale * v_color;
    if (base_rgba.a < 0.02) {
        discard;
    }

    vec3 albedo = base_rgba.rgb;
    vec3 N = normalize(v_world_normal);
    vec3 V = normalize(u_camera_pos - v_world_pos);

    vec3 total_light = vec3(0.0);

    // Cool hemisphere ambient (deep blue sky above, icy bounce below)
    float hemi = 0.5 + 0.5 * N.y;
    total_light += mix(u_ground_ambient, u_sky_ambient, hemi);

    // Cool silvery-blue moonlight directional + subtle wrap lighting
    vec3 L_moon = normalize(u_moon_dir);
    float ndl_moon = max(dot(N, L_moon), 0.0);
    float wrap_moon = max(0.0, (dot(N, L_moon) + 0.25) / 1.25) * 0.22;
    total_light += u_moon_color * (ndl_moon + wrap_moon);

    // Moonlight specular
    if (u_specular > 0.001) {
        vec3 H_moon = normalize(L_moon + V);
        float spec_moon = pow(max(dot(N, H_moon), 0.0), u_shininess);
        total_light += u_moon_color * spec_moon * u_specular * 0.45;
    }

    // Up to 16 warm holiday point lights (tree, street lamps, cottage windows)
    vec3 warm_spec = vec3(0.0);
    for (int i = 0; i < 16; ++i) {
        float radius = u_light_pos[i].w;
        float intensity = u_light_col[i].w;
        if (radius > 0.01 && intensity > 0.001) {
            vec3 to_light = u_light_pos[i].xyz - v_world_pos;
            float dist = length(to_light);
            if (dist < radius) {
                vec3 L = to_light / max(dist, 0.0001);
                float ratio = 1.0 - (dist / radius);
                float atten = ratio * ratio * intensity;
                float ndl = max(dot(N, L), 0.0);
                float soft_ndl = max(ndl, 0.14 * ratio);
                total_light += u_light_col[i].rgb * soft_ndl * atten;

                if (u_specular > 0.001) {
                    vec3 H = normalize(L + V);
                    float sp = pow(max(dot(N, H), 0.0), u_shininess);
                    warm_spec += u_light_col[i].rgb * sp * atten * u_specular;
                }
            }
        }
    }

    vec3 lit_rgb = albedo * total_light + warm_spec;

    // Subtle snow crystal sparkle when snow_sparkle > 0
    if (u_snow_sparkle > 0.001) {
        vec3 cell = floor(v_world_pos * 14.0);
        float h = hash13(cell);
        if (h > 0.945) {
            float glint = pow(max(0.0, sin(u_time * 3.0 + h * 120.0) * 0.5 + 0.5), 4.0);
            float view_sparkle = pow(max(dot(N, V), 0.0), 1.5);
            lit_rgb += vec3(0.85, 0.94, 1.0) * glint * view_sparkle * u_snow_sparkle * 0.55;
        }
    }

    // Soft filmic tone-map on lit surfaces so overlapping warm pools preserve snow detail
    lit_rgb = (lit_rgb / (lit_rgb + vec3(0.82))) * 1.38;

    // Add self-illumination for bulbs, star, windows, and floating title
    lit_rgb += albedo * u_emissive;

    // Winter night distance fog
    if (u_fog_factor > 0.001) {
        float cam_dist = length(u_camera_pos - v_world_pos);
        float fog_t = clamp((cam_dist - u_fog_start) / max(u_fog_end - u_fog_start, 1.0), 0.0, 1.0);
        fog_t = fog_t * fog_t * u_fog_factor;
        lit_rgb = mix(lit_rgb, u_fog_color, fog_t);
    }

    gl_FragColor = vec4(lit_rgb, base_rgba.a);
}
''',
    default_input={
        'u_texture_scale': Vec2(1, 1),
        'u_use_texture': 0.0,
        'u_specular': 0.08,
        'u_shininess': 20.0,
        'u_emissive': 0.0,
        'u_fog_factor': 1.0,
        'u_snow_sparkle': 0.0,
        'u_time': 0.0,
        'u_camera_pos': Vec3(0, 6, -24),
        'u_moon_dir': Vec3(-0.35, 0.72, 0.58),
        'u_moon_color': Vec3(0.42, 0.56, 0.88),
        'u_sky_ambient': Vec3(0.18, 0.26, 0.48),
        'u_ground_ambient': Vec3(0.11, 0.16, 0.30),
        'u_fog_color': Vec3(0.045, 0.075, 0.165),
        'u_fog_start': 36.0,
        'u_fog_end': 135.0,
    },
)


ICE_REFLECTION_SHADER = Shader(
    name='ice_reflection_120',
    language=Shader.GLSL,
    vertex='''#version 120
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;

attribute vec4 p3d_Vertex;
attribute vec3 p3d_Normal;
attribute vec2 p3d_MultiTexCoord0;

varying vec3 v_world_pos;
varying vec3 v_world_normal;
varying vec2 v_uv;
varying vec4 v_clip_pos;

void main() {
    vec4 world_pos = p3d_ModelMatrix * p3d_Vertex;
    vec4 clip_pos = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    gl_Position = clip_pos;
    v_clip_pos = clip_pos;
    v_world_pos = world_pos.xyz;
    v_world_normal = normalize((p3d_ModelMatrix * vec4(p3d_Normal, 0.0)).xyz);
    v_uv = p3d_MultiTexCoord0;
}
''',
    fragment='''#version 120
uniform sampler2D p3d_Texture0;
uniform float u_has_reflection;
uniform float u_time;

uniform vec3 u_camera_pos;
uniform vec3 u_moon_dir;
uniform vec3 u_moon_color;
uniform vec4 u_light_pos[16];
uniform vec4 u_light_col[16];
uniform vec3 u_fog_color;
uniform float u_fog_start;
uniform float u_fog_end;

varying vec3 v_world_pos;
varying vec3 v_world_normal;
varying vec2 v_uv;
varying vec4 v_clip_pos;

void main() {
    // Subtle crystalline ripples on frozen ice surface
    float ripple1 = sin(v_world_pos.x * 2.7 + u_time * 0.45) * cos(v_world_pos.z * 3.1 - u_time * 0.35);
    float ripple2 = sin((v_world_pos.x + v_world_pos.z) * 5.3 - u_time * 0.6);
    vec3 N = normalize(v_world_normal + vec3(ripple1 * 0.018 + ripple2 * 0.008, 0.0, ripple1 * 0.015 - ripple2 * 0.010));
    vec3 V = normalize(u_camera_pos - v_world_pos);

    // Base glacial ice color
    vec3 deep_ice = vec3(0.06, 0.13, 0.25);
    vec3 frost_ice = vec3(0.24, 0.38, 0.58);
    float edge_frost = smoothstep(0.32, 0.50, length(v_uv - vec2(0.5, 0.5)));
    vec3 ice_base = mix(deep_ice, frost_ice, edge_frost * 0.65);

    // Screen-space reflection projection
    vec2 ndc = (v_clip_pos.xy / max(v_clip_pos.w, 0.0001)) * 0.5 + 0.5;
    vec2 refl_uv = vec2(ndc.x, 1.0 - ndc.y);
    refl_uv += vec2(ripple1 * 0.0045 + ripple2 * 0.002, ripple1 * 0.003);
    refl_uv = clamp(refl_uv, vec2(0.002), vec2(0.998));

    vec3 refl_col = deep_ice * 1.4;
    if (u_has_reflection > 0.5) {
        vec3 s0 = texture2D(p3d_Texture0, refl_uv).rgb;
        vec3 s1 = texture2D(p3d_Texture0, clamp(refl_uv + vec2(0.003, 0.002), 0.002, 0.998)).rgb;
        vec3 s2 = texture2D(p3d_Texture0, clamp(refl_uv - vec2(0.003, 0.002), 0.002, 0.998)).rgb;
        refl_col = (s0 * 0.5 + s1 * 0.25 + s2 * 0.25);
    }

    // Fresnel factor: grazing angles reflect strongly
    float ndv = max(dot(N, V), 0.0);
    float fresnel = 0.28 + 0.68 * pow(1.0 - ndv, 2.4);
    vec3 color_rgb = mix(ice_base, refl_col * 0.95, fresnel * (1.0 - edge_frost * 0.45));

    // Moonlight + warm holiday point-light specular glints on ice
    vec3 L_moon = normalize(u_moon_dir);
    vec3 H_moon = normalize(L_moon + V);
    color_rgb += u_moon_color * pow(max(dot(N, H_moon), 0.0), 48.0) * 0.55;

    for (int i = 0; i < 16; ++i) {
        float radius = u_light_pos[i].w;
        float intensity = u_light_col[i].w;
        if (radius > 0.01 && intensity > 0.001) {
            vec3 to_light = u_light_pos[i].xyz - v_world_pos;
            float dist = length(to_light);
            if (dist < radius * 1.6) {
                vec3 L = to_light / max(dist, 0.0001);
                float ratio = 1.0 - (dist / (radius * 1.6));
                float atten = ratio * ratio * intensity;
                vec3 H = normalize(L + V);
                float sp = pow(max(dot(N, H), 0.0), 56.0);
                color_rgb += u_light_col[i].rgb * sp * atten * 0.85;
                color_rgb += u_light_col[i].rgb * atten * 0.045;
            }
        }
    }

    // Distance fog
    float cam_dist = length(u_camera_pos - v_world_pos);
    float fog_t = clamp((cam_dist - u_fog_start) / max(u_fog_end - u_fog_start, 1.0), 0.0, 1.0);
    color_rgb = mix(color_rgb, u_fog_color, fog_t * fog_t);

    // Soft shoreline alpha blend
    float shore_alpha = 1.0 - smoothstep(0.46, 0.505, length(v_uv - vec2(0.5, 0.5)));
    gl_FragColor = vec4(color_rgb, clamp(0.88 + 0.12 * fresnel, 0.0, 1.0) * shore_alpha);
}
''',
    default_input={
        'u_has_reflection': 0.0,
        'u_time': 0.0,
        'u_camera_pos': Vec3(0, 6, -24),
        'u_moon_dir': Vec3(-0.35, 0.72, 0.58),
        'u_moon_color': Vec3(0.42, 0.56, 0.88),
        'u_fog_color': Vec3(0.045, 0.075, 0.165),
        'u_fog_start': 36.0,
        'u_fog_end': 135.0,
    },
)


def install_glsl120_defaults():
    """Patch Ursina default shaders in-place to GLSL 1.20 before creating Ursina()."""
    import ursina.entity as u_entity
    import ursina.text as u_text
    from ursina.shaders.text_shader import text_shader
    from ursina.shaders.unlit_shader import unlit_shader
    from ursina.shaders.unlit_with_fog_shader import unlit_with_fog_shader

    for sh in (unlit_shader, unlit_with_fog_shader):
        sh.vertex = UI_UNLIT_120_SHADER.vertex
        sh.fragment = UI_UNLIT_120_SHADER.fragment
        sh.default_input = dict(UI_UNLIT_120_SHADER.default_input)
        sh._shader = None

    text_shader.vertex = TEXT_120_SHADER.vertex
    text_shader.fragment = TEXT_120_SHADER.fragment
    text_shader.default_input = dict(TEXT_120_SHADER.default_input)
    text_shader._shader = None

    Entity.default_shader = UI_UNLIT_120_SHADER
    u_entity.unlit_shader = UI_UNLIT_120_SHADER
    u_entity.unlit_with_fog_shader = UI_UNLIT_120_SHADER
    u_text.text_shader = TEXT_120_SHADER


# ---------------------------------------------------------------------------
# Atmosphere & Dynamic Point-Light Manager
# ---------------------------------------------------------------------------

class WinterAtmosphere:
    """Controls moonlight, winter fog, and 16 warm dynamic holiday point lights."""

    def __init__(self):
        self.light_positions = PTA_LVecBase4f.emptyArray(MAX_POINT_LIGHTS)
        self.light_colors = PTA_LVecBase4f.emptyArray(MAX_POINT_LIGHTS)
        self.base_lights = []
        for i in range(MAX_POINT_LIGHTS):
            self.light_positions[i] = LVecBase4f(0, 0, 0, 0)
            self.light_colors[i] = LVecBase4f(0, 0, 0, 0)

        self.time = 0.0
        self.fog_color = Vec3(0.042, 0.072, 0.165)

        for sh in (WINTER_SCENE_SHADER, ICE_REFLECTION_SHADER):
            sh.default_input['u_light_pos'] = self.light_positions
            sh.default_input['u_light_col'] = self.light_colors
            sh.default_input['u_fog_color'] = self.fog_color

    def add_point_light(self, pos, rgb, radius=14.0, intensity=1.0, flicker_amp=0.06, flicker_speed=2.4):
        idx = len(self.base_lights)
        if idx >= MAX_POINT_LIGHTS:
            return
        self.base_lights.append({
            'idx': idx,
            'pos': pos,
            'rgb': rgb,
            'radius': radius,
            'intensity': intensity,
            'flicker_amp': flicker_amp,
            'flicker_speed': flicker_speed,
            'phase': random.uniform(0.0, math.tau),
        })
        self.light_positions[idx] = LVecBase4f(pos[0], pos[1], pos[2], radius)
        self.light_colors[idx] = LVecBase4f(rgb[0], rgb[1], rgb[2], intensity)

    def bind_scene_root(self, root_np):
        root_np.setShaderInput('u_light_pos', self.light_positions)
        root_np.setShaderInput('u_light_col', self.light_colors)
        root_np.setShaderInput('u_fog_color', self.fog_color)

    def update(self, dt, camera_pos):
        self.time += dt
        for item in self.base_lights:
            idx = item['idx']
            wave = (
                math.sin(self.time * item['flicker_speed'] + item['phase']) * 0.65
                + math.sin(self.time * item['flicker_speed'] * 2.13 + item['phase'] * 1.7) * 0.35
            )
            mod = 1.0 + wave * item['flicker_amp']
            r, g, b = item['rgb']
            self.light_colors[idx] = LVecBase4f(r, g, b, item['intensity'] * mod)

        cam_v = LVecBase3f(camera_pos[0], camera_pos[1], camera_pos[2])
        scene.setShaderInput('u_camera_pos', cam_v)
        scene.setShaderInput('u_time', float(self.time))


# ---------------------------------------------------------------------------
# Real-Time Planar Pond Reflection
# ---------------------------------------------------------------------------

class PondReflectionManager:
    """Renders a live mirrored reflection pass onto the frozen pond ice surface."""

    REFLECTION_HIDE_MASK = BitMask32.bit(1)

    def __init__(self, app, pond_entity, pond_y=-0.06, resolution=768):
        self.app = app
        self.pond_entity = pond_entity
        self.pond_y = pond_y
        self.enabled = False
        self.buffer = None
        self.refl_cam = None
        self.refl_tex = None

        try:
            self.buffer = app.win.makeTextureBuffer('pond_reflection', resolution, resolution)
            if self.buffer is None:
                return
            self.buffer.setClearColor((0.035, 0.065, 0.145, 1.0))
            self.buffer.setSort(-10)

            self.refl_tex = self.buffer.getTexture()
            self.refl_tex.setWrapU(PandaTexture.WMClamp)
            self.refl_tex.setWrapV(PandaTexture.WMClamp)

            self.refl_cam = app.makeCamera(self.buffer)
            self.refl_cam.reparentTo(app.render)
            lens = app.camLens
            refl_lens = self.refl_cam.node().getLens()
            refl_lens.setFov(lens.getFov())
            refl_lens.setNearFar(lens.getNear(), lens.getFar())

            self.pond_entity.hide(self.REFLECTION_HIDE_MASK)
            self.refl_cam.node().setCameraMask(self.REFLECTION_HIDE_MASK)

            clip_plane = PlaneNode('pond_clip', Plane((0, 1, 0), (0, pond_y - 0.05, 0)))
            clip_np = app.render.attachNewNode(clip_plane)
            clip_attr = ClipPlaneAttrib.make(ClipPlaneAttrib.OAdd, clip_np.node())
            self.refl_cam.node().setInitialState(
                self.refl_cam.node().getInitialState().addAttrib(clip_attr)
            )

            self.pond_entity.setTexture(self.refl_tex)
            self.pond_entity.set_shader_input('u_has_reflection', 1.0)
            self.enabled = True
        except Exception:
            self.enabled = False
            self.pond_entity.set_shader_input('u_has_reflection', 0.0)

    def update(self):
        if not self.enabled or self.refl_cam is None:
            return

        main_lens = self.app.camLens
        refl_lens = self.refl_cam.node().getLens()
        refl_lens.setFov(main_lens.getFov())
        refl_lens.setAspectRatio(main_lens.getAspectRatio())

        pos = camera.world_position
        fwd = camera.forward
        up = camera.up

        mirrored_pos = (pos.x, 2.0 * self.pond_y - pos.y, pos.z)
        mirrored_target = (
            mirrored_pos[0] + fwd.x,
            mirrored_pos[1] - fwd.y,
            mirrored_pos[2] + fwd.z,
        )
        mirrored_up = (-up.x, up.y, -up.z)
        self.refl_cam.setPos(*mirrored_pos)
        self.refl_cam.lookAt(LVecBase3f(*mirrored_target), LVecBase3f(*mirrored_up))


# ---------------------------------------------------------------------------
# Twinkling Fairy Lights System
# ---------------------------------------------------------------------------

class FairyLightsSystem:
    """Animates smooth twinkling warm-gold and holiday fairy bulbs."""

    def __init__(self):
        self.bulbs = []
        self.time = 0.0

    def register(self, entity, base_color, phase=None, speed=2.6, min_scale=0.72, max_scale=1.18):
        if phase is None:
            phase = random.uniform(0.0, math.tau)
        self.bulbs.append({
            'entity': entity,
            'base_color': base_color,
            'base_scale': entity.scale_x,
            'phase': phase,
            'speed': speed,
            'min_scale': min_scale,
            'max_scale': max_scale,
        })

    def update(self, dt):
        self.time += dt
        for b in self.bulbs:
            t = 0.5 + 0.5 * math.sin(self.time * b['speed'] + b['phase'])
            twinkle = t * t
            emissive = 0.95 + 1.45 * twinkle
            b['entity'].set_shader_input('u_emissive', emissive)
            s = b['base_scale'] * (b['min_scale'] + (b['max_scale'] - b['min_scale']) * twinkle)
            b['entity'].scale = (s, s, s)


# ---------------------------------------------------------------------------
# Real-Time Falling Snow Particle System (Vectorized Single-Mesh)
# ---------------------------------------------------------------------------

class SnowSystem:
    """1,150 drifting 3D snowflakes rendered in a single dynamic Mesh."""

    def __init__(self, count=1150, bounds_xz=40.0, max_y=25.0):
        self.count = count
        self.bounds_xz = bounds_xz
        self.max_y = max_y
        self.time = 0.0

        rng = np.random.default_rng(2026)
        self.pos = np.empty((count, 3), dtype=np.float32)
        self.pos[:, 0] = rng.uniform(-bounds_xz, bounds_xz, count)
        self.pos[:, 1] = rng.uniform(0.2, max_y, count)
        self.pos[:, 2] = rng.uniform(-bounds_xz, bounds_xz, count)

        self.fall_speed = rng.uniform(1.1, 2.7, count).astype(np.float32)
        self.sizes = rng.uniform(0.035, 0.095, count).astype(np.float32)
        self.phase = rng.uniform(0.0, math.tau, count).astype(np.float32)
        self.sway_amp = rng.uniform(0.35, 1.05, count).astype(np.float32)
        self.sway_freq = rng.uniform(0.5, 1.35, count).astype(np.float32)

        tris = []
        colors = []
        uvs = []
        for i in range(count):
            base = i * 4
            tris.append((base, base + 1, base + 2))
            tris.append((base, base + 2, base + 3))
            shade = float(rng.uniform(0.84, 1.0))
            alpha = float(rng.uniform(0.62, 0.96))
            col = (shade * 0.92, shade * 0.96, 1.0, alpha)
            colors.extend([col, col, col, col])
            uvs.extend([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])

        self._verts = np.zeros((count * 4, 3), dtype=np.float32)
        self._build_quads(Vec3(1, 0, 0), Vec3(0, 1, 0))

        self.mesh = Mesh(
            vertices=self._verts.tolist(),
            triangles=tris,
            uvs=uvs,
            colors=colors,
            mode='triangle',
        )
        self.entity = Entity(
            model=self.mesh,
            shader=UI_UNLIT_120_SHADER,
            double_sided=True,
            unlit=True,
        )
        self.entity.set_shader_input('u_use_texture', 0.0)
        self.entity.setTransparency(TransparencyAttrib.MAlpha)
        self.entity.setDepthWrite(False)

    def _build_quads(self, right, up):
        rx, ry, rz = right[0], right[1], right[2]
        ux, uy, uz = up[0], up[1], up[2]

        sx = self.sizes[:, None]
        r_off = sx * np.array([rx, ry, rz], dtype=np.float32)
        u_off = sx * np.array([ux, uy, uz], dtype=np.float32)

        self._verts[0::4] = self.pos - r_off
        self._verts[1::4] = self.pos - u_off
        self._verts[2::4] = self.pos + r_off
        self._verts[3::4] = self.pos + u_off

    def update(self, dt):
        self.time += dt
        dt_f = min(dt, 0.05)

        wind_x = 0.45 + 0.25 * math.sin(self.time * 0.27)
        wind_z = 0.18 * math.cos(self.time * 0.21)

        self.pos[:, 1] -= self.fall_speed * dt_f
        self.pos[:, 0] += (wind_x + np.sin(self.time * self.sway_freq + self.phase) * self.sway_amp) * dt_f
        self.pos[:, 2] += (wind_z + np.cos(self.time * self.sway_freq * 0.8 + self.phase) * self.sway_amp * 0.7) * dt_f

        wrap_y = self.pos[:, 1] < 0.08
        if np.any(wrap_y):
            self.pos[wrap_y, 1] += self.max_y

        b = self.bounds_xz
        self.pos[:, 0] = np.where(self.pos[:, 0] > b, self.pos[:, 0] - 2 * b, self.pos[:, 0])
        self.pos[:, 0] = np.where(self.pos[:, 0] < -b, self.pos[:, 0] + 2 * b, self.pos[:, 0])
        self.pos[:, 2] = np.where(self.pos[:, 2] > b, self.pos[:, 2] - 2 * b, self.pos[:, 2])
        self.pos[:, 2] = np.where(self.pos[:, 2] < -b, self.pos[:, 2] + 2 * b, self.pos[:, 2])

        self._build_quads(camera.right, camera.up)

        self.mesh.vertices = self._verts.tolist()
        self.mesh.generate()


# ---------------------------------------------------------------------------
# Chimney Smoke Particle System
# ---------------------------------------------------------------------------

class SmokeSystem:
    """Soft rising smoke wisps from cottage stone chimneys."""

    def __init__(self, chimney_tops, puffs_per_chimney=7):
        self.puffs = []
        for origin in chimney_tops:
            for j in range(puffs_per_chimney):
                age = (j / puffs_per_chimney) * 5.6
                ent = Entity(
                    model='sphere',
                    position=Vec3(origin[0], origin[1], origin[2]),
                    scale=0.22,
                    color=Color(0.76, 0.83, 0.94, 0.24),
                    shader=WINTER_SCENE_SHADER,
                )
                ent.set_shader_input('u_specular', 0.0)
                ent.set_shader_input('u_emissive', 0.08)
                ent.setTransparency(TransparencyAttrib.MAlpha)
                ent.setDepthWrite(False)
                self.puffs.append({
                    'entity': ent,
                    'origin': Vec3(*origin),
                    'age': age,
                    'lifetime': 5.6,
                    'seed': random.uniform(0.0, math.tau),
                })

    def update(self, dt):
        dt_f = min(dt, 0.05)
        for p in self.puffs:
            p['age'] += dt_f
            if p['age'] >= p['lifetime']:
                p['age'] -= p['lifetime']

            t = p['age'] / p['lifetime']
            ox, oy, oz = p['origin']
            rise = t * 4.2
            drift_x = t * 1.85 + math.sin(t * 4.0 + p['seed']) * 0.28 * t
            drift_z = t * 0.65 + math.cos(t * 3.5 + p['seed']) * 0.22 * t

            ent = p['entity']
            ent.position = (ox + drift_x, oy + rise, oz + drift_z)
            s = 0.16 + 0.56 * (t ** 0.8)
            ent.scale = (s, s * 0.82, s)
            fade = math.sin(min(1.0, t * 4.5) * math.pi * 0.5) * ((1.0 - t) ** 1.6)
            ent.alpha = 0.24 * fade
