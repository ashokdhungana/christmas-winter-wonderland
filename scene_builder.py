"""
Procedural 3D scene builders for the Christmas Winter Wonderland:
- Rolling snowy alpine terrain & frozen pond basin
- Hero Christmas tree with snow-dusted scalloped boughs, ornaments, spiral fairy lights, & golden star topper
- Clustered wrapped gift boxes with glossy ribbons & 3D bows
- Floating 3D golden "Merry Christmas" sky sign
- 6 distinct snowy wooden cottages with icicles, glowing amber windows, stone chimneys, & door wreaths
- Central village square, vintage street lamps, wooden fences, & garlanded arched footbridge
- Snow-covered pine forest, distant snowy mountains, starry sky dome, & moon
"""

import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from panda3d.core import TransparencyAttrib
from ursina import Color, Entity, Mesh, Texture, Vec2, Vec3, color, scene
from ursina.models.procedural.cone import Cone
from ursina.models.procedural.cylinder import Cylinder

from effects import (
    HUD_120_SHADER,
    ICE_REFLECTION_SHADER,
    UI_UNLIT_120_SHADER,
    WINTER_SCENE_SHADER,
)


def rgb255(r, g, b):
    return Color(r / 255.0, g / 255.0, b / 255.0, 1.0)


def rgba255(r, g, b, a):
    return Color(r / 255.0, g / 255.0, b / 255.0, a / 255.0)


POND_CENTER = (0.0, -13.5)
POND_RADII = (6.3, 4.3)
POND_Y = -0.06


# ---------------------------------------------------------------------------
# Terrain Height Function
# ---------------------------------------------------------------------------

def terrain_height(x, z):
    """Deterministic rolling snow terrain with flat plaza and sunken pond basin."""
    r = math.hypot(x, z)

    px = (x - POND_CENTER[0]) / POND_RADII[0]
    pz = (z - POND_CENTER[1]) / POND_RADII[1]
    pr2 = px * px + pz * pz
    pond_dip = -0.82 * math.exp(-max(0.0, pr2) * 2.15) if pr2 < 2.2 else 0.0

    pond_rim = 0.14 * math.exp(-((math.sqrt(pr2) - 1.15) ** 2) * 14.0) if pr2 < 2.8 else 0.0

    plaza_blend = max(0.0, min(1.0, (r - 12.5) / 11.0))
    plaza_blend = plaza_blend * plaza_blend * (3.0 - 2.0 * plaza_blend)

    pond_clear = 1.0 - math.exp(-max(0.0, pr2 - 0.5) * 0.8) if pr2 < 4.5 else 1.0

    hills = (
        1.65 * math.sin(x * 0.065 + 0.4) * math.cos(z * 0.06 - 0.3)
        + 1.05 * math.sin(x * 0.11 - z * 0.09 + 1.2)
        + 0.45 * math.cos(x * 0.19 + z * 0.17)
    )
    outer_rise = max(0.0, (r - 24.0) * 0.12) ** 1.25
    hill_height = (hills + outer_rise) * plaza_blend * pond_clear

    micro = 0.03 * math.sin(x * 0.45) * math.cos(z * 0.42) * min(1.0, max(0.0, (r - 5.2) / 5.0))

    return pond_dip + pond_rim + hill_height + micro


# ---------------------------------------------------------------------------
# Procedural Textures (In-Memory Pillow)
# ---------------------------------------------------------------------------

