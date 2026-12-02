"""
Procedural Voronoi-style displacement map (Blender 5.x).

Domain-warped 4D Voronoi (Distance to Edge) → grayscale height field for
Photoshop Displace / smart-object tests. Geometry Nodes optional mesh preview.

  blender -b --python export_displacement.py -- --render --res 2048 --frame 1

MCP (bridge): script_path under ixamal/stage + Approved Script Roots in add-on prefs.
"""

from __future__ import annotations

import os
import sys

import bpy

DEFAULTS = {
    "voronoi_scale": 10.0,
    "coord_scale": 1.25,
    "warp_strength": 0.0,
    "noise_scale": 2.2,
    "time_scale": 0.0,
    "animate": False,
    "edge_contrast": 2.2,
    "distance_max": 0.14,
    "invert": False,
    "hard_cells": False,
    "preview_displace": 0.12,
    "resolution": 2048,
    "frame": 1,
    "render": False,
    "output_path": "",
    "save_blend": "",
    "collection_name": "Stage_DisplacementVoronoi",
}


def _parse_args() -> dict:
    out = dict(DEFAULTS)
    raw = sys.argv
    argv = raw[raw.index("--") + 1 :] if "--" in raw else []
    mcp_args = globals().get("args")
    if isinstance(mcp_args, dict):
        out.update({k: v for k, v in mcp_args.items() if v is not None})
    i = 0
    while i < len(argv):
        key = argv[i]
        if key == "--render":
            out["render"] = True
            i += 1
            continue
        if key in ("--res", "--resolution") and i + 1 < len(argv):
            out["resolution"] = int(argv[i + 1])
            i += 2
            continue
        if key == "--frame" and i + 1 < len(argv):
            out["frame"] = int(argv[i + 1])
            i += 2
            continue
        if key == "--output" and i + 1 < len(argv):
            out["output_path"] = argv[i + 1]
            i += 2
            continue
        if key == "--save-blend" and i + 1 < len(argv):
            out["save_blend"] = argv[i + 1]
            i += 2
            continue
        if key == "--hard-cells":
            out["hard_cells"] = True
            i += 1
            continue
        if key == "--warp" and i + 1 < len(argv):
            out["warp_strength"] = float(argv[i + 1])
            i += 2
            continue
        i += 1
    return out


def _warp_coords(
    tree: bpy.types.NodeTree,
    coord_socket: bpy.types.NodeSocket,
    time_socket: bpy.types.NodeSocket,
    *,
    coord_scale: float,
    noise_scale: float,
    warp_strength: float,
) -> bpy.types.NodeSocket:
    nodes, links = tree.nodes, tree.links
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord_socket, sep.inputs["Vector"])

    scaled = nodes.new("ShaderNodeCombineXYZ")
    for axis, idx in zip(("X", "Y", "Z"), range(3)):
        mul = nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = coord_scale
        links.new(sep.outputs[idx], mul.inputs[0])
        links.new(mul.outputs[0], scaled.inputs[axis])

    noise = nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.5
    links.new(scaled.outputs["Vector"], noise.inputs["Vector"])
    links.new(time_socket, noise.inputs["W"])

    nsep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(noise.outputs["Color"], nsep.inputs["Vector"])

    wx = nodes.new("ShaderNodeMath")
    wx.operation = "MULTIPLY"
    wx.inputs[1].default_value = warp_strength
    links.new(nsep.outputs["X"], wx.inputs[0])
    wy = nodes.new("ShaderNodeMath")
    wy.operation = "MULTIPLY"
    wy.inputs[1].default_value = warp_strength
    links.new(nsep.outputs["Y"], wy.inputs[0])

    ax = nodes.new("ShaderNodeMath")
    ax.operation = "ADD"
    links.new(sep.outputs["X"], ax.inputs[0])
    links.new(wx.outputs[0], ax.inputs[1])
    ay = nodes.new("ShaderNodeMath")
    ay.operation = "ADD"
    links.new(sep.outputs["Y"], ay.inputs[0])
    links.new(wy.outputs[0], ay.inputs[1])

    warped = nodes.new("ShaderNodeCombineXYZ")
    links.new(ax.outputs[0], warped.inputs["X"])
    links.new(ay.outputs[0], warped.inputs["Y"])
    links.new(sep.outputs["Z"], warped.inputs["Z"])
    return warped.outputs["Vector"]


