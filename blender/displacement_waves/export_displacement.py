"""
Domain-warped sine stripe field (Blender 5.x) — op-art / marble waves.

  blender -b --python export_displacement.py -- --render --res 2048
"""

from __future__ import annotations

import os
import sys
from typing import Any

import bpy

DEFAULTS = {
    "stripe_frequency": 26.0,
    "warp_strength": 0.62,
    "noise_scale": 1.35,
    "warp_detail_mix": 0.16,
    "noise_detail": 2.5,
    "noise_detail_fine": 4.0,
    "noise_scale_fine": 4.5,
    "stripe_angle": 0.68,
    "coord_scale": 1.0,
    "band_softness": 0.04,
    "time_scale": 0.0,
    "animate": False,
    "preview_displace": 0.06,
    "resolution": 2048,
    "frame": 1,
    "render": False,
    "output_path": "",
    "save_blend": "",
    "collection_name": "Stage_DisplacementWaves",
}


class NodeLayout:
    """Main flow left → right; branches stack vertically in one column."""

    def __init__(
        self,
        origin: tuple[float, float] = (-720.0, 280.0),
        step_x: float = 220.0,
        step_y: float = 150.0,
    ):
        self.ox, self.oy = origin
        self.step_x = step_x
        self.step_y = step_y
        self.x = 0
        self._sections: list[tuple[str, list[bpy.types.Node]]] = []
        self._title = ""
        self._members: list[bpy.types.Node] = []
        self._framed = False

    def section(self, title: str, *, gap: int = 1) -> None:
        self._flush()
        if self._sections and gap:
            self.x += gap
        self._title = title
        self._members = []

    def _track(self, node: bpy.types.Node) -> None:
        if self._framed:
            return
        self._members.append(node)

    def _flush(self) -> None:
        if self._title and self._members:
            self._sections.append((self._title, list(self._members)))

    def place(self, node: bpy.types.Node, label: str | None = None) -> bpy.types.Node:
        if label:
            node.label = label
        node.location = (self.ox + self.x * self.step_x, self.oy)
        self._track(node)
        self.x += 1
        return node

    def place_in_column(self, node: bpy.types.Node, row: int, label: str | None = None) -> bpy.types.Node:
        """Stack nodes vertically without advancing the main column index."""
        if label:
            node.label = label
        node.location = (self.ox + self.x * self.step_x, self.oy - row * self.step_y)
        self._track(node)
        return node

    def advance_column(self, count: int = 1) -> None:
        self.x += count

    def attach_frames(self, tree: bpy.types.NodeTree, *, pad: float = 36.0) -> None:
        self._flush()
        self._framed = True
        for title, members in self._sections:
            if not members:
                continue
            xs = [n.location.x for n in members]
            ys = [n.location.y for n in members]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            frame = tree.nodes.new("NodeFrame")
            frame.label = title
            frame.use_custom_color = True
            frame.color = (0.12, 0.14, 0.17)
            frame.location = (min_x - pad, max_y + pad * 0.5)
            frame.width = max(max_x - min_x + pad * 2 + 200, 280)
            frame.height = max(max_y - min_y + pad * 2 + 100, 180)
            for n in members:
                abs_x, abs_y = n.location.x, n.location.y
                n.parent = frame
                n.location = (abs_x - frame.location.x, abs_y - frame.location.y)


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
        if key == "--warp" and i + 1 < len(argv):
            out["warp_strength"] = float(argv[i + 1])
            i += 2
            continue
        if key == "--freq" and i + 1 < len(argv):
            out["stripe_frequency"] = float(argv[i + 1])
            i += 2
            continue
        i += 1
    return out


def _time_seconds(cfg: dict) -> float:
    fps = bpy.context.scene.render.fps
    return float(cfg["frame"]) / fps * float(cfg["time_scale"])


def _socket_or_value(
    tree: bpy.types.NodeTree,
    layout: NodeLayout,
    socket: bpy.types.NodeSocket | None,
    value: float,
    label: str,
) -> bpy.types.NodeSocket:
    if socket is not None:
        return socket
    node = layout.place(tree.nodes.new("ShaderNodeValue"), label)
    node.outputs[0].default_value = value
    return node.outputs[0]


def _noise_layer(
    tree: bpy.types.NodeTree,
    layout: NodeLayout,
    vector_socket: bpy.types.NodeSocket,
    time_socket: bpy.types.NodeSocket,
    cfg: dict,
    *,
    scale: float,
    detail: float,
    label: str,
) -> bpy.types.NodeSocket:
    nodes, links = tree.nodes, tree.links
    noise = layout.place(tree.nodes.new("ShaderNodeTexNoise"), label)
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = 0.32
    links.new(vector_socket, noise.inputs["Vector"])
    if cfg.get("animate") and float(cfg["time_scale"]) != 0.0:
        noise.noise_dimensions = "4D"
        links.new(time_socket, noise.inputs["W"])
    else:
        noise.noise_dimensions = "3D"
    return noise.outputs["Color"]