def _make_wood_texture():
    img = Image.new('RGBA', (256, 256), (112, 72, 42, 255))
    draw = ImageDraw.Draw(img)
    rng = random.Random(11)
    plank_h = 32
    for row in range(8):
        y0 = row * plank_h
        tint = rng.randint(-12, 12)
        base = (108 + tint, 69 + tint // 2, 40 + tint // 3, 255)
        draw.rectangle([0, y0, 256, y0 + plank_h - 2], fill=base)
        draw.line([0, y0 + plank_h - 1, 256, y0 + plank_h - 1], fill=(48, 28, 16, 255), width=2)
        for _ in range(18):
            gy = y0 + rng.randint(2, plank_h - 4)
            col = (84 + rng.randint(-10, 14), 52 + rng.randint(-8, 10), 28 + rng.randint(-6, 8), 160)
            draw.line([0, gy, 256, gy + rng.randint(-2, 2)], fill=col, width=1)
    return Texture(img, filtering='bilinear')


def _make_stone_texture():
    img = Image.new('RGBA', (256, 256), (86, 94, 110, 255))
    draw = ImageDraw.Draw(img)
    rng = random.Random(22)
    rows = 8
    rh = 256 // rows
    for r in range(rows):
        offset = (r % 2) * 24
        y0 = r * rh
        for c in range(-1, 7):
            x0 = c * 44 + offset
            shade = rng.randint(-18, 20)
            stone_col = (94 + shade, 100 + shade, 114 + shade, 255)
            draw.rounded_rectangle([x0 + 2, y0 + 2, x0 + 42, y0 + rh - 2], radius=6, fill=stone_col)
    return Texture(img, filtering='bilinear')


def _make_window_glow_texture():
    size = 256
    img = Image.new('RGBA', (size, size), (255, 198, 92, 255))
    px = img.load()
    for y in range(size):
        for x in range(size):
            nx = (x / (size - 1)) * 2.0 - 1.0
            ny = (y / (size - 1)) * 2.0 - 1.0
            d = math.sqrt(nx * nx * 0.8 + ny * ny * 0.8)
            warm = max(0.0, 1.0 - d * 0.55)
            r = int(min(255, 225 + 30 * warm))
            g = int(min(255, 130 + 108 * warm))
            b = int(min(255, 42 + 120 * (warm ** 1.8)))
            px[x, y] = (r, g, b, 255)

    draw = ImageDraw.Draw(img)
    frame_col = (54, 34, 22, 255)
    draw.rectangle([0, 0, size - 1, size - 1], outline=frame_col, width=14)
    draw.rectangle([size // 2 - 6, 0, size // 2 + 6, size], fill=frame_col)
    draw.rectangle([0, size // 2 - 6, size, size // 2 + 6], fill=frame_col)
    frost = (228, 238, 252, 210)
    draw.polygon([(12, size - 12), (56, size - 12), (12, size - 44)], fill=frost)
    draw.polygon([(size - 12, size - 12), (size - 56, size - 12), (size - 12, size - 44)], fill=frost)
    return Texture(img, filtering='bilinear')


def _make_merry_christmas_texture():
    w, h = 1024, 320
    glow_layer = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    text_layer = Image.new('RGBA', (w, h), (0, 0, 0, 0))

    font_candidates = [
        '/System/Library/Fonts/Supplemental/Apple Chancery.ttf',
        '/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf',
        '/System/Library/Fonts/Supplemental/Times New Roman Bold Italic.ttf',
    ]
    font = None
    for path in font_candidates:
        if os.path.exists(path):
            try:
                font = ImageFont.truetype(path, 118)
                break
            except Exception:
                pass
    if font is None:
        try:
            import ursina
            fallback = os.path.join(os.path.dirname(ursina.__file__), 'fonts', 'OpenSans-Regular.ttf')
            font = ImageFont.truetype(fallback, 102)
        except Exception:
            font = ImageFont.load_default()

    label = 'Merry Christmas'
    tmp_draw = ImageDraw.Draw(glow_layer)
    bbox = tmp_draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (w - tw) // 2 - bbox[0]
    ty = (h - th) // 2 - bbox[1] - 6

    gdraw = ImageDraw.Draw(glow_layer)
    gdraw.text((tx, ty), label, font=font, fill=(255, 195, 65, 225))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=14))

    tdraw = ImageDraw.Draw(text_layer)
    for ox, oy in [(-3, -3), (3, -3), (-3, 3), (3, 3), (0, 4), (0, -3)]:
        tdraw.text((tx + ox, ty + oy), label, font=font, fill=(135, 76, 12, 240))
    tdraw.text((tx, ty), label, font=font, fill=(255, 228, 122, 255))

    grad = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    gpx = grad.load()
    tpx = text_layer.load()
    for y in range(h):
        yf = y / max(1, h - 1)
        bright = 1.0 - abs(yf - 0.42) * 0.48
        for x in range(w):
            r, g, b, a = tpx[x, y]
            if a > 10:
                gpx[x, y] = (
                    int(min(255, r * (0.95 + 0.12 * bright))),
                    int(min(255, g * (0.86 + 0.18 * bright))),
                    int(min(255, b * (0.65 + 0.45 * bright))),
                    a,
                )

    combined = Image.alpha_composite(glow_layer, grad)
    return Texture(combined, filtering='bilinear')


def _make_glow_texture():
    size = 128
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    px = img.load()
    for y in range(size):
        for x in range(size):
            nx = (x / (size - 1)) * 2.0 - 1.0
            ny = (y / (size - 1)) * 2.0 - 1.0
            d = math.sqrt(nx * nx + ny * ny)
            alpha = max(0.0, 1.0 - d) ** 2.4
            px[x, y] = (255, 224, 128, int(alpha * 220))
    return Texture(img, filtering='bilinear')


def make_textures():
    return {
        'wood': _make_wood_texture(),
        'stone': _make_stone_texture(),
        'window': _make_window_glow_texture(),
        'merry_christmas': _make_merry_christmas_texture(),
        'glow': _make_glow_texture(),
    }


# ---------------------------------------------------------------------------
# Shader Helper
# ---------------------------------------------------------------------------

def _styled_entity(
    parent=scene,
    model='cube',
    position=(0, 0, 0),
    rotation=(0, 0, 0),
    scale=(1, 1, 1),
    col=color.white,
    texture=None,
    texture_scale=(1, 1),
    specular=0.1,
    shininess=24.0,
    emissive=0.0,
    snow_sparkle=0.0,
    fog_factor=1.0,
    double_sided=False,
):
    ent = Entity(
        parent=parent,
        model=model,
        position=position,
        rotation=rotation,
        scale=scale,
        color=col,
        texture=texture,
        shader=WINTER_SCENE_SHADER,
        double_sided=double_sided,
    )
    ent.set_shader_input('u_use_texture', 1.0 if texture is not None else 0.0)
    ent.set_shader_input('u_texture_scale', Vec2(*texture_scale))
    ent.set_shader_input('u_specular', float(specular))
    ent.set_shader_input('u_shininess', float(shininess))
    ent.set_shader_input('u_emissive', float(emissive))
    ent.set_shader_input('u_snow_sparkle', float(snow_sparkle))
    ent.set_shader_input('u_fog_factor', float(fog_factor))
    return ent


# ---------------------------------------------------------------------------
# 1. Sky Dome, Stars & Moon
# ---------------------------------------------------------------------------

def build_sky_and_moon():
    rings = 18
    segs = 32
    radius = 165.0
    verts = []
    tris = []
    colors = []

    zenith = (0.015, 0.032, 0.095, 1.0)
    mid_sky = (0.035, 0.068, 0.165, 1.0)
    horizon = (0.055, 0.092, 0.210, 1.0)

    for r_i in range(rings + 1):
        v = r_i / rings
        phi = -0.15 * math.pi + v * (0.65 * math.pi)
        y = radius * math.sin(phi)
        ring_r = radius * math.cos(phi)

        t = max(0.0, min(1.0, (y + 12.0) / (radius + 12.0)))
        if t < 0.35:
            k = t / 0.35
            c = tuple(horizon[j] * (1 - k) + mid_sky[j] * k for j in range(4))
        else:
            k = (t - 0.35) / 0.65
            c = tuple(mid_sky[j] * (1 - k) + zenith[j] * k for j in range(4))

        for s_i in range(segs):
            theta = (s_i / segs) * math.tau
            verts.append((ring_r * math.cos(theta), y, ring_r * math.sin(theta)))
            colors.append(c)

    for r_i in range(rings):
        for s_i in range(segs):
            n_s = (s_i + 1) % segs
            a = r_i * segs + s_i
            b = r_i * segs + n_s
            c = (r_i + 1) * segs + s_i
            d = (r_i + 1) * segs + n_s
            tris.append((a, b, d))
            tris.append((a, d, c))

    sky_mesh = Mesh(vertices=verts, triangles=tris, colors=colors, mode='triangle')
    sky = Entity(model=sky_mesh, shader=UI_UNLIT_120_SHADER, double_sided=True, unlit=True)
    sky.set_shader_input('u_use_texture', 0.0)
    sky.setDepthWrite(False)

    rng = random.Random(101)
    s_verts = []
    s_tris = []
    s_cols = []
    idx = 0
    for _ in range(850):
        theta = rng.uniform(0.0, math.tau)
        alt = rng.uniform(0.08, 1.48)
        sr = 152.0
        sx = sr * math.cos(alt) * math.cos(theta)
        sy = sr * math.sin(alt)
        sz = sr * math.cos(alt) * math.sin(theta)
        sz_q = rng.uniform(0.14, 0.34)

        nx, ny, nz = -sx / sr, -sy / sr, -sz / sr
        rx, rz = -nz, nx
        rl = math.hypot(rx, rz) or 1.0
        rx, rz = rx / rl, rz / rl
        ux = ny * rz
        uy = nz * rx - nx * rz
        uz = -ny * rx

        s_verts.extend([
            (sx - rx * sz_q, sy, sz - rz * sz_q),
            (sx - ux * sz_q, sy - uy * sz_q, sz - uz * sz_q),
            (sx + rx * sz_q, sy, sz + rz * sz_q),
            (sx + ux * sz_q, sy + uy * sz_q, sz + uz * sz_q),
        ])
        s_tris.append((idx, idx + 1, idx + 2))
        s_tris.append((idx, idx + 2, idx + 3))
        b = rng.uniform(0.55, 1.0)
        tint = (b * 0.88, b * 0.94, b, rng.uniform(0.65, 1.0))
        s_cols.extend([tint, tint, tint, tint])
        idx += 4

    star_mesh = Mesh(vertices=s_verts, triangles=s_tris, colors=s_cols, mode='triangle')
    stars = Entity(model=star_mesh, shader=UI_UNLIT_120_SHADER, double_sided=True, unlit=True)
    stars.set_shader_input('u_use_texture', 0.0)
    stars.setTransparency(TransparencyAttrib.MAlpha)
    stars.setDepthWrite(False)

    moon_pos = Vec3(-42, 54, 72)
    moon = Entity(
        model='sphere',
        position=moon_pos,
        scale=5.6,
        color=rgb255(232, 242, 255),
        shader=UI_UNLIT_120_SHADER,
        unlit=True,
    )
    moon.set_shader_input('u_use_texture', 0.0)

    moon_halo = Entity(
        model='sphere',
        position=moon_pos,
        scale=11.0,
        color=rgba255(140, 178, 245, 42),
        shader=UI_UNLIT_120_SHADER,
        unlit=True,
    )
    moon_halo.set_shader_input('u_use_texture', 0.0)
    moon_halo.setTransparency(TransparencyAttrib.MAlpha)
    moon_halo.setDepthWrite(False)
    return sky, stars, moon


# ---------------------------------------------------------------------------
# 2. Rolling Snow Terrain
# ---------------------------------------------------------------------------

def build_terrain():
    grid = 92
    half = 76.0
    step = (half * 2.0) / grid

    heights = np.zeros((grid + 1, grid + 1), dtype=np.float32)
    for iz in range(grid + 1):
        z = -half + iz * step
        for ix in range(grid + 1):
            x = -half + ix * step
            heights[iz, ix] = terrain_height(x, z)

    verts = []
    normals = []
    colors = []
    uvs = []
    tris = []

    for iz in range(grid + 1):
        z = -half + iz * step
        for ix in range(grid + 1):
            x = -half + ix * step
            y = float(heights[iz, ix])
            verts.append((x, y, z))
            uvs.append((x * 0.08, z * 0.08))

            hL = float(heights[iz, max(0, ix - 1)])
            hR = float(heights[iz, min(grid, ix + 1)])
            hD = float(heights[max(0, iz - 1), ix])
            hU = float(heights[min(grid, iz + 1), ix])
            nx = (hL - hR) / (2.0 * step)
            nz = (hD - hU) / (2.0 * step)
            ny = 1.0
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            normals.append((nx / nl, ny / nl, nz / nl))

            if y < -0.18:
                colors.append((0.62, 0.75, 0.94, 1.0))
            else:
                colors.append((0.88, 0.93, 1.0, 1.0))

    stride = grid + 1
    for iz in range(grid):
        for ix in range(grid):
            a = iz * stride + ix
            b = a + 1
            c = a + stride
            d = c + 1
            tris.append((a, b, c))
            tris.append((b, d, c))

    terrain_mesh = Mesh(
        vertices=verts,
        triangles=tris,
        normals=normals,
        uvs=uvs,
        colors=colors,
        mode='triangle',
    )
    terrain = _styled_entity(
        model=terrain_mesh,
        col=color.white,
        specular=0.14,
        shininess=18.0,
        snow_sparkle=1.0,
        double_sided=True,
    )
    return terrain


# ---------------------------------------------------------------------------
# 3. Scalloped Pine Bough Helper & Hero Christmas Tree
# ---------------------------------------------------------------------------

def _make_scalloped_cone_mesh(radius, height, radial_segs=26, scallop_amp=0.16, droop=0.12):
    """Creates a lush, scalloped pine bough cone with outward-flared snow-friendly tips."""
    verts = [(0.0, height, 0.0)]
    normals = [(0.0, 1.0, 0.0)]
    uvs = [(0.5, 1.0)]

    rings = [
        (0.54, height * 0.45, scallop_amp * 0.45, droop * 0.25),
        (1.0, 0.0, scallop_amp, droop),
    ]
    for r_scale, ry, amp, drp in rings:
        for i in range(radial_segs):
            ang = (i / radial_segs) * math.tau
            scallop = 1.0 + amp * math.cos(ang * 9.0)
            rr = radius * r_scale * scallop
            vx = rr * math.cos(ang)
            vz = rr * math.sin(ang)
            vy = ry - drp * (0.5 + 0.5 * math.cos(ang * 9.0))
            verts.append((vx, vy, vz))

            slope = radius / max(height, 0.1)
            nx = math.cos(ang)
            nz = math.sin(ang)
            ny = slope * 0.95
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            normals.append((nx / nl, ny / nl, nz / nl))
            uvs.append((i / radial_segs, 1.0 - r_scale))

    verts.append((0.0, 0.08, 0.0))
    normals.append((0.0, -1.0, 0.0))
    uvs.append((0.5, 0.0))
    bot_idx = len(verts) - 1

    tris = []
    for i in range(radial_segs):
        n = (i + 1) % radial_segs
        tris.append((0, 1 + n, 1 + i))
    for i in range(radial_segs):
        n = (i + 1) % radial_segs
        a = 1 + i
        b = 1 + n
        c = 1 + radial_segs + i
        d = 1 + radial_segs + n
        tris.append((a, b, d))
        tris.append((a, d, c))
    for i in range(radial_segs):
        n = (i + 1) % radial_segs
        tris.append((bot_idx, 1 + radial_segs + i, 1 + radial_segs + n))

    return Mesh(vertices=verts, triangles=tris, normals=normals, uvs=uvs, mode='triangle')


def _make_3d_star_mesh(outer_r=0.92, inner_r=0.40, depth=0.34, points=5):
    """Builds a crisp 3D faceted 5-pointed star."""
    front_apex = (0.0, 0.0, depth)
    back_apex = (0.0, 0.0, -depth)
    verts = [front_apex, back_apex]
    ring_count = points * 2
    for i in range(ring_count):
        ang = math.pi * 0.5 + (i / ring_count) * math.tau
        r = outer_r if i % 2 == 0 else inner_r
        verts.append((r * math.cos(ang), r * math.sin(ang), 0.0))

    tris = []
    for i in range(ring_count):
        a = 2 + i
        b = 2 + ((i + 1) % ring_count)
        tris.append((0, a, b))
        tris.append((1, b, a))

    m = Mesh(vertices=verts, triangles=tris, mode='triangle')
    m.generate_normals()
    return m


def build_hero_tree(atmosphere, fairy_system, textures):
    tree_root = Entity(parent=scene, position=(0, 0, 0))

    _styled_entity(
        parent=tree_root,
        model=Cylinder(resolution=14, radius=0.46, height=2.2),
        position=(0, 0.0, 0),
        col=rgb255(72, 44, 24),
        specular=0.05,
    )

    tiers = 9
    rng = random.Random(303)
    for t in range(tiers):
        frac = t / (tiers - 1)
        y = 1.25 + frac * 7.5
        rad = 3.9 * (1.0 - frac * 0.78) + 0.15
        h = 2.45 * (1.0 - frac * 0.42)
        rot_y = t * 23.0

        pine_col = rgb255(
            int(14 + frac * 12),
            int(58 + frac * 18),
            int(28 + frac * 10),
        )
        _styled_entity(
            parent=tree_root,
            model=_make_scalloped_cone_mesh(rad, h, radial_segs=28, scallop_amp=0.17, droop=0.16),
            position=(0, y, 0),
            rotation=(0, rot_y, 0),
            col=pine_col,
            specular=0.08,
            shininess=16.0,
        )

        _styled_entity(
            parent=tree_root,
            model=_make_scalloped_cone_mesh(rad * 0.93, h * 0.88, radial_segs=28, scallop_amp=0.14, droop=0.07),
            position=(0, y + h * 0.16, 0),
            rotation=(0, rot_y + 4.0, 0),
            col=rgb255(218, 232, 250),
            specular=0.18,
            shininess=22.0,
            snow_sparkle=0.75,
        )

    bulb_colors = [
        rgb255(255, 214, 118),
        rgb255(255, 184, 76),
        rgb255(255, 238, 178),
        rgb255(255, 165, 62),
    ]
    for strand in range(2):
        num_bulbs = 76
        phase_offset = strand * math.pi
        for i in range(num_bulbs):
            f = i / (num_bulbs - 1)
            y = 1.55 + f * 8.65
            r = (3.85 * (1.0 - f * 0.87)) + 0.14
            ang = f * 6.5 * math.tau + phase_offset
            bx = r * math.cos(ang)
            bz = r * math.sin(ang)
            bcol = bulb_colors[(i + strand) % len(bulb_colors)]
            bulb = _styled_entity(
                parent=tree_root,
                model='icosphere',
                position=(bx, y, bz),
                scale=0.085,
                col=bcol,
                specular=0.2,
                emissive=1.55,
            )
            fairy_system.register(
                bulb,
                bcol,
                phase=(i * 0.43 + strand * 1.9),
                speed=rng.uniform(2.1, 3.6),
            )

    orn_colors = [
        rgb255(212, 28, 38),
        rgb255(245, 194, 58),
        rgb255(215, 228, 245),
        rgb255(38, 118, 212),
    ]
    for i in range(74):
        f = (i + 0.5) / 74.0
        y = 1.65 + f * 8.15
        r = (3.65 * (1.0 - f * 0.84)) + 0.05
        ang = i * 2.39996
        ox = r * math.cos(ang)
        oz = r * math.sin(ang)
        ocol = orn_colors[i % len(orn_colors)]
        sz = rng.uniform(0.15, 0.22) * (1.0 - f * 0.25)
        _styled_entity(
            parent=tree_root,
            model='sphere',
            position=(ox, y, oz),
            scale=sz,
            col=ocol,
            specular=0.95,
            shininess=68.0,
            emissive=0.14,
        )

    star = _styled_entity(
        parent=tree_root,
        model=_make_3d_star_mesh(outer_r=0.92, inner_r=0.39, depth=0.32),
        position=(0, 11.15, 0),
        col=rgb255(255, 224, 96),
        specular=0.85,
        shininess=48.0,
        emissive=1.45,
        double_sided=True,
    )
    star_halo = Entity(
        parent=tree_root,
        model='quad',
        position=(0, 11.15, 0),
        scale=3.8,
        texture=textures['glow'],
        color=rgba255(255, 224, 128, 175),
        shader=HUD_120_SHADER,
        billboard=True,
        unlit=True,
    )
    star_halo.setTransparency(TransparencyAttrib.MAlpha)
    star_halo.setDepthWrite(False)

    atmosphere.add_point_light((0, 4.2, 0), (1.0, 0.72, 0.32), radius=21.0, intensity=1.35, flicker_amp=0.06, flicker_speed=2.1)
    atmosphere.add_point_light((0, 11.1, 0), (1.0, 0.82, 0.40), radius=15.0, intensity=0.95, flicker_amp=0.08, flicker_speed=3.1)

    return tree_root, star, star_halo


# ---------------------------------------------------------------------------
# 4. Wrapped Gift Boxes with Glossy Ribbons & 3D Bows
# ---------------------------------------------------------------------------

def _build_single_gift(parent, pos, size, yaw, box_col, rib_col):
    w, h, d = size
    g = Entity(parent=parent, position=pos, rotation=(0, yaw, 0))

    _styled_entity(
        parent=g,
        model='cube',
        position=(0, h * 0.5, 0),
        scale=(w, h, d),
        col=box_col,
        specular=0.25,
        shininess=28.0,
    )
    _styled_entity(
        parent=g,
        model='cube',
        position=(0, h * 0.94, 0),
        scale=(w * 1.05, h * 0.14, d * 1.05),
        col=box_col,
        specular=0.32,
        shininess=32.0,
    )
    rw = min(w, d) * 0.19
    _styled_entity(
        parent=g,
        model='cube',
        position=(0, h * 0.52, 0),
        scale=(rw, h * 1.04, d * 1.07),
        col=rib_col,
        specular=0.85,
        shininess=56.0,
        emissive=0.08,
    )
    _styled_entity(
        parent=g,
        model='cube',
        position=(0, h * 0.52, 0),
        scale=(w * 1.07, h * 1.04, rw),
        col=rib_col,
        specular=0.85,
        shininess=56.0,
        emissive=0.08,
    )
    bow_y = h * 1.04
    loop_r = min(w, d) * 0.22
    for ang_deg in (35, 145, 215, 325):
        rad = math.radians(ang_deg)
        lx = math.cos(rad) * loop_r * 0.72
        lz = math.sin(rad) * loop_r * 0.72
        _styled_entity(
            parent=g,
            model='sphere',
            position=(lx, bow_y + loop_r * 0.25, lz),
            rotation=(0, -ang_deg, 25),
            scale=(loop_r * 1.15, loop_r * 0.55, loop_r * 0.65),
            col=rib_col,
            specular=0.88,
            shininess=60.0,
            emissive=0.10,
        )
    _styled_entity(
        parent=g,
        model='sphere',
        position=(0, bow_y + loop_r * 0.12, 0),
        scale=loop_r * 0.55,
        col=rib_col,
        specular=0.90,
        shininess=60.0,
        emissive=0.10,
    )
    return g


def build_gift_boxes():
    gift_root = Entity(parent=scene)
    palettes = [
        (rgb255(196, 26, 38), rgb255(245, 198, 66)),
        (rgb255(230, 178, 44), rgb255(192, 24, 34)),
        (rgb255(28, 86, 178), rgb255(228, 236, 248)),
        (rgb255(26, 128, 68), rgb255(246, 202, 72)),
        (rgb255(235, 228, 212), rgb255(196, 26, 38)),
    ]

    rng = random.Random(404)
    specs = []
    for i in range(18):
        ang = (i / 18.0) * math.tau + rng.uniform(-0.14, 0.14)
        rad = rng.uniform(1.65, 3.35)
        w = rng.uniform(0.62, 1.05)
        h = rng.uniform(0.46, 0.92)
        d = rng.uniform(0.62, 1.05)
        px = rad * math.cos(ang)
        pz = rad * math.sin(ang)
        py = terrain_height(px, pz)
        pal = palettes[i % len(palettes)]
        yaw = rng.uniform(0, 360)
        specs.append(((px, py, pz), (w, h, d), yaw, pal))

        if i % 2 == 0:
            pal2 = palettes[(i + 2) % len(palettes)]
            sw, sh, sd = w * 0.62, h * 0.62, d * 0.62
            specs.append(((px + rng.uniform(-0.08, 0.08), py + h, pz + rng.uniform(-0.08, 0.08)), (sw, sh, sd), yaw + rng.uniform(-35, 35), pal2))

    for pos, size, yaw, (bcol, rcol) in specs:
        _build_single_gift(gift_root, pos, size, yaw, bcol, rcol)

    return gift_root


# ---------------------------------------------------------------------------
# 5. Floating "Merry Christmas" 3D Sky Title
# ---------------------------------------------------------------------------

def build_merry_christmas_sign(textures):
    pivot = Entity(parent=scene, position=(0, 13.15, 0))
    tex = textures['merry_christmas']

    width = 12.0
    height = 3.75
    layers = [
        (-0.18, rgb255(255, 224, 112), 1.45),
        (-0.12, rgb255(198, 128, 28), 0.70),
        (-0.06, rgb255(172, 106, 18), 0.55),
        (0.00, rgb255(160, 96, 14), 0.50),
        (0.06, rgb255(172, 106, 18), 0.55),
        (0.12, rgb255(198, 128, 28), 0.70),
        (0.18, rgb255(255, 224, 112), 1.45),
    ]
    for z_off, col, em in layers:
        card = Entity(
            parent=pivot,
            model='quad',
            position=(0, 0, z_off),
            scale=(width, height, 1),
            texture=tex,
            color=col,
            shader=WINTER_SCENE_SHADER,
            double_sided=True,
        )
        card.set_shader_input('u_use_texture', 1.0)
        card.set_shader_input('u_texture_scale', Vec2(1, 1))
        card.set_shader_input('u_emissive', em)
        card.set_shader_input('u_specular', 0.4)
        card.set_shader_input('u_fog_factor', 0.25)
        card.setTransparency(TransparencyAttrib.MAlpha)

    for sx in (-5.7, 5.7):
        _styled_entity(
            parent=pivot,
            model=_make_3d_star_mesh(outer_r=0.45, inner_r=0.19, depth=0.16),
            position=(sx, 0.05, 0),
            col=rgb255(255, 226, 106),
            specular=0.9,
            emissive=1.4,
            fog_factor=0.25,
            double_sided=True,
        )

    return pivot


# ---------------------------------------------------------------------------
# 6. Village Square, Vintage Street Lamps & Wooden Fences
# ---------------------------------------------------------------------------

def _build_street_lamp(parent, pos, atmosphere, register_light=True):
    lamp = Entity(parent=parent, position=pos)
    iron = rgb255(34, 38, 48)
    _styled_entity(parent=lamp, model=Cylinder(10, radius=0.24, height=0.35), position=(0, 0, 0), col=iron, specular=0.45, shininess=36.0)
    _styled_entity(parent=lamp, model=Cylinder(10, radius=0.11, height=3.3), position=(0, 0.3, 0), col=iron, specular=0.45, shininess=36.0)
    _styled_entity(parent=lamp, model=Cone(6, radius=0.34, height=0.25), position=(0, 3.55, 0), rotation=(180, 0, 0), col=iron, specular=0.4)
    _styled_entity(
        parent=lamp,
        model=Cylinder(6, radius=0.24, height=0.48),
        position=(0, 3.56, 0),
        col=rgb255(255, 214, 118),
        emissive=1.65,
        specular=0.2,
    )
    _styled_entity(parent=lamp, model=Cone(6, radius=0.36, height=0.34), position=(0, 4.02, 0), col=iron, specular=0.4)
    _styled_entity(parent=lamp, model=Cone(6, radius=0.32, height=0.20), position=(0, 4.18, 0), col=rgb255(225, 236, 252), snow_sparkle=0.6)

    if register_light:
        atmosphere.add_point_light(
            (pos[0], pos[1] + 3.5, pos[2]),
            (1.0, 0.74, 0.34),
            radius=13.5,
            intensity=0.88,
            flicker_amp=0.04,
            flicker_speed=3.0,
        )
    return lamp


def _build_fence_arc(parent, points, textures, fairy_system):
    wood_tex = textures['wood']
    wood_col = rgb255(122, 82, 50)
    snow_col = rgb255(226, 236, 252)

    for i, (px, pz) in enumerate(points):
        py = terrain_height(px, pz)
        _styled_entity(parent=parent, model='cube', position=(px, py + 0.48, pz), scale=(0.16, 0.96, 0.16), col=wood_col, texture=wood_tex)
        _styled_entity(parent=parent, model='sphere', position=(px, py + 0.98, pz), scale=(0.22, 0.13, 0.22), col=snow_col, snow_sparkle=0.7)

        if i < len(points) - 1:
            nx, nz = points[i + 1]
            ny = terrain_height(nx, nz)
            mx, my, mz = (px + nx) * 0.5, (py + ny) * 0.5, (pz + nz) * 0.5
            dx, dz = nx - px, nz - pz
            seg_len = math.hypot(dx, dz)
            yaw = math.degrees(math.atan2(dx, dz))

            for rail_y in (0.36, 0.72):
                _styled_entity(
                    parent=parent,
                    model='cube',
                    position=(mx, my + rail_y, mz),
                    rotation=(0, yaw, 0),
                    scale=(0.08, 0.10, seg_len),
                    col=wood_col,
                    texture=wood_tex,
                )
            _styled_entity(
                parent=parent,
                model='cube',
                position=(mx, my + 0.66, mz),
                rotation=(0, yaw, 0),
                scale=(0.15, 0.14, seg_len * 0.92),
                col=rgb255(20, 74, 34),
            )
            bulb = _styled_entity(
                parent=parent,
                model='icosphere',
                position=(mx, my + 0.68, mz),
                scale=0.07,
                col=rgb255(255, 208, 104),
                emissive=1.5,
            )
            fairy_system.register(bulb, rgb255(255, 208, 104))


def build_village_plaza(textures, atmosphere, fairy_system):
    plaza_root = Entity(parent=scene)

    _styled_entity(
        parent=plaza_root,
        model=Cylinder(36, radius=4.5, height=0.08),
        position=(0, -0.04, 0),
        col=rgb255(212, 222, 238),
        texture=textures['stone'],
        texture_scale=(5, 5),
        specular=0.16,
        shininess=20.0,
    )
    _styled_entity(
        parent=plaza_root,
        model=Cylinder(28, radius=1.35, height=0.22),
        position=(0, -0.02, 0),
        col=rgb255(120, 128, 148),
        texture=textures['stone'],
        texture_scale=(2, 1),
    )

    lamp_coords = [
        (-6.2, -5.2, True),
        (6.2, -5.2, True),
        (-7.4, 3.8, True),
        (7.4, 3.8, True),
        (-6.8, -11.4, False),
        (6.8, -11.4, False),
        (-4.8, 9.8, False),
        (4.8, 9.8, False),
    ]
    for lx, lz, reg_light in lamp_coords:
        ly = terrain_height(lx, lz)
        _build_street_lamp(plaza_root, (lx, ly, lz), atmosphere, register_light=reg_light)

    left_arc = [(-8.6 * math.cos(a), 8.6 * math.sin(a)) for a in np.linspace(math.radians(125), math.radians(205), 6)]
    right_arc = [(8.6 * math.cos(a), 8.6 * math.sin(a)) for a in np.linspace(math.radians(-25), math.radians(55), 6)]
    _build_fence_arc(plaza_root, left_arc, textures, fairy_system)
    _build_fence_arc(plaza_root, right_arc, textures, fairy_system)

    return plaza_root


# ---------------------------------------------------------------------------
# 7. Frozen Pond & Arched Wooden Footbridge
# ---------------------------------------------------------------------------

def _make_pond_mesh(rx, rz, segs=48):
    verts = [(0.0, 0.0, 0.0)]
    normals = [(0.0, 1.0, 0.0)]
    uvs = [(0.5, 0.5)]
    for i in range(segs):
        ang = (i / segs) * math.tau
        wobble = 1.0 + 0.06 * math.sin(ang * 3.0 + 0.5) + 0.04 * math.cos(ang * 5.0)
        vx = rx * wobble * math.cos(ang)
        vz = rz * wobble * math.sin(ang)
        verts.append((vx, 0.0, vz))
        normals.append((0.0, 1.0, 0.0))
        uvs.append((0.5 + 0.48 * math.cos(ang), 0.5 + 0.48 * math.sin(ang)))

    tris = []
    for i in range(segs):
        n = (i + 1) % segs
        tris.append((0, 1 + i, 1 + n))
    return Mesh(vertices=verts, triangles=tris, normals=normals, uvs=uvs, mode='triangle')


def build_pond_and_bridge(textures, fairy_system):
    pond_root = Entity(parent=scene)

    pond = Entity(
        parent=pond_root,
        model=_make_pond_mesh(POND_RADII[0], POND_RADII[1]),
        position=(POND_CENTER[0], POND_Y, POND_CENTER[1]),
        shader=ICE_REFLECTION_SHADER,
    )
    pond.setTransparency(TransparencyAttrib.MAlpha)

    rng = random.Random(505)
    for i in range(24):
        ang = (i / 24.0) * math.tau + rng.uniform(-0.1, 0.1)
        if abs(math.sin(ang)) < 0.24:
            continue
        bx = POND_CENTER[0] + (POND_RADII[0] * 1.02) * math.cos(ang)
        bz = POND_CENTER[1] + (POND_RADII[1] * 1.02) * math.sin(ang)
        by = terrain_height(bx, bz)
        sc = rng.uniform(0.35, 0.72)
        _styled_entity(
            parent=pond_root,
            model='icosphere',
            position=(bx, by + sc * 0.22, bz),
            rotation=(rng.uniform(0, 30), rng.uniform(0, 360), rng.uniform(0, 30)),
            scale=(sc * 1.3, sc * 0.72, sc),
            col=rgb255(92, 102, 122),
            specular=0.14,
        )
        _styled_entity(
            parent=pond_root,
            model='sphere',
            position=(bx, by + sc * 0.48, bz),
            scale=(sc * 1.15, sc * 0.35, sc * 0.85),
            col=rgb255(225, 236, 252),
            snow_sparkle=0.7,
        )

    bridge = Entity(parent=pond_root, position=(POND_CENTER[0], POND_Y, POND_CENTER[1]))
    span = 12.8
    arch_h = 1.48
    planks = 24
    wood_tex = textures['wood']
    wood_col = rgb255(126, 82, 48)
    dark_wood = rgb255(86, 54, 30)

    def arch_y(x_pos):
        t = x_pos / (span * 0.5)
        return max(0.06, arch_h * (1.0 - t * t) + 0.14)

    for i in range(planks):
        f = (i + 0.5) / planks
        px = -span * 0.5 + f * span
        py = arch_y(px)
        slope_deg = math.degrees(math.atan(-2.0 * arch_h * (px / ((span * 0.5) ** 2))))
        _styled_entity(
            parent=bridge,
            model='cube',
            position=(px, py, 0),
            rotation=(0, 0, -slope_deg),
            scale=(0.44, 0.12, 2.25),
            col=wood_col,
            texture=wood_tex,
            specular=0.15,
        )

    for z_side in (-1.04, 1.04):
        post_xs = np.linspace(-span * 0.48, span * 0.48, 7)
        for j, px in enumerate(post_xs):
            py = arch_y(px)
            _styled_entity(
                parent=bridge,
                model='cube',
                position=(px, py * 0.5 + 0.42, z_side),
                scale=(0.16, py + 0.92, 0.16),
                col=dark_wood,
                texture=wood_tex,
            )
            _styled_entity(
                parent=bridge,
                model='sphere',
                position=(px, py + 0.92, z_side),
                scale=(0.22, 0.13, 0.22),
                col=rgb255(225, 236, 252),
                snow_sparkle=0.7,
            )

            if j < len(post_xs) - 1:
                nx = post_xs[j + 1]
                ny = arch_y(nx)
                mx = (px + nx) * 0.5
                my = (py + ny) * 0.5 + 0.78
                dx = nx - px
                dy = ny - py
                seg_l = math.hypot(dx, dy)
                ang = math.degrees(math.atan2(dy, dx))
                _styled_entity(
                    parent=bridge,
                    model='cube',
                    position=(mx, my, z_side),
                    rotation=(0, 0, -ang),
                    scale=(seg_l, 0.10, 0.12),
                    col=wood_col,
                    texture=wood_tex,
                )
                _styled_entity(
                    parent=bridge,
                    model='cube',
                    position=(mx, my - 0.16, z_side * 1.03),
                    rotation=(0, 0, -ang),
                    scale=(seg_l * 0.94, 0.14, 0.14),
                    col=rgb255(20, 78, 36),
                )
                bulb = _styled_entity(
                    parent=bridge,
                    model='icosphere',
                    position=(mx, my - 0.16, z_side * 1.08),
                    scale=0.075,
                    col=rgb255(255, 212, 102),
                    emissive=1.55,
                )
                fairy_system.register(bulb, rgb255(255, 212, 102))

    return pond, bridge


# ---------------------------------------------------------------------------
# 8. Snowy Wooden Cottages (6 Distinct Cottages)
# ---------------------------------------------------------------------------

def _make_gable_prism_mesh(width, wall_h, peak_h, depth):
    """Builds the triangular gable walls of a cottage so roofs seal cleanly."""
    hw = width * 0.5
    hd = depth * 0.5
    verts = [
        (-hw, wall_h, -hd), (hw, wall_h, -hd), (0.0, wall_h + peak_h, -hd),
        (-hw, wall_h, hd), (hw, wall_h, hd), (0.0, wall_h + peak_h, hd),
    ]
    tris = [
        (0, 2, 1),
        (3, 4, 5),
    ]
    m = Mesh(vertices=verts, triangles=tris, mode='triangle')
    m.generate_normals()
    return m


def _build_cottage(
    parent,
    pos,
    yaw,
    size,
    wall_col,
    trim_col,
    textures,
    atmosphere,
    chimney_tops,
    fairy_system,
    add_light=True,
):
    w, wall_h, d = size
    peak_h = w * 0.46
    c = Entity(parent=parent, position=pos, rotation=(0, yaw, 0))

    _styled_entity(
        parent=c,
        model='cube',
        position=(0, 0.22, 0),
        scale=(w + 0.24, 0.46, d + 0.24),
        col=rgb255(122, 130, 148),
        texture=textures['stone'],
        texture_scale=(2, 1),
    )

    _styled_entity(
        parent=c,
        model='cube',
        position=(0, 0.44 + wall_h * 0.5, 0),
        scale=(w, wall_h, d),
        col=wall_col,
        texture=textures['wood'],
        texture_scale=(2, 2),
        specular=0.08,
    )
    _styled_entity(
        parent=c,
        model=_make_gable_prism_mesh(w, 0.44 + wall_h, peak_h, d),
        col=wall_col,
        texture=textures['wood'],
        double_sided=True,
    )

    for sx in (-w * 0.5, w * 0.5):
        for sz in (-d * 0.5, d * 0.5):
            _styled_entity(
                parent=c,
                model='cube',
                position=(sx, 0.44 + wall_h * 0.5, sz),
                scale=(0.22, wall_h + 0.04, 0.22),
                col=trim_col,
            )

    roof_slope = math.degrees(math.atan2(peak_h, w * 0.5))
    slope_len = math.hypot(w * 0.5, peak_h) + 0.65
    roof_d = d + 0.85
    mid_y = 0.44 + wall_h + peak_h * 0.5
    off_x = w * 0.25 + 0.12

    for side in (-1, 1):
        _styled_entity(
            parent=c,
            model='cube',
            position=(side * off_x, mid_y + 0.02, 0),
            rotation=(0, 0, side * roof_slope),
            scale=(slope_len, 0.18, roof_d),
            col=trim_col,
            specular=0.12,
        )
        _styled_entity(
            parent=c,
            model='cube',
            position=(side * off_x, mid_y + 0.16, 0),
            rotation=(0, 0, side * roof_slope),
            scale=(slope_len * 1.02, 0.22, roof_d * 1.02),
            col=rgb255(228, 238, 252),
            specular=0.22,
            snow_sparkle=0.9,
        )

        eave_x = side * (w * 0.5 + 0.46)
        eave_y = 0.44 + wall_h - 0.18
        num_icicles = max(7, int(roof_d * 2.2))
        for k in range(num_icicles):
            iz = -roof_d * 0.46 + (k / (num_icicles - 1)) * (roof_d * 0.92)
            ih = 0.24 + 0.18 * ((k * 37) % 5) / 4.0
            _styled_entity(
                parent=c,
                model=Cone(6, radius=0.055, height=ih),
                position=(eave_x, eave_y, iz),
                rotation=(180, 0, 0),
                col=rgb255(198, 232, 255),
                specular=0.95,
                shininess=72.0,
                emissive=0.08,
            )

    _styled_entity(
        parent=c,
        model=Cylinder(8, radius=0.20, height=roof_d * 1.03),
        position=(0, 0.44 + wall_h + peak_h + 0.22, 0),
        rotation=(90, 0, 0),
        col=rgb255(232, 240, 255),
        snow_sparkle=0.9,
    )

    chim_x = w * 0.24
    chim_z = -d * 0.22
    chim_base_y = 0.44 + wall_h + peak_h * 0.42
    chim_h = peak_h * 0.95 + 0.95
    _styled_entity(
        parent=c,
        model='cube',
        position=(chim_x, chim_base_y + chim_h * 0.5, chim_z),
        scale=(0.68, chim_h, 0.68),
        col=rgb255(112, 118, 134),
        texture=textures['stone'],
        texture_scale=(1, 2),
    )
    _styled_entity(
        parent=c,
        model='cube',
        position=(chim_x, chim_base_y + chim_h + 0.08, chim_z),
        scale=(0.82, 0.14, 0.82),
        col=rgb255(228, 238, 252),
        snow_sparkle=0.8,
    )

    rad_yaw = math.radians(yaw)
    wx = pos[0] + chim_x * math.cos(rad_yaw) + chim_z * math.sin(rad_yaw)
    wz = pos[2] - chim_x * math.sin(rad_yaw) + chim_z * math.cos(rad_yaw)
    wy = pos[1] + chim_base_y + chim_h + 0.22
    chimney_tops.append((wx, wy, wz))

    door_z = -d * 0.5 - 0.04
    _styled_entity(
        parent=c,
        model='cube',
        position=(0, 0.44 + 0.88, door_z),
        scale=(0.92, 1.76, 0.10),
        col=rgb255(78, 42, 22),
    )
    wreath_y = 0.44 + 1.24
    for k in range(10):
        ang = (k / 10.0) * math.tau
        _styled_entity(
            parent=c,
            model='sphere',
            position=(math.cos(ang) * 0.23, wreath_y + math.sin(ang) * 0.23, door_z - 0.06),
            scale=0.09,
            col=rgb255(22, 92, 42),
        )
    _styled_entity(
        parent=c,
        model='cube',
        position=(0, wreath_y - 0.22, door_z - 0.09),
        scale=(0.16, 0.12, 0.06),
        col=rgb255(212, 28, 38),
        emissive=0.12,
    )

    _styled_entity(
        parent=c,
        model='sphere',
        position=(0.68, 0.44 + 1.55, door_z - 0.12),
        scale=0.14,
        col=rgb255(255, 214, 114),
        emissive=1.7,
    )

    win_tex = textures['window']
    win_col = rgb255(255, 214, 134)
    for wx_off in (-w * 0.29, w * 0.29):
        _styled_entity(
            parent=c,
            model='cube',
            position=(wx_off, 0.44 + wall_h * 0.54, door_z),
            scale=(0.82, 0.92, 0.08),
            col=win_col,
            texture=win_tex,
            emissive=1.35,
        )
        _styled_entity(
            parent=c,
            model='cube',
            position=(wx_off, 0.44 + wall_h * 0.54 - 0.48, door_z - 0.08),
            scale=(0.94, 0.11, 0.18),
            col=rgb255(228, 238, 252),
        )
    _styled_entity(
        parent=c,
        model='cube',
        position=(0, 0.44 + wall_h + peak_h * 0.42, door_z),
        scale=(0.66, 0.66, 0.08),
        col=win_col,
        texture=win_tex,
        emissive=1.35,
    )

    for side in (-1, 1):
        for wz_off in (-d * 0.22, d * 0.22):
            _styled_entity(
                parent=c,
                model='cube',
                position=(side * (w * 0.5 + 0.04), 0.44 + wall_h * 0.54, wz_off),
                scale=(0.08, 0.88, 0.82),
                col=win_col,
                texture=win_tex,
                emissive=1.30,
            )

    for k in range(7):
        f = k / 6.0
        bx = -w * 0.46 + f * w * 0.92
        by = 0.44 + wall_h + (1.0 - abs(f - 0.5) * 2.0) * peak_h - 0.05
        bulb = _styled_entity(
            parent=c,
            model='icosphere',
            position=(bx, by, door_z - 0.26),
            scale=0.065,
            col=rgb255(255, 212, 108),
            emissive=1.5,
        )
        fairy_system.register(bulb, rgb255(255, 212, 108))

    if add_light:
        l_wx = pos[0] - math.sin(rad_yaw) * (d * 0.5 + 1.8)
        l_wz = pos[2] - math.cos(rad_yaw) * (d * 0.5 + 1.8)
        atmosphere.add_point_light(
            (l_wx, pos[1] + 2.1, l_wz),
            (1.0, 0.68, 0.28),
            radius=13.0,
            intensity=0.82,
            flicker_amp=0.09,
            flicker_speed=4.2,
        )
    return c


def build_cottages(textures, atmosphere, fairy_system):
    cottage_root = Entity(parent=scene)
    chimney_tops = []

    cottage_specs = [
        (-14.6, -3.2, -112, (4.4, 2.7, 5.2), rgb255(168, 114, 72), rgb255(74, 46, 28), True),
        (14.6, -2.8, 112, (4.8, 2.9, 5.4), rgb255(138, 88, 54), rgb255(62, 38, 24), True),
        (-14.2, 8.2, -55, (4.6, 2.6, 5.6), rgb255(184, 132, 86), rgb255(78, 48, 28), True),
        (14.2, 8.6, 55, (4.3, 2.8, 4.8), rgb255(152, 98, 60), rgb255(66, 40, 24), True),
        (-7.0, 15.2, -22, (4.9, 2.8, 5.2), rgb255(172, 118, 74), rgb255(70, 42, 26), True),
        (7.4, 14.8, 24, (4.5, 2.7, 5.0), rgb255(144, 94, 58), rgb255(64, 38, 22), True),
    ]

    for x, z, yaw, size, wcol, tcol, add_l in cottage_specs:
        y = terrain_height(x, z) - 0.08
        _build_cottage(
            cottage_root,
            (x, y, z),
            yaw,
            size,
            wcol,
            tcol,
            textures,
            atmosphere,
            chimney_tops,
            fairy_system,
            add_light=add_l,
        )

    return cottage_root, chimney_tops


# ---------------------------------------------------------------------------
# 9. Snowy Pine Forest & Distant Alpine Mountains
# ---------------------------------------------------------------------------

def _build_pine_tree(parent, pos, scale_h, seed):
    rng = random.Random(seed)
    tree = Entity(parent=parent, position=pos)
    _styled_entity(
        parent=tree,
        model=Cylinder(8, radius=0.16 * scale_h, height=0.9 * scale_h),
        position=(0, 0, 0),
        col=rgb255(66, 40, 22),
    )
    tiers = 4
    for t in range(tiers):
        f = t / (tiers - 1)
        y = (0.55 + f * 2.15) * scale_h
        r = (1.28 * (1.0 - f * 0.64)) * scale_h
        h = (1.35 * (1.0 - f * 0.35)) * scale_h
        _styled_entity(
            parent=tree,
            model=Cone(10, radius=r, height=h),
            position=(0, y, 0),
            rotation=(0, rng.uniform(0, 360), 0),
            col=rgb255(16, 56, 30),
        )
        _styled_entity(
            parent=tree,
            model=Cone(10, radius=r * 0.90, height=h * 0.84),
            position=(0, y + h * 0.22, 0),
            col=rgb255(218, 232, 250),
            snow_sparkle=0.5,
        )
    return tree


def _make_mountain_mesh(radius, height, seed):
    rng = random.Random(seed)
    segs = 10
    verts = [(0.0, height, 0.0)]
    colors = [(0.86, 0.92, 1.0, 1.0)]
    for ring_i, (rf, hf, col) in enumerate([
        (0.48, 0.56, (0.74, 0.84, 0.98, 1.0)),
        (1.00, 0.00, (0.14, 0.22, 0.38, 1.0)),
    ]):
        for i in range(segs):
            ang = (i / segs) * math.tau
            jit = rng.uniform(0.76, 1.24)
            vx = radius * rf * jit * math.cos(ang)
            vz = radius * rf * jit * math.sin(ang)
            vy = height * hf * rng.uniform(0.86, 1.12)
            verts.append((vx, vy, vz))
            colors.append(col)

    tris = []
    for i in range(segs):
        n = (i + 1) % segs
        tris.append((0, 1 + n, 1 + i))
        a = 1 + i
        b = 1 + n
        c = 1 + segs + i
        d = 1 + segs + n
        tris.append((a, b, d))
        tris.append((a, d, c))

    m = Mesh(vertices=verts, triangles=tris, colors=colors, mode='triangle')
    m.generate_normals()
    return m


def build_forest_and_mountains():
    env_root = Entity(parent=scene)
    rng = random.Random(707)

    cottage_avoid = [(-14.6, -3.2), (14.6, -2.8), (-14.2, 8.2), (14.2, 8.6), (-7.0, 15.2), (7.4, 14.8)]

    placed = 0
    attempts = 0
    while placed < 78 and attempts < 450:
        attempts += 1
        ang = rng.uniform(0, math.tau)
        dist = rng.uniform(18.5, 56.0)
        tx = dist * math.cos(ang)
        tz = dist * math.sin(ang)

        px = (tx - POND_CENTER[0]) / (POND_RADII[0] + 3.2)
        pz = (tz - POND_CENTER[1]) / (POND_RADII[1] + 3.2)
        if px * px + pz * pz < 1.0:
            continue
        if any(math.hypot(tx - cx, tz - cz) < 5.4 for cx, cz in cottage_avoid):
            continue

        ty = terrain_height(tx, tz) - 0.08
        _build_pine_tree(env_root, (tx, ty, tz), rng.uniform(0.88, 1.68), seed=placed + 900)
        placed += 1

    num_peaks = 28
    for i in range(num_peaks):
        ang = (i / num_peaks) * math.tau + rng.uniform(-0.08, 0.08)
        dist = rng.uniform(72.0, 102.0)
        mx = dist * math.cos(ang)
        mz = dist * math.sin(ang)
        m_rad = rng.uniform(14.0, 23.0)
        m_h = rng.uniform(18.0, 38.0)
        _styled_entity(
            parent=env_root,
            model=_make_mountain_mesh(m_rad, m_h, seed=i + 1200),
            position=(mx, -2.0, mz),
            rotation=(0, rng.uniform(0, 360), 0),
            col=color.white,
            specular=0.06,
            fog_factor=0.92,
        )

    return env_root


def build_winter_wonderland(atmosphere, fairy_system):
    """Builds the entire outdoor Christmas Winter Wonderland scene."""
    textures = make_textures()
    build_sky_and_moon()
    build_terrain()
    _, star_topper, star_halo = build_hero_tree(atmosphere, fairy_system, textures)
    build_gift_boxes()
    merry_sign = build_merry_christmas_sign(textures)
    build_village_plaza(textures, atmosphere, fairy_system)
    pond_entity, _ = build_pond_and_bridge(textures, fairy_system)
    _, chimney_tops = build_cottages(textures, atmosphere, fairy_system)
    build_forest_and_mountains()

    return {
        'pond': pond_entity,
        'merry_sign': merry_sign,
        'star_topper': star_topper,
        'star_halo': star_halo,
        'chimney_tops': chimney_tops,
    }
