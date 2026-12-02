"""
Stage (GPL) — DDJ-FLX10 Tron / etch-a-sketch halo tubes above the mixer.

Procedural Geometry Nodes on a volume box (no Python-baked curves).
See README.md. Do not copy into ix (Apache).
"""

from __future__ import annotations

import bpy
from mathutils import Vector

COLLECTION = "IX_TronHalo"
GEO_GROUP = "IX_Tron_EtchTube_Geo"
MAT_NAME = "IX_Tron_Halo"
FIELD_OBJ = "IX_Tron_Field"
GUIDE_OBJ = "IX_Tron_Volume_Guide"

# Tron: Legacy — cyan grid, amber/orange accents, no white neon.
TRON_LEGACY_PALETTE = [
    (0.0, 0.72, 0.92),  # program cyan
    (0.0, 0.95, 1.0),  # hot cyan core
    (0.0, 0.48, 0.68),  # deep teal
    (0.05, 0.35, 0.55),  # shadow cyan
    (1.0, 0.42, 0.04),  # CLU orange
    (1.0, 0.58, 0.12),  # amber rail
    (0.95, 0.22, 0.06),  # red warning
    (0.12, 0.55, 0.95),  # identity blue
]

MIXER_PAD_PALETTE = [
    (0.0, 1.0, 0.8),
    (0.0, 1.0, 0.4),
    (0.0, 0.6, 1.0),
    (1.0, 0.4, 0.2),
    (1.0, 0.0, 0.0),
    (0.8, 0.4, 0.8),
]

CFG = {
    "gap_above_m": 0.01,
    "height_multiplier": 3.0,
    "xy_inset": 0.012,
    "grid_level": 5,
    "edge_keep": 0.36,
    "tube_radius_m": 0.0011,
    "profile_segments": 8,
    "lookdev": "tron_legacy",  # tron_legacy | mixer
    "emission_strength": 2.2,
    "seed": 17,
    "key_power": 35.0,
    "rim_power": 140.0,
    "fill_power": 12.0,
    "exposure": -1.15,
}


def _parse_cfg() -> dict:
    out = dict(CFG)
    mcp_args = globals().get("args")
    if isinstance(mcp_args, dict):
        out.update({k: v for k, v in mcp_args.items() if v is not None})
    return out


def _world_bbox(obj: bpy.types.Object) -> dict | None:
    if obj.type != "MESH":
        return None
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs, ys, zs = zip(*[(c.x, c.y, c.z) for c in corners])
    return {
        "min": [min(xs), min(ys), min(zs)],
        "max": [max(xs), max(ys), max(zs)],
    }


def _merge_bbox(a: dict, b: dict) -> dict:
    return {
        "min": [min(a["min"][i], b["min"][i]) for i in range(3)],
        "max": [max(a["max"][i], b["max"][i]) for i in range(3)],
    }


def _scene_mixer_bbox() -> dict:
    bb = None
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.visible_get():
            continue
        if obj.name.startswith("IX_"):
            continue
        piece = _world_bbox(obj)
        if piece:
            bb = piece if bb is None else _merge_bbox(bb, piece)
    if bb is None:
        raise RuntimeError("No visible mesh objects found for bounds.")
    return bb


def _palette_from_emissive() -> list[tuple[float, float, float]]:
    found: list[tuple[float, float, float]] = []
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for n in mat.node_tree.nodes:
            if n.type != "TEX_IMAGE" or not n.image or "Emissive" not in n.image.name:
                continue
            for other in mat.node_tree.nodes:
                if other.type == "VALTORGB":
                    for elem in other.color_ramp.elements:
                        rgb = tuple(elem.color[:3])
                        if max(rgb) > 0.15:
                            found.append(rgb)
    uniq: list[tuple[float, float, float]] = []
    seen = set()
    for rgb in list(found) + list(DEFAULT_PALETTE):
        if max(rgb) < 0.12:
            continue
        key = tuple(round(c, 2) for c in rgb)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(rgb)
    return _normalize_palette(uniq[:12] if len(uniq) >= 3 else list(TRON_LEGACY_PALETTE))


