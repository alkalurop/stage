# Voronoi displacement export

Procedural **domain-warped Voronoi** (Distance to Edge) for Photoshop **Displace** tests. Later: ComfyUI image warp, then OSC-driven time.

## Quick export

```bash
chmod +x render.sh
./render.sh
# PNG + .blend → ~/local_tools/stage/displacement_voronoi/
```

Headless one-off:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b \
  --python export_displacement.py -- \
  --render --res 2048 --frame 1 \
  --output ~/Desktop/voronoi_disp.png \
  --save-blend ~/Desktop/voronoi_displacement.blend
```

Open the `.blend` in Blender to tweak **Stage_VoronoiDisplacement** modifier inputs (scale, warp, preview Z).

## Photoshop (smart object)

1. Open your photo. **Filter → Convert for Smart Filters** (or place image as Smart Object).
2. **File → Place Embedded** → pick `voronoi_disp_0001.png`. Scale to cover; confirm.
3. With the smart object layer selected: **Filter → Distort → Displace**. Horizontal / Vertical scale start around **10–25** (image-dependent).
4. Choose the same PNG (or a duplicate) as the displacement map.

Maps render **linear B&W** (`Raw`, PNG grayscale). Mid-gray ≈ no shift; lighter/darker push opposite directions.

Hard zebra edges: add `--hard-cells` to the Blender CLI (edit `render.sh` or pass through).

## Cursor MCP (Blender bridge)

1. Blender open → **N** panel → **MCP** → listening on `127.0.0.1:9876`.
2. Add **Approved Script Roots**: `~/github/ixamal/stage/blender/displacement_voronoi`.
3. Ask the agent to run `export_displacement.py` with `transport: bridge` and `args: { "render": true, "resolution": 2048 }`.

Headless MCP needs `blender` on `PATH`; prefer `render.sh` or the LaunchAgent workflow from ix `docs/local-setup.md`.

## Defaults (edit in `export_displacement.py` or MCP `args`)

| Key | Role |
| --- | --- |
| `voronoi_scale` | Cell density |
| `warp_strength` | Liquid marble warp (`--warp 0.5` on CLI; default off until tuned) |
| `time_scale` | Animation speed (frame driver) |
| `edge_contrast` | Ridge sharpness for Displace |
| `hard_cells` | Binary cells vs smooth height |

## Next

- ComfyUI: load PNG as warp/displacement guide on stills.
- OSC: drive `frame` or `time_scale` from ix runtime (`127.0.0.1:9000`) in a later script.
