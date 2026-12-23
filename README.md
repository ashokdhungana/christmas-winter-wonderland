# Christmas Winter Wonderland 3D

**Live Web Demo (Vercel):** https://christmas-winter-wonderland.vercel.app

A live, real-time interactive 3D Christmas alpine village built with **Ursina** (`Panda3D` + custom GLSL 1.20 lighting & planar reflection shaders) for desktop and **Three.js (WebGL)** for the web.

## Features
- **Hero Christmas Tree & Gift Boxes:** Snow-dusted scalloped pine tiers, 150+ twinkling spiral fairy lights, glossy red/gold/silver/sapphire ornaments, a rotating 3D golden star topper, and stacked wrapped gift boxes with 3D bows.
- **Floating 3D `"Merry Christmas"` Title:** Glowing multi-layer golden title gracefully floating in the night sky above the village tree.
- **6 Snowy Wooden Cottages:** Steep snow-laden gable roofs with icicles, timber framing, stone chimneys with rising smoke particles, glowing warm amber mullioned windows, and festive door wreaths.
- **Frozen Pond & Garlanded Footbridge:** Live planar reflection on the frozen ice surface mirroring the tree and cottage lights, crossed by an arched wooden footbridge.
- **Alpine Night Atmosphere:** Cool moonlight blue vs. warm golden holiday lights, rolling snow terrain, vintage street lamps, snow-covered pine forest, distant snowy mountains, starry sky, winter fog, and 1,150 real-time falling snowflakes.

## Setup & Run in VS Code

Open this folder in VS Code and run the following commands in the VS Code terminal:

```bash
python3 -m pip install -r requirements.txt
python3 main.py
```

## Controls

| Key / Input | Action |
|---|---|
| `Space` | Pause / Resume Auto-Cinematic Orbit |
| `F` | Toggle **Auto-Cinematic Orbit** / **Free Explore Mode** |
| `W` `A` `S` `D` | Move camera horizontally (Free Explore Mode) |
| `Q` / `E` | Move camera down / up (Free Explore Mode) |
| `Shift` | Move faster (Free Explore Mode) |
| Left/Right Mouse Drag | Look around (Free Explore Mode) |
| `M` | Toggle locked-cursor mouse look (Free Explore Mode) |
| Mouse Scroll | Zoom orbit radius / dolly camera |
| `R` | Reset to Hero Postcard View |
| `H` | Show / Hide HUD overlay |
| `Esc` | Unlock mouse (or exit application) |

## Project Structure
- `main.py` — Window bootstrap, camera controller (Auto-Cinematic & Free Explore), HUD, and main loop
- `scene_builder.py` — Procedural 3D builders & in-memory textures for the village, tree, gifts, cottages, pond, bridge, forest, and mountains
- `effects.py` — GLSL 1.20 multi-light winter shaders, planar pond reflection manager, falling snow, twinkling fairy lights, and chimney smoke
- `requirements.txt` — Lightweight Python dependencies
- `web/` — Three.js + Vite WebGL version deployed to Vercel