def _voronoi_height(
    tree: bpy.types.NodeTree,
    coord_socket: bpy.types.NodeSocket,
    time_socket: bpy.types.NodeSocket,
    cfg: dict,
) -> bpy.types.NodeSocket:
    """Grayscale height 0–1 for displacement (before optional hard threshold)."""
    nodes, links = tree.nodes, tree.links
    warped = _warp_coords(
        tree,
        coord_socket,
        time_socket,
        coord_scale=float(cfg["coord_scale"]),
        noise_scale=float(cfg["noise_scale"]),
        warp_strength=float(cfg["warp_strength"]),
    )

    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.voronoi_dimensions = "4D"
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = float(cfg["voronoi_scale"])
    links.new(warped, vor.inputs["Vector"])
    links.new(time_socket, vor.inputs["W"])

    mapr = nodes.new("ShaderNodeMapRange")
    links.new(vor.outputs["Distance"], mapr.inputs[0])
    mapr.inputs[1].default_value = 0.0
    mapr.inputs[2].default_value = float(cfg["distance_max"])
    mapr.inputs[3].default_value = 0.0
    mapr.inputs[4].default_value = 1.0
    mapr.clamp = True

    height = mapr.outputs[0]
    if cfg.get("invert"):
        inv = nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        links.new(height, inv.inputs[1])
        height = inv.outputs[0]

    if cfg.get("hard_cells"):
        if tree.type == "GEOMETRY":
            cmp_node = nodes.new("FunctionNodeCompare")
            cmp_node.data_type = "FLOAT"
            cmp_node.operation = "GREATER_THAN"
            cmp_node.inputs["B"].default_value = 0.52
            links.new(height, cmp_node.inputs["A"])
            return cmp_node.outputs["Result"]
        hard = nodes.new("ShaderNodeMath")
        hard.operation = "GREATER_THAN"
        hard.inputs[1].default_value = 0.52
        links.new(height, hard.inputs[0])
        return hard.outputs[0]

    return height


def _driver_time_seconds(time_node: bpy.types.ShaderNodeValue, time_scale: float) -> None:
    fps = bpy.context.scene.render.fps
    fcurve = time_node.outputs[0].driver_add("default_value")
    driver = fcurve.driver
    driver.type = "SCRIPTED"
    driver.expression = f"frame / {fps} * {time_scale}"


def _apply_geo_defaults(ng: bpy.types.GeometryNodeTree, cfg: dict) -> None:
    mapping = {
        "Voronoi Scale": float(cfg["voronoi_scale"]),
        "Warp Strength": float(cfg["warp_strength"]),
        "Preview Displace": float(cfg["preview_displace"]),
    }
    for item in ng.interface.items_tree:
        if item.in_out == "INPUT" and item.name in mapping:
            item.default_value = mapping[item.name]


def _build_geometry_group(cfg: dict) -> bpy.types.GeometryNodeTree:
    name = "Stage_VoronoiDisplacement_Geo"
    old = bpy.data.node_groups.get(name)
    if old:
        bpy.data.node_groups.remove(old)

    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    iface = ng.interface
    iface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    iface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    iface.new_socket("Voronoi Scale", in_out="INPUT", socket_type="NodeSocketFloat")
    iface.new_socket("Warp Strength", in_out="INPUT", socket_type="NodeSocketFloat")
    iface.new_socket("Preview Displace", in_out="INPUT", socket_type="NodeSocketFloat")

    nodes, links = ng.nodes, ng.links
    nodes.clear()
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    pos = nodes.new("GeometryNodeInputPosition")
    scene_time = nodes.new("GeometryNodeInputSceneTime")
    t_mul = nodes.new("ShaderNodeMath")
    t_mul.operation = "MULTIPLY"
    t_mul.inputs[1].default_value = float(cfg["time_scale"])
    links.new(scene_time.outputs["Seconds"], t_mul.inputs[0])

    height = _voronoi_height(ng, pos.outputs["Position"], t_mul.outputs[0], cfg)
    # Geo tree returns float height; center for bidirectional preview displacement.
    centered = nodes.new("ShaderNodeMath")
    centered.operation = "SUBTRACT"
    centered.inputs[1].default_value = 0.5
    links.new(height, centered.inputs[0])

    disp = nodes.new("ShaderNodeMath")
    disp.operation = "MULTIPLY"
    links.new(centered.outputs[0], disp.inputs[0])
    links.new(n_in.outputs["Preview Displace"], disp.inputs[1])

    normal = nodes.new("GeometryNodeInputNormal")
    off = nodes.new("ShaderNodeVectorMath")
    off.operation = "SCALE"
    links.new(normal.outputs["Normal"], off.inputs["Vector"])
    links.new(disp.outputs[0], off.inputs["Scale"])

    set_pos = nodes.new("GeometryNodeSetPosition")
    links.new(n_in.outputs["Geometry"], set_pos.inputs["Geometry"])
    links.new(off.outputs["Vector"], set_pos.inputs["Offset"])
    links.new(set_pos.outputs["Geometry"], n_out.inputs["Geometry"])

    _apply_geo_defaults(ng, cfg)
    return ng