def _palette_for_lookdev(cfg: dict) -> list[tuple[float, float, float]]:
    if str(cfg.get("lookdev", "tron_legacy")).lower() == "mixer":
        return _normalize_palette(_palette_from_emissive())
    return list(TRON_LEGACY_PALETTE)


def _normalize_palette(
    colors: list[tuple[float, float, float]],
) -> list[tuple[float, float, float]]:
    """Pad/meter hues first; white and gray last so the grid does not read as all white."""
    saturated: list[tuple[float, float, float]] = []
    muted: list[tuple[float, float, float]] = []
    seen: set[tuple[float, float, float]] = set()
    for rgb in colors:
        key = tuple(round(c, 2) for c in rgb)
        if key in seen:
            continue
        seen.add(key)
        spread = max(rgb) - min(rgb)
        lum = sum(rgb) / 3.0
        if spread < 0.12 and lum > 0.82:
            muted.append(rgb)
        else:
            saturated.append(rgb)
    out = saturated + muted
    return out[:8] if out else list(DEFAULT_PALETTE)


def _ensure_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _clear_ix_objects(col: bpy.types.Collection) -> None:
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for obj in list(bpy.data.objects):
        if obj.name.startswith("IX_Tron") or obj.name.startswith("IX_Tron_L_"):
            bpy.data.objects.remove(obj, do_unlink=True)
    if GEO_GROUP in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[GEO_GROUP])
    if MAT_NAME in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[MAT_NAME])
    wire = bpy.data.materials.get("IX_Tron_Volume_Wire")
    if wire:
        bpy.data.materials.remove(wire)


def _iface_float(iface, name: str, default: float, min_v: float, max_v: float):
    sock = iface.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
    sock.default_value = default
    sock.min_value = min_v
    sock.max_value = max_v
    return sock


def _iface_int(iface, name: str, default: int, min_v: int, max_v: int):
    sock = iface.new_socket(name, in_out="INPUT", socket_type="NodeSocketInt")
    sock.default_value = default
    sock.min_value = min_v
    sock.max_value = max_v
    return sock


