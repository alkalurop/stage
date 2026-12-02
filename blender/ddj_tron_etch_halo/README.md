# DDJ-FLX10 Tron etch halo

**Procedural Geometry Nodes** on a volume box above the deck — subdivided grid → random edge cull → curve tubes → emissive halo. No Python-baked curve geometry.

Volume: mixer XY (slight inset), floor **1 cm** above deck top, height **3×** mixer Z.

## Objects

| Object | Role |
| --- | --- |
| `IX_Tron_Field` | Volume cube + **TronEtch** Geometry Nodes modifier |
| `IX_Tron_Volume_Guide` | Wire box reference (hide when happy) |

Node group: **`IX_Tron_EtchTube_Geo`**

## Modifier inputs

| Input | Typical | Notes |
| --- | --- | --- |
| **Tube Radius** | `0.001` | **Meters** (~1 mm). If you see a huge white blob, this was set to `3` — that is 3 m tubes. |
| **Grid Level** | 5 | Subdivide density (2–7) |
| **Edge Keep** | 0.36 | Fraction of grid edges kept (etch density) |
| **Seed** | 17 | Random edge pattern |
| **Profile Segments** | 8 | Tube profile smoothness |

## Run

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b your_scene.blend \
  --python setup.py
```

MCP (bridge, blend open):

```text
script_path → …/stage/blender/ddj_tron_etch_halo/setup.py
```

Re-build:

```python
build_tron_halo({"grid_level": 6, "edge_keep": 0.42, "tube_radius_m": 0.0012})
```

Default **lookdev** is **`tron_legacy`** (cyan/orange neon, no white grid, Filmic exposure −1.15, tight bloom). Pad-accurate colors: `build_tron_halo({"lookdev": "mixer"})`.

After moving the camera:

```python
apply_tron_lookdev()  # lights + grade + material, no grid rebuild
```

Tune Legacy: `emission_strength` (~2.2), `exposure` (−1.15), `rim_power` (140), `key_power` (35).

## Edit mode vs object mode

The old workflow used a **Curve** object: Edit Mode showed control points; Object Mode applied **Curve to Mesh** with **Tube Radius**. A radius of **3** (meters) looked correct in Edit Mode but exploded in Object Mode.

The current workflow uses a **Mesh** volume and builds tubes entirely in Geometry Nodes — same scale in all modes.
