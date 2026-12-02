# Wave displacement (domain-warped stripes)

Marble / op-art **zebra waves** — not Voronoi cells. Pipeline:

1. Low-frequency **Noise** offsets X/Y (domain warp).
2. Diagonal mix → **sin(frequency × u)**.
3. **> 0** → hard black & white for Photoshop Displace.

Geometry Nodes modifier **Stage_WaveDisplacement** ripples the mesh in Z for preview; render uses the emission shader (modifier off for render).

## Export

```bash
./render.sh
# WARP=0.65 FREQ=22 RES=4096 ./render.sh
```

Output: `~/local_tools/stage/displacement_waves/wave_disp_0001.png` + `.blend`.

## Tuning (match your reference)

| Control | Effect |
| --- | --- |
| `stripe_frequency` / `--freq` | More bands (default **26**) |
| `warp_strength` / `--warp` | Liquid bend (default **0.62**) |
| `noise_scale` | Large smooth warp blobs (default **1.35**) |
| `warp_detail_mix` | Fine noise mixed into warp (default **0.16**) |
| `band_softness` | Slight edge soften for export (default **0.04**) |
| `stripe_angle` | Diagonal mix (~**0.68**) |

Node trees are built in **labeled frames** (Coordinates → Domain warp → Stripe phase → Threshold) so you can edit like a Houdini network. GN modifier inputs **Frequency / Warp / Angle** are wired live.

In Blender: open `wave_displacement.blend` → modifier inputs on **Stage_Wave_Plane**.

## vs Voronoi tool

Use [`displacement_voronoi/`](../displacement_voronoi/) for cellular maps. Use **this folder** for flowing wave displacement like your original PNG.