def _build_geo_group(cfg: dict, palette: list[tuple[float, float, float]]) -> bpy.types.GeometryNodeTree:
    ng = bpy.data.node_groups.new(GEO_GROUP, "GeometryNodeTree")
    iface = ng.interface
    iface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    iface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    _iface_int(iface, "Grid Level", int(cfg["grid_level"]), 2, 7)
    _iface_float(iface, "Edge Keep", float(cfg["edge_keep"]), 0.05, 0.95)
    _iface_float(iface, "Tube Radius", float(cfg["tube_radius_m"]), 0.0002, 0.008)
    _iface_int(iface, "Profile Segments", int(cfg["profile_segments"]), 4, 24)
    _iface_int(iface, "Seed", int(cfg["seed"]), 0, 9999)

    nodes = ng.nodes
    links = ng.links
    nodes.clear()

    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_in.location = (-1200, 0)
    n_out.location = (1200, 0)

    subdiv = nodes.new("GeometryNodeSubdivideMesh")
    subdiv.location = (-950, 0)
    links.new(n_in.outputs["Geometry"], subdiv.inputs["Mesh"])
    links.new(n_in.outputs["Grid Level"], subdiv.inputs["Level"])

    mesh_to_curve = nodes.new("GeometryNodeMeshToCurve")
    mesh_to_curve.location = (-700, 0)
    mesh_to_curve.mode = "EDGES"
    links.new(subdiv.outputs["Mesh"], mesh_to_curve.inputs["Mesh"])

    index = nodes.new("GeometryNodeInputIndex")
    index.location = (-700, -220)

    rand = nodes.new("FunctionNodeRandomValue")
    rand.location = (-500, -220)
    rand.data_type = "FLOAT"
    links.new(n_in.outputs["Seed"], rand.inputs["Seed"])
    links.new(index.outputs["Index"], rand.inputs["ID"])

    compare = nodes.new("FunctionNodeCompare")
    compare.location = (-300, -220)
    compare.data_type = "FLOAT"
    compare.operation = "GREATER_THAN"
    links.new(rand.outputs["Value"], compare.inputs["A"])
    links.new(n_in.outputs["Edge Keep"], compare.inputs["B"])

    delete = nodes.new("GeometryNodeDeleteGeometry")
    delete.location = (-450, 0)
    delete.domain = "CURVE"
    links.new(mesh_to_curve.outputs["Curve"], delete.inputs["Geometry"])
    links.new(compare.outputs["Result"], delete.inputs["Selection"])

    # Mesh-to-curve edges ignore point radius — tube size comes from the profile circle.
    resample = nodes.new("GeometryNodeResampleCurve")
    resample.location = (-200, 0)
    resample.keep_last_segment = True
    if hasattr(resample, "mode"):
        resample.mode = "LENGTH"
    resample.inputs["Length"].default_value = 0.004
    links.new(delete.outputs["Geometry"], resample.inputs["Curve"])

    # Stable random hue per tube segment (seed + point index), not sequential index 0 → white.
    idx_color = nodes.new("GeometryNodeInputIndex")
    idx_color.location = (0, -220)
    rand_color = nodes.new("FunctionNodeRandomValue")
    rand_color.location = (180, -220)
    rand_color.data_type = "FLOAT"
    rand_color.inputs["Min"].default_value = 0.0
    rand_color.inputs["Max"].default_value = 1.0
    links.new(n_in.outputs["Seed"], rand_color.inputs["Seed"])
    links.new(idx_color.outputs["Index"], rand_color.inputs["ID"])

    n_colors = max(len(palette), 1)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (400, -220)
    ramp.color_ramp.interpolation = "CONSTANT"
    while len(ramp.color_ramp.elements) < n_colors:
        ramp.color_ramp.elements.new(1.0)
    while len(ramp.color_ramp.elements) > n_colors:
        ramp.color_ramp.elements.remove(ramp.color_ramp.elements[-1])
    for i, rgb in enumerate(palette[:n_colors]):
        elem = ramp.color_ramp.elements[i]
        elem.position = i / max(n_colors - 1, 1)
        elem.color = (rgb[0], rgb[1], rgb[2], 1.0)
    # Bias random toward cyan-dominant stops (Legacy grid read).
    bias = nodes.new("ShaderNodeMath")
    bias.location = (290, -220)
    bias.operation = "POWER"
    bias.inputs[1].default_value = 1.65
    links.new(rand_color.outputs["Value"], bias.inputs[0])
    links.new(bias.outputs["Value"], ramp.inputs["Fac"])

    store_col = nodes.new("GeometryNodeStoreNamedAttribute")
    store_col.location = (200, 0)
    store_col.data_type = "FLOAT_COLOR"
    store_col.domain = "POINT"
    store_col.inputs["Name"].default_value = "Col"
    links.new(resample.outputs["Curve"], store_col.inputs["Geometry"])
    links.new(ramp.outputs["Color"], store_col.inputs["Value"])

    circle = nodes.new("GeometryNodeCurvePrimitiveCircle")
    circle.location = (400, -80)
    circle.inputs["Resolution"].default_value = int(cfg["profile_segments"])
    circle.inputs["Radius"].default_value = float(cfg["tube_radius_m"])
    links.new(n_in.outputs["Tube Radius"], circle.inputs["Radius"])

    curve_to_mesh = nodes.new("GeometryNodeCurveToMesh")
    curve_to_mesh.location = (650, 0)
    links.new(store_col.outputs["Geometry"], curve_to_mesh.inputs["Curve"])
    links.new(circle.outputs["Curve"], curve_to_mesh.inputs["Profile Curve"])

    set_mat = nodes.new("GeometryNodeSetMaterial")
    set_mat.location = (900, 0)
    set_mat.inputs["Material"].default_value = bpy.data.materials[MAT_NAME]
    links.new(curve_to_mesh.outputs["Mesh"], set_mat.inputs["Geometry"])

    shade = nodes.new("GeometryNodeSetShadeSmooth")
    shade.location = (1050, 0)
    shade.inputs["Shade Smooth"].default_value = True
    links.new(set_mat.outputs["Geometry"], shade.inputs["Geometry"])

    links.new(shade.outputs["Geometry"], n_out.inputs["Geometry"])
    return ng