def _build_wave_network(
    tree: bpy.types.NodeTree,
    coord_socket: bpy.types.NodeSocket,
    time_socket: bpy.types.NodeSocket,
    cfg: dict,
    layout: NodeLayout,
    inputs: dict[str, bpy.types.NodeSocket | None] | None = None,
) -> bpy.types.NodeSocket:
    """Return B/W pattern socket (float 0/1)."""
    nodes, links = tree.nodes, tree.links
    inputs = inputs or {}

    layout.section("Coordinates", gap=0)
    sep = layout.place(nodes.new("ShaderNodeSeparateXYZ"), "Separate XYZ")
    links.new(coord_socket, sep.inputs["Vector"])

    mults: list[bpy.types.Node] = []
    for axis, idx in zip(("X", "Y", "Z"), range(3)):
        m = layout.place_in_column(nodes.new("ShaderNodeMath"), idx, f"Scale {axis}")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = float(cfg["coord_scale"])
        links.new(sep.outputs[idx], m.inputs[0])
        mults.append(m)
    layout.advance_column()
    scaled = layout.place(nodes.new("ShaderNodeCombineXYZ"), "Scaled XYZ")
    for m, axis in zip(mults, ("X", "Y", "Z")):
        links.new(m.outputs[0], scaled.inputs[axis])

    layout.section("Domain warp")
    col_warp = layout.x
    warp_lo = _noise_layer(
        tree,
        layout,
        scaled.outputs["Vector"],
        time_socket,
        cfg,
        scale=float(cfg["noise_scale"]),
        detail=float(cfg["noise_detail"]),
        label="Warp (smooth)",
    )
    # Detail warp sits under smooth warp in the same column.
    layout.x = col_warp
    noise_hi = layout.place_in_column(nodes.new("ShaderNodeTexNoise"), 1, "Warp (detail)")
    noise_hi.inputs["Scale"].default_value = float(cfg["noise_scale_fine"])
    noise_hi.inputs["Detail"].default_value = float(cfg["noise_detail_fine"])
    noise_hi.inputs["Roughness"].default_value = 0.32
    links.new(scaled.outputs["Vector"], noise_hi.inputs["Vector"])
    if cfg.get("animate") and float(cfg["time_scale"]) != 0.0:
        noise_hi.noise_dimensions = "4D"
        links.new(time_socket, noise_hi.inputs["W"])
    else:
        noise_hi.noise_dimensions = "3D"
    warp_hi = noise_hi.outputs["Color"]
    layout.advance_column()

    mix_w = layout.place(nodes.new("ShaderNodeMix"), "Warp mix")
    mix_w.data_type = "RGBA"
    mix_w.blend_type = "MIX"
    mix_w.inputs["Factor"].default_value = float(cfg["warp_detail_mix"])
    mix_w.inputs["A"].default_value = (0, 0, 0, 1)
    mix_w.inputs["B"].default_value = (0, 0, 0, 1)
    links.new(warp_lo, mix_w.inputs["A"])
    links.new(warp_hi, mix_w.inputs["B"])

    nvec = layout.place(nodes.new("ShaderNodeSeparateXYZ"), "Warp vector")
    links.new(mix_w.outputs["Result"], nvec.inputs["Vector"])

    warp_amt = _socket_or_value(
        tree, layout, inputs.get("warp"), float(cfg["warp_strength"]), "Warp strength"
    )

    col_off = layout.x
    ox = layout.place_in_column(nodes.new("ShaderNodeMath"), 0, "Offset X")
    ox.operation = "MULTIPLY"
    links.new(nvec.outputs["X"], ox.inputs[0])
    links.new(warp_amt, ox.inputs[1])
    oy = layout.place_in_column(nodes.new("ShaderNodeMath"), 1, "Offset Y")
    oy.operation = "MULTIPLY"
    links.new(nvec.outputs["Y"], oy.inputs[0])
    links.new(warp_amt, oy.inputs[1])
    layout.advance_column()

    wx = layout.place(nodes.new("ShaderNodeMath"), "Warped X")
    wx.operation = "ADD"
    links.new(sep.outputs["X"], wx.inputs[0])
    links.new(ox.outputs[0], wx.inputs[1])
    wy = layout.place(nodes.new("ShaderNodeMath"), "Warped Y")
    wy.operation = "ADD"
    links.new(sep.outputs["Y"], wy.inputs[0])
    links.new(oy.outputs[0], wy.inputs[1])

    layout.section("Stripe phase")
    ang = _socket_or_value(tree, layout, inputs.get("angle"), float(cfg["stripe_angle"]), "Stripe angle")
    inv_ang = layout.place(nodes.new("ShaderNodeMath"), "1 - angle")
    inv_ang.operation = "SUBTRACT"
    inv_ang.inputs[0].default_value = 1.0
    links.new(ang, inv_ang.inputs[1])

    col_mix = layout.x
    ux = layout.place_in_column(nodes.new("ShaderNodeMath"), 0, "Mix X")
    ux.operation = "MULTIPLY"
    links.new(wx.outputs[0], ux.inputs[0])
    links.new(ang, ux.inputs[1])
    uy = layout.place_in_column(nodes.new("ShaderNodeMath"), 1, "Mix Y")
    uy.operation = "MULTIPLY"
    links.new(wy.outputs[0], uy.inputs[0])
    links.new(inv_ang.outputs[0], uy.inputs[1])
    layout.advance_column()

    u = layout.place(nodes.new("ShaderNodeMath"), "Phase in")
    u.operation = "ADD"
    links.new(ux.outputs[0], u.inputs[0])
    links.new(uy.outputs[0], u.inputs[1])

    freq = _socket_or_value(tree, layout, inputs.get("freq"), float(cfg["stripe_frequency"]), "Frequency")
    phase = layout.place(nodes.new("ShaderNodeMath"), "Phase")
    phase.operation = "MULTIPLY"
    links.new(u.outputs[0], phase.inputs[0])
    links.new(freq, phase.inputs[1])

    sine = layout.place(nodes.new("ShaderNodeMath"), "Sine")
    sine.operation = "SINE"
    links.new(phase.outputs[0], sine.inputs[0])

    layout.section("Threshold")
    soft = float(cfg["band_softness"])
    pattern = sine.outputs[0]
    if soft > 0.0:
        band = layout.place(nodes.new("ShaderNodeMapRange"), "Soft band")
        links.new(sine.outputs[0], band.inputs[0])
        band.inputs[1].default_value = -soft
        band.inputs[2].default_value = soft
        band.inputs[3].default_value = 0.0
        band.inputs[4].default_value = 1.0
        band.clamp = True
        pattern = band.outputs[0]

    if tree.type == "GEOMETRY":
        cmp_n = layout.place(nodes.new("FunctionNodeCompare"), "B/W")
        cmp_n.data_type = "FLOAT"
        cmp_n.operation = "GREATER_THAN"
        cmp_n.inputs["B"].default_value = 0.5 if soft > 0 else 0.0
        links.new(pattern, cmp_n.inputs["A"])
        return cmp_n.outputs["Result"]

    cmp_n = layout.place(nodes.new("ShaderNodeMath"), "B/W")
    cmp_n.operation = "GREATER_THAN"
    cmp_n.inputs[1].default_value = 0.5 if soft > 0 else 0.0
    links.new(pattern, cmp_n.inputs[0])
    return cmp_n.outputs[0]