def _build_material(cfg: dict) -> bpy.types.Material:
    name = "Stage_VoronoiDisplacement_Mat"
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    tex = nodes.new("ShaderNodeTexCoord")
    time_val = nodes.new("ShaderNodeValue")
    time_val.label = "TimeSeconds"

    coord = tex.outputs["Object"]
    if float(cfg["warp_strength"]) > 0.0:
        coord = _warp_coords(
            mat.node_tree,
            tex.outputs["Object"],
            time_val.outputs[0],
            coord_scale=float(cfg["coord_scale"]),
            noise_scale=float(cfg["noise_scale"]),
            warp_strength=float(cfg["warp_strength"]),
        )

    vor = nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = float(cfg["voronoi_scale"])
    links.new(coord, vor.inputs["Vector"])
    if cfg.get("animate") and float(cfg["time_scale"]) != 0.0:
        vor.voronoi_dimensions = "4D"
        links.new(time_val.outputs[0], vor.inputs["W"])
    else:
        vor.voronoi_dimensions = "3D"

    mapr = nodes.new("ShaderNodeMapRange")
    links.new(vor.outputs["Distance"], mapr.inputs[0])
    mapr.inputs[1].default_value = 0.0
    mapr.inputs[2].default_value = float(cfg["distance_max"])
    mapr.inputs[3].default_value = 0.0
    mapr.inputs[4].default_value = 1.0
    mapr.clamp = True

    links.new(mapr.outputs[0], emit.inputs["Color"])
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    mat["_stage_time_node"] = time_val.name
    return mat


def _configure_linear_render(scene: bpy.types.Scene) -> None:
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "BW"
    scene.render.image_settings.compression = 15


def _setup_scene(cfg: dict) -> dict:
    col_name = cfg["collection_name"]
    col = bpy.data.collections.get(col_name)
    if col:
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
    else:
        col = bpy.data.collections.new(col_name)
        bpy.context.scene.collection.children.link(col)

    for obj in list(bpy.data.objects):
        if obj.name.startswith("Stage_Disp_"):
            bpy.data.objects.remove(obj, do_unlink=True)

    _build_geometry_group(cfg)
    mat = _build_material(cfg)
    time_node = mat.node_tree.nodes.get(mat.get("_stage_time_node", "TimeSeconds"))
    if time_node:
        time_node.outputs[0].default_value = (
            float(cfg["frame"]) / float(bpy.context.scene.render.fps) * float(cfg["time_scale"])
        )
        if cfg.get("animate") and not bpy.app.background:
            _driver_time_seconds(time_node, float(cfg["time_scale"]))

    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
    plane = bpy.context.active_object
    plane.name = "Stage_Disp_Plane"
    for c in list(plane.users_collection):
        c.objects.unlink(plane)
    col.objects.link(plane)

    # Mesh preview (optional in UI): subdivide then enable the GN modifier.
    mod = plane.modifiers.new("Stage_VoronoiDisplacement", "NODES")
    mod.node_group = bpy.data.node_groups["Stage_VoronoiDisplacement_Geo"]
    mod.show_viewport = True
    mod.show_render = False

    plane.data.materials.append(mat)

    cam_data = bpy.data.cameras.new("Stage_Disp_Camera")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.05
    cam = bpy.data.objects.new("Stage_Disp_Camera", cam_data)
    col.objects.link(cam)
    cam.location = (0.0, 0.0, 5.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)

    scene = bpy.context.scene
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.film_transparent = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Stage_Disp_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0, 0, 0, 1)

    res = int(cfg["resolution"])
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.frame_set(int(cfg["frame"]))
    _configure_linear_render(scene)

    return {"plane": plane.name, "camera": cam.name}


def _default_output(cfg: dict) -> str:
    base = os.path.expanduser("~/local_tools/stage/displacement_voronoi")
    return os.path.join(base, f"voronoi_disp_{cfg['frame']:04d}.png")


def main() -> dict:
    cfg = _parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    info = _setup_scene(cfg)
    result = {"ok": True, "config": cfg, "objects": info}

    if cfg.get("save_blend"):
        os.makedirs(os.path.dirname(cfg["save_blend"]) or ".", exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=cfg["save_blend"])

    if cfg.get("render"):
        out = cfg.get("output_path") or _default_output(cfg)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        bpy.context.scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        result["render_path"] = out

    return result


if __name__ == "__main__":
    __result__ = main()
elif "args" in globals():
    __result__ = main()