def _build_emission_material(strength: float, *, tron_legacy: bool = True) -> bpy.types.Material:
    """Neon tubes: dark glass body + edge-weighted emission (Legacy), not flat white fill."""
    mat = bpy.data.materials.new(MAT_NAME)
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (780, 0)
    attr = nodes.new("ShaderNodeAttribute")
    attr.location = (-200, 80)
    attr.attribute_name = "Col"
    attr.attribute_type = "GEOMETRY"

    hue = nodes.new("ShaderNodeHueSaturation")
    hue.location = (20, 80)
    hue.inputs["Saturation"].default_value = 1.45 if tron_legacy else 1.1
    hue.inputs["Value"].default_value = 0.82 if tron_legacy else 1.0
    links.new(attr.outputs["Color"], hue.inputs["Color"])

    emit = nodes.new("ShaderNodeEmission")
    emit.location = (420, 120)
    emit.inputs["Strength"].default_value = strength
    links.new(hue.outputs["Color"], emit.inputs["Color"])

    if tron_legacy:
        dark = nodes.new("ShaderNodeBsdfPrincipled")
        dark.location = (420, -100)
        dark.inputs["Base Color"].default_value = (0.004, 0.006, 0.01, 1.0)
        dark.inputs["Roughness"].default_value = 0.25
        spec = dark.inputs.get("Specular IOR Level") or dark.inputs.get("Specular")
        if spec:
            spec.default_value = 0.45
        dark.inputs["Metallic"].default_value = 0.0

        layer = nodes.new("ShaderNodeLayerWeight")
        layer.location = (220, -20)
        layer.inputs["Blend"].default_value = 0.72

        mix = nodes.new("ShaderNodeMixShader")
        mix.location = (620, 0)
        links.new(layer.outputs["Fresnel"], mix.inputs["Fac"])
        links.new(dark.outputs["BSDF"], mix.inputs[1])
        links.new(emit.outputs["Emission"], mix.inputs[2])
        links.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        links.new(emit.outputs["Emission"], out.inputs["Surface"])

    return mat


def _box_mesh(bounds: dict, name: str) -> bpy.types.Mesh:
    sx = bounds["max"][0] - bounds["min"][0]
    sy = bounds["max"][1] - bounds["min"][1]
    sz = bounds["max"][2] - bounds["min"][2]
    cx = (bounds["min"][0] + bounds["max"][0]) / 2
    cy = (bounds["min"][1] + bounds["max"][1]) / 2
    cz = (bounds["min"][2] + bounds["max"][2]) / 2

    mesh = bpy.data.meshes.new(name)
    import bmesh

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * sx + cx
        v.co.y = v.co.y * sy + cy
        v.co.z = v.co.z * sz + cz
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def _volume_guide(bounds: dict, col: bpy.types.Collection) -> bpy.types.Object:
    mesh = _box_mesh(bounds, GUIDE_OBJ)
    obj = bpy.data.objects.new(GUIDE_OBJ, mesh)
    col.objects.link(obj)
    mat = bpy.data.materials.new("IX_Tron_Volume_Wire")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.2, 0.55, 1.0, 1.0)
        bsdf.inputs["Alpha"].default_value = 0.06
    mat.blend_method = "BLEND"
    obj.data.materials.append(mat)
    obj.display_type = "WIRE"
    obj.hide_render = True
    return obj


def _apply_view_grade(cfg: dict) -> None:
    scene = bpy.context.scene
    vs = scene.view_settings
    vs.view_transform = "Filmic"
    vs.look = "Medium High Contrast"
    vs.exposure = float(cfg.get("exposure", -1.15))
    vs.gamma = 1.0


def _enable_eevee_bloom(*, tron_legacy: bool = True) -> None:
    scene = bpy.context.scene
    if scene.render.engine != "BLENDER_EEVEE":
        scene.render.engine = "BLENDER_EEVEE"
    ee = scene.eevee
    if hasattr(ee, "use_bloom"):
        ee.use_bloom = True
    if hasattr(ee, "bloom_intensity"):
        ee.bloom_intensity = 0.018 if tron_legacy else 0.04
    if hasattr(ee, "bloom_threshold"):
        ee.bloom_threshold = 1.05 if tron_legacy else 0.85
    if hasattr(ee, "bloom_radius"):
        ee.bloom_radius = 6.5 if tron_legacy else 4.0


def _vol_center(vol: dict) -> Vector:
    return Vector(
        (
            (vol["min"][0] + vol["max"][0]) / 2,
            (vol["min"][1] + vol["max"][1]) / 2,
            (vol["min"][2] + vol["max"][2]) / 2,
        )
    )