def _apply_geo_defaults(ng: bpy.types.GeometryNodeTree, cfg: dict) -> None:
    mapping = {
        "Stripe Frequency": float(cfg["stripe_frequency"]),
        "Warp Strength": float(cfg["warp_strength"]),
        "Noise Scale": float(cfg["noise_scale"]),
        "Stripe Angle": float(cfg["stripe_angle"]),
        "Preview Displace": float(cfg["preview_displace"]),
    }
    for item in ng.interface.items_tree:
        if item.in_out == "INPUT" and item.name in mapping:
            item.default_value = mapping[item.name]


def _build_geometry_group(cfg: dict) -> bpy.types.GeometryNodeTree:
    name = "Stage_WaveDisplacement_Geo"
    old = bpy.data.node_groups.get(name)
    if old:
        bpy.data.node_groups.remove(old)

    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    iface = ng.interface
    iface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    iface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for label, stype in (
        ("Stripe Frequency", "NodeSocketFloat"),
        ("Warp Strength", "NodeSocketFloat"),
        ("Noise Scale", "NodeSocketFloat"),
        ("Stripe Angle", "NodeSocketFloat"),
        ("Preview Displace", "NodeSocketFloat"),
    ):
        iface.new_socket(label, in_out="INPUT", socket_type=stype)

    nodes, links = ng.nodes, ng.links
    nodes.clear()
    layout = NodeLayout(origin=(-900.0, 400.0))

    layout.section("Group I/O", gap=0)
    n_in = layout.place(nodes.new("NodeGroupInput"), "Inputs")
    pos = layout.place(nodes.new("GeometryNodeInputPosition"), "Position")
    tval = layout.place(nodes.new("ShaderNodeValue"), "Time")
    tval.outputs[0].default_value = _time_seconds(cfg)

    bw = _build_wave_network(
        ng,
        pos.outputs["Position"],
        tval.outputs[0],
        cfg,
        layout,
        inputs={
            "freq": n_in.outputs["Stripe Frequency"],
            "warp": n_in.outputs["Warp Strength"],
            "angle": n_in.outputs["Stripe Angle"],
        },
    )

    layout.section("Mesh preview", gap=1)
    centered = layout.place(nodes.new("ShaderNodeMath"), "Center")
    centered.operation = "SUBTRACT"
    centered.inputs[1].default_value = 0.5
    links.new(bw, centered.inputs[0])

    disp = layout.place(nodes.new("ShaderNodeMath"), "Displace")
    disp.operation = "MULTIPLY"
    links.new(centered.outputs[0], disp.inputs[0])
    links.new(n_in.outputs["Preview Displace"], disp.inputs[1])

    normal = layout.place(nodes.new("GeometryNodeInputNormal"), "Normal")
    off = layout.place(nodes.new("ShaderNodeVectorMath"), "Offset")
    off.operation = "SCALE"
    links.new(normal.outputs["Normal"], off.inputs["Vector"])
    links.new(disp.outputs[0], off.inputs["Scale"])

    set_pos = layout.place(nodes.new("GeometryNodeSetPosition"), "Set Position")
    links.new(n_in.outputs["Geometry"], set_pos.inputs["Geometry"])
    links.new(off.outputs["Vector"], set_pos.inputs["Offset"])

    layout.section("Output", gap=0)
    n_out = layout.place(nodes.new("NodeGroupOutput"), "Outputs")
    links.new(set_pos.outputs["Geometry"], n_out.inputs["Geometry"])
    layout.attach_frames(ng)

    _apply_geo_defaults(ng, cfg)
    return ng