def _look_at_light(light_obj: bpy.types.Object, position: Vector, target: Vector) -> None:
    light_obj.location = position
    direction = target - position
    if direction.length < 1e-6:
        return
    light_obj.rotation_euler = direction.normalized().to_track_quat("-Z", "Y").to_euler()


def _make_area_light(
    name: str,
    col: bpy.types.Collection,
    *,
    power: float,
    size: float,
    color: tuple[float, float, float],
) -> bpy.types.Object:
    data = bpy.data.lights.new(name, type="AREA")
    data.energy = power
    data.color = color
    data.size = size
    data.shape = "DISK"
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    return obj


def _setup_dark_world(*, tron_legacy: bool = True) -> None:
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    if tron_legacy:
        bg.inputs["Color"].default_value = (0.001, 0.003, 0.006, 1.0)
        bg.inputs["Strength"].default_value = 0.06
    else:
        bg.inputs["Color"].default_value = (0.008, 0.012, 0.022, 1.0)
        bg.inputs["Strength"].default_value = 0.35
    links.new(bg.outputs["Background"], out.inputs["Surface"])


def _setup_three_point_lights(vol: dict, col: bpy.types.Collection, cfg: dict) -> list[str]:
    cam = bpy.context.scene.camera or bpy.data.objects.get("Camera")
    target = _vol_center(vol)
    # Slightly above deck center so lights rake the controller + halo stack.
    deck_z = vol["min"][2] - 0.04
    target = Vector((target.x, target.y, (deck_z + vol["max"][2]) / 2))

    if cam:
        mw = cam.matrix_world
        forward = (mw.to_quaternion() @ Vector((0.0, 0.0, -1.0))).normalized()
        right = (mw.to_quaternion() @ Vector((1.0, 0.0, 0.0))).normalized()
        up = (mw.to_quaternion() @ Vector((0.0, 1.0, 0.0))).normalized()
    else:
        forward = Vector((0.0, 1.0, 0.0))
        right = Vector((1.0, 0.0, 0.0))
        up = Vector((0.0, 0.0, 1.0))

    key_pos = target + right * 0.42 + up * 0.38 + forward * 0.28
    rim_pos = target - forward * 0.72 + up * 0.32 + right * 0.12
    fill_pos = target + forward * 0.48 - up * 0.12 - right * 0.28

    legacy = str(cfg.get("lookdev", "tron_legacy")).lower() == "tron_legacy"
    key = _make_area_light(
        "IX_Tron_L_Key",
        col,
        power=float(cfg["key_power"]),
        size=0.28 if legacy else 0.22,
        color=(0.55, 0.72, 0.85) if legacy else (1.0, 0.96, 0.9),
    )
    rim = _make_area_light(
        "IX_Tron_L_Rim",
        col,
        power=float(cfg["rim_power"]),
        size=0.14 if legacy else 0.18,
        color=(0.35, 0.85, 1.0) if legacy else (0.75, 0.88, 1.0),
    )
    fill = _make_area_light(
        "IX_Tron_L_Fill",
        col,
        power=float(cfg["fill_power"]),
        size=0.4 if legacy else 0.35,
        color=(0.25, 0.45, 0.65) if legacy else (0.9, 0.95, 1.0),
    )
    _look_at_light(key, key_pos, target)
    _look_at_light(rim, rim_pos, target)
    _look_at_light(fill, fill_pos, target)
    return [key.name, rim.name, fill.name]


def _apply_modifier_defaults(mod: bpy.types.NodesModifier, cfg: dict) -> None:
    ng = mod.node_group
    if not ng:
        return
    mapping = {
        "Grid Level": int(cfg["grid_level"]),
        "Edge Keep": float(cfg["edge_keep"]),
        "Tube Radius": float(cfg["tube_radius_m"]),
        "Profile Segments": int(cfg["profile_segments"]),
        "Seed": int(cfg["seed"]),
    }
    for item in ng.interface.items_tree:
        if item.in_out != "INPUT" or item.name not in mapping:
            continue
        ident = item.identifier
        if ident:
            try:
                mod[ident] = mapping[item.name]
            except (TypeError, AttributeError):
                pass


def build_tron_halo(cfg: dict | None = None) -> dict:
    cfg = cfg or _parse_cfg()
    bb = _scene_mixer_bbox()
    mixer_h = bb["max"][2] - bb["min"][2]
    vol = {
        "min": [
            bb["min"][0] + cfg["xy_inset"],
            bb["min"][1] + cfg["xy_inset"],
            bb["max"][2] + cfg["gap_above_m"],
        ],
        "max": [
            bb["max"][0] - cfg["xy_inset"],
            bb["max"][1] - cfg["xy_inset"],
            bb["max"][2] + cfg["gap_above_m"] + mixer_h * cfg["height_multiplier"],
        ],
    }

    col = _ensure_collection(COLLECTION)
    _clear_ix_objects(col)

    legacy = str(cfg.get("lookdev", "tron_legacy")).lower() == "tron_legacy"
    palette = _palette_for_lookdev(cfg)
    _build_emission_material(float(cfg["emission_strength"]), tron_legacy=legacy)
    _build_geo_group(cfg, palette)

    mesh = _box_mesh(vol, FIELD_OBJ)
    field = bpy.data.objects.new(FIELD_OBJ, mesh)
    col.objects.link(field)
    field.data.materials.append(bpy.data.materials[MAT_NAME])

    mod = field.modifiers.new("TronEtch", "NODES")
    mod.node_group = bpy.data.node_groups[GEO_GROUP]
    _apply_modifier_defaults(mod, cfg)

    guide = _volume_guide(vol, col)
    _enable_eevee_bloom(tron_legacy=legacy)
    _setup_dark_world(tron_legacy=legacy)
    _apply_view_grade(cfg)
    lights = _setup_three_point_lights(vol, col, cfg)

    return {
        "collection": COLLECTION,
        "field_object": field.name,
        "volume_guide": guide.name,
        "mixer_bbox": bb,
        "halo_volume": vol,
        "mixer_height_m": mixer_h,
        "palette": [list(c) for c in palette],
        "node_group": GEO_GROUP,
        "lights": lights,
        "note": "Tube Radius ~0.001 m. Lights track scene Camera.",
    }


def setup_tron_lights(cfg: dict | None = None) -> dict:
    """Re-aim key / rim / fill from current camera without rebuilding the grid."""
    cfg = cfg or _parse_cfg()
    bb = _scene_mixer_bbox()
    mixer_h = bb["max"][2] - bb["min"][2]
    vol = {
        "min": [
            bb["min"][0] + cfg["xy_inset"],
            bb["min"][1] + cfg["xy_inset"],
            bb["max"][2] + cfg["gap_above_m"],
        ],
        "max": [
            bb["max"][0] - cfg["xy_inset"],
            bb["max"][1] - cfg["xy_inset"],
            bb["max"][2] + cfg["gap_above_m"] + mixer_h * cfg["height_multiplier"],
        ],
    }
    col = _ensure_collection(COLLECTION)
    for obj in list(bpy.data.objects):
        if obj.name.startswith("IX_Tron_L_"):
            bpy.data.objects.remove(obj, do_unlink=True)
    legacy = str(cfg.get("lookdev", "tron_legacy")).lower() == "tron_legacy"
    _setup_dark_world(tron_legacy=legacy)
    _apply_view_grade(cfg)
    _enable_eevee_bloom(tron_legacy=legacy)
    mat = bpy.data.materials.get(MAT_NAME)
    if mat:
        bpy.data.materials.remove(mat)
    _build_emission_material(float(cfg["emission_strength"]), tron_legacy=legacy)
    if field := bpy.data.objects.get(FIELD_OBJ):
        if field.data.materials:
            field.data.materials[0] = bpy.data.materials[MAT_NAME]
        else:
            field.data.materials.append(bpy.data.materials[MAT_NAME])
    return {"lights": _setup_three_point_lights(vol, col, cfg)}


def apply_tron_lookdev(cfg: dict | None = None) -> dict:
    """World, grade, bloom, material, and lights — no grid rebuild."""
    cfg = cfg or _parse_cfg()
    return setup_tron_lights(cfg)


if __name__ == "__main__":
    print("IX Tron halo:", build_tron_halo())