def _build_material(cfg: dict) -> bpy.types.Material:
    name = "Stage_WaveDisplacement_Mat"
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()

    layout = NodeLayout(origin=(-480.0, 260.0), step_x=200.0)

    layout.section("Input", gap=0)
    tex = layout.place(nodes.new("ShaderNodeTexCoord"), "Coords")
    tval = layout.place_in_column(nodes.new("ShaderNodeValue"), 1, "Time")
    tval.outputs[0].default_value = _time_seconds(cfg)
    layout.advance_column()

    bw = _build_wave_network(mat.node_tree, tex.outputs["Object"], tval.outputs[0], cfg, layout)

    layout.section("Output", gap=1)
    emit = layout.place(nodes.new("ShaderNodeEmission"), "Emission")
    emit.inputs["Strength"].default_value = 1.0
    out = layout.place(nodes.new("ShaderNodeOutputMaterial"), "Output")
    links.new(bw, emit.inputs["Color"])
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    layout.attach_frames(mat.node_tree)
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
        if obj.name.startswith("Stage_Wave_"):
            bpy.data.objects.remove(obj, do_unlink=True)

    _build_geometry_group(cfg)
    mat = _build_material(cfg)

    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
    plane = bpy.context.active_object
    plane.name = "Stage_Wave_Plane"
    for c in list(plane.users_collection):
        c.objects.unlink(plane)
    col.objects.link(plane)

    mod = plane.modifiers.new("Stage_WaveDisplacement", "NODES")
    mod.node_group = bpy.data.node_groups["Stage_WaveDisplacement_Geo"]
    mod.show_viewport = True
    mod.show_render = False

    plane.data.materials.append(mat)

    cam_data = bpy.data.cameras.new("Stage_Wave_Camera")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.05
    cam = bpy.data.objects.new("Stage_Wave_Camera", cam_data)
    col.objects.link(cam)
    cam.location = (0.0, 0.0, 5.0)

    scene = bpy.context.scene
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Stage_Wave_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0, 0, 0, 1)

    res = int(cfg["resolution"])
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.frame_set(int(cfg["frame"]))
    _configure_linear_render(scene)

    return {"plane": plane.name, "camera": cam.name}


def main() -> dict:
    cfg = _parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    info = _setup_scene(cfg)
    result: dict[str, Any] = {"ok": True, "config": cfg, "objects": info}

    if cfg.get("save_blend"):
        os.makedirs(os.path.dirname(cfg["save_blend"]) or ".", exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=cfg["save_blend"])

    if cfg.get("render"):
        out = cfg.get("output_path") or os.path.expanduser(
            f"~/local_tools/stage/displacement_waves/wave_disp_{cfg['frame']:04d}.png"
        )
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        bpy.context.scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        result["render_path"] = out

    return result


if __name__ == "__main__":
    __result__ = main()
elif "args" in globals():
    __result__ = main()
