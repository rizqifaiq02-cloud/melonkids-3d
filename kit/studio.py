"""studio.py: MelonKids-3D Blender EEVEE procedural 3D nursery-rhyme & kids studio engine.
Compatible with Blender 4.0, 4.2, 4.5, and 5.x. Always run headless through kit/render.py.

story/scene.py starts with:
    from studio import *
"""
import json
import math
import os
import random
import zlib
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

STORY = os.environ["STUDIO_STORY"]
KIT = os.path.dirname(os.path.abspath(__file__))
FPS = 30
PREVIEW = os.environ.get("STUDIO_PREVIEW") == "1"

_MATS = {}
_CHARS = []
_ANIMALS = []
_SHOTS = []


# ------------------------------------------------------------------ core math & compatibility helpers

def fr(t):
    """Seconds -> 1-based Blender frame index (frame 1 = 0.0 s)."""
    return max(1, int(round(float(t) * FPS)) + 1)


def V(*a):
    if len(a) == 1:
        x = a[0]
        return Vector((float(x[0]), float(x[1]), float(x[2])))
    return Vector((float(a[0]), float(a[1]), float(a[2])))


def lerp(a, b, s):
    s = max(0.0, min(1.0, float(s)))
    if isinstance(a, (int, float)):
        return a + (b - a) * s
    return V(a).lerp(V(b), s)


def ease(s, kind="inout"):
    s = max(0.0, min(1.0, float(s)))
    if kind == "linear":
        return s
    if kind == "in":
        return s * s * s
    if kind == "out":
        return 1.0 - (1.0 - s) ** 3
    if kind == "back":
        c = 1.95
        return 1.0 + (c + 1.0) * (s - 1.0) ** 3 + c * (s - 1.0) ** 2
    return s * s * (3.0 - 2.0 * s)


def shash(name):
    return zlib.crc32(str(name).encode("utf-8"))


def _try(obj, attr, val):
    try:
        setattr(obj, attr, val)
        return True
    except Exception:
        return False


def _hex(c):
    if isinstance(c, str):
        s = c.lstrip("#")
        if len(s) == 3:
            s = "".join(ch * 2 for ch in s)
        return tuple((int(s[i : i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))
    return (float(c[0]), float(c[1]), float(c[2]))


def _fcurves(action):
    """F-curves compatibility across Blender 4.x (action.fcurves) and Blender 5.x (layered channelbags)."""
    if hasattr(action, "fcurves") and action.fcurves is not None:
        try:
            return list(action.fcurves)
        except Exception:
            pass
    out = []
    for layer in getattr(action, "layers", []):
        for strip in getattr(layer, "strips", []):
            for cb in getattr(strip, "channelbags", []):
                out += list(cb.fcurves)
    return out


def _set_interp(idblock, mode="BEZIER", data_path_prefix=None):
    ad = getattr(idblock, "animation_data", None)
    if not ad or not ad.action:
        return
    for fc in _fcurves(ad.action):
        if data_path_prefix and not fc.data_path.startswith(data_path_prefix):
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = mode


def _bsdf_set(bsdf, names, val):
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        if nm in bsdf.inputs:
            try:
                bsdf.inputs[nm].default_value = val
                return True
            except Exception:
                pass
    return False


# ------------------------------------------------------------------ musical beat grid & word timing

class BeatGrid:
    """Musical bar & beat timing loaded from story/beats.json."""

    def __init__(self, path):
        if os.path.exists(path):
            d = json.load(open(path, encoding="utf-8"))
        else:
            d = {"bpm": 116.0, "beats_per_bar": 4, "bars": 20, "aspect": "16:9", "duration": 42.0}
        self.bpm = float(d.get("bpm", 116.0))
        self.beats_per_bar = int(d.get("beats_per_bar", 4))
        self.bars_count = int(d.get("bars", 20))
        self.beat_dur = 60.0 / self.bpm
        self.bar_dur = self.beat_dur * self.beats_per_bar
        self.dur = float(d.get("duration", self.bars_count * self.bar_dur + 0.5))
        self.aspect = os.environ.get("STUDIO_ASPECT") or d.get("aspect", "16:9")

    def bar(self, n, beat=1.0):
        """1-indexed musical bar & beat -> seconds (e.g., B.bar(1) == 0.0, B.bar(3, 1) == start of bar 3)."""
        return max(0.0, (float(n) - 1.0) * self.bar_dur + (float(beat) - 1.0) * self.beat_dur)

    def beat(self, n):
        """1-indexed global beat -> seconds."""
        return max(0.0, (float(n) - 1.0) * self.beat_dur)

    def bars(self, b_start, b_end):
        """(t0, t1) from start of bar b_start to start of bar b_end."""
        return self.bar(b_start), self.bar(b_end)


class Timing:
    """Word & lyric line timings loaded from story/timing.json."""

    def __init__(self, path, fallback_dur=42.0):
        if os.path.exists(path):
            d = json.load(open(path, encoding="utf-8"))
        else:
            d = {"lines": [], "voice_end": fallback_dur - 0.5, "video_end": fallback_dur}
        self.lines = d.get("lines", [])
        self.words = []
        for li, L in enumerate(self.lines):
            for w in L.get("words", []):
                self.words.append({
                    "w": w["w"],
                    "n": "".join(c for c in w["w"].lower() if c.isalnum()),
                    "s": float(w["s"]),
                    "e": float(w["e"]),
                    "syl": int(w.get("syl", 1)),
                    "line": li,
                })
        self.voice_end = float(d.get("voice_end", fallback_dur - 0.5))
        self.dur = max(fallback_dur, float(d.get("video_end", self.voice_end + 0.5)))

    def line(self, idx):
        L = self.lines[idx]
        return float(L["start"]), float(L["end"])

    def line_words(self, idx):
        return self.lines[idx].get("words", [])

    def at(self, word, after=0.0):
        k = "".join(c for c in word.lower() if c.isalnum())
        for w in self.words:
            if w["n"] == k and w["s"] >= after - 1e-4:
                return w["s"]
        raise KeyError(f"Word '{word}' after {after:.2f}s not found in timing.json")

    def end(self, word, after=0.0):
        k = "".join(c for c in word.lower() if c.isalnum())
        for w in self.words:
            if w["n"] == k and w["s"] >= after - 1e-4:
                return w["e"]
        raise KeyError(f"Word '{word}' after {after:.2f}s not found in timing.json")


B = BeatGrid(os.path.join(STORY, "beats.json"))
T = Timing(os.path.join(STORY, "timing.json"), fallback_dur=B.dur)
CAST_META_PATH = os.path.join(STORY, "cast", "meta.json")
CAST_META = json.load(open(CAST_META_PATH, encoding="utf-8")) if os.path.exists(CAST_META_PATH) else {"chars": {}, "animals": {}}


# ------------------------------------------------------------------ high-key CoComelon looks & lighting

LOOKS = {
    "playroom_bright": dict(
        zen=(0.35, 0.68, 0.98), hor=(0.88, 0.94, 1.00), gnd=(0.68, 0.60, 0.50),
        world=1.15, sun=3.4, sun_col=(1.0, 0.96, 0.88), elev=48, azim=-32, fill=1.1,
    ),
    "bath_clean": dict(
        zen=(0.32, 0.78, 0.95), hor=(0.86, 0.98, 1.00), gnd=(0.62, 0.72, 0.75),
        world=1.22, sun=3.0, sun_col=(0.98, 0.99, 1.00), elev=52, azim=-25, fill=1.2,
    ),
    "sunny_morning": dict(
        zen=(0.18, 0.56, 0.98), hor=(0.74, 0.90, 1.00), gnd=(0.45, 0.58, 0.36),
        world=1.18, sun=4.0, sun_col=(1.0, 0.94, 0.82), elev=44, azim=-38, fill=1.0,
    ),
    "park_day": dict(
        zen=(0.15, 0.54, 0.98), hor=(0.70, 0.89, 1.00), gnd=(0.38, 0.62, 0.32),
        world=1.20, sun=4.2, sun_col=(1.0, 0.95, 0.84), elev=48, azim=-35, fill=1.05,
    ),
    "golden_playtime": dict(
        zen=(0.24, 0.55, 0.95), hor=(1.00, 0.84, 0.65), gnd=(0.55, 0.50, 0.36),
        world=1.12, sun=3.9, sun_col=(1.0, 0.88, 0.70), elev=32, azim=-48, fill=1.05,
    ),
    "bedtime_pastel": dict(
        zen=(0.14, 0.22, 0.52), hor=(0.38, 0.46, 0.76), gnd=(0.28, 0.28, 0.42),
        world=1.05, sun=1.8, sun_col=(0.82, 0.88, 1.00), elev=42, azim=35, fill=0.95,
    ),
}


def setup(duration=None, samples=None):
    """Initialize empty Blender scene configured for bright CoComelon high-key EEVEE rendering."""
    _MATS.clear()
    _CHARS.clear()
    _ANIMALS.clear()
    _SHOTS.clear()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    dur = float(duration or max(B.dur, T.dur))
    sc.render.fps = FPS
    sc.frame_start = 1
    sc.frame_end = max(2, fr(dur) - 1)

    ver = bpy.app.version[:2]
    engines = ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE") if (4, 2) <= ver < (4, 4) else ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT")
    for eng in engines:
        if _try(sc.render, "engine", eng):
            break

    if B.aspect == "9:16":
        sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    else:
        sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = int(os.environ.get("STUDIO_PREVIEW_PCT", "50")) if PREVIEW else 100

    ee = sc.eevee
    samp = int(os.environ.get("STUDIO_PREVIEW_SAMPLES", "8")) if PREVIEW else int(samples or os.environ.get("STUDIO_SAMPLES", "20"))
    _try(ee, "taa_render_samples", samp)
    _fast = PREVIEW and os.environ.get("STUDIO_PREVIEW_FAST") == "1"
    _try(ee, "use_shadows", True)
    _try(ee, "shadow_ray_count", 1 if _fast else (2 if PREVIEW else 3))
    _try(ee, "shadow_step_count", 3 if _fast else (6 if PREVIEW else 10))
    _try(ee, "use_gtao", not _fast)
    _try(ee, "gtao_distance", 0.6)
    _try(ee, "use_fast_gi", not PREVIEW)
    _try(ee, "use_bloom", not _fast)
    if _fast:
        _try(ee, "shadow_cube_size", "512")
        _try(ee, "shadow_cascade_size", "512")
        _try(ee, "use_soft_shadows", False)
        _try(ee, "use_shadow_high_bitdepth", False)
    _try(ee, "bloom_intensity", 0.04)
    _try(ee, "bloom_threshold", 0.92)

    # Standard sRGB view transform keeps primary toy colors vivid & unmuted (unlike AgX/Filmic desaturation!)
    _try(sc.view_settings, "view_transform", os.environ.get("STUDIO_VIEW", "Standard"))
    _try(sc.view_settings, "look", os.environ.get("STUDIO_LOOK", "None"))
    _try(sc.view_settings, "exposure", float(os.environ.get("STUDIO_EXPOSURE", "0.05")))

    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 93
    sc.render.use_motion_blur = False

    _build_world(sc)

    # Key Sun (soft warm penumbra)
    sun_d = bpy.data.lights.new("key_sun", "SUN")
    sun_d.angle = math.radians(6.5)  # Wide soft shadow edge - never harsh razor shadows
    sun_ob = bpy.data.objects.new("key_sun", sun_d)
    sc.collection.objects.link(sun_ob)

    # Dedicated Soft Toddler Bounce Fill Sun (eliminates dark under-chin / scary corner shadows!)
    fill_d = bpy.data.lights.new("fill_bounce", "SUN")
    fill_d.angle = math.radians(25.0)
    _try(fill_d, "use_shadow", False)
    fill_ob = bpy.data.objects.new("fill_bounce", fill_d)
    fill_ob.rotation_euler = Euler((math.radians(78), 0, math.radians(145)))
    sc.collection.objects.link(fill_ob)

    # Soft Rim Sun for toyetic silhouette separation
    rim_d = bpy.data.lights.new("rim_light", "SUN")
    rim_d.angle = math.radians(12.0)
    _try(rim_d, "use_shadow", False)
    rim_d.energy = 1.15
    rim_d.color = (1.0, 0.97, 0.92)
    rim_ob = bpy.data.objects.new("rim_light", rim_d)
    rim_ob.rotation_euler = Euler((math.radians(58), 0, math.radians(175)))
    sc.collection.objects.link(rim_ob)

    # Main Camera
    cam_d = bpy.data.cameras.new("kids_cam")
    cam_d.lens = 40.0
    cam_d.clip_start = 0.05
    cam_d.clip_end = 500.0
    cam_d.dof.use_dof = not PREVIEW
    cam_d.dof.aperture_fstop = 4.5
    cam_ob = bpy.data.objects.new("kids_cam", cam_d)
    sc.collection.objects.link(cam_ob)
    sc.camera = cam_ob

    look("sunny_morning", at=0.0)
    return sc


def _build_world(sc):
    w = bpy.data.worlds.new("pastel_sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    N, L = nt.nodes, nt.links
    N.clear()

    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs["Vector"])

    up = N.new("ShaderNodeMath")
    up.operation = "MAXIMUM"
    up.inputs[1].default_value = 0.0
    L.new(sep.outputs["Z"], up.inputs[0])

    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 0.60
    L.new(up.outputs[0], pw.inputs[0])

    zen = N.new("ShaderNodeRGB")
    zen.name = "ZEN"
    hor = N.new("ShaderNodeRGB")
    hor.name = "HOR"
    gnd = N.new("ShaderNodeRGB")
    gnd.name = "GND"

    mix1 = N.new("ShaderNodeMix")
    mix1.data_type = "RGBA"
    L.new(pw.outputs[0], mix1.inputs["Factor"])
    L.new(hor.outputs[0], mix1.inputs["A"])
    L.new(zen.outputs[0], mix1.inputs["B"])

    below = N.new("ShaderNodeMath")
    below.operation = "LESS_THAN"
    below.inputs[1].default_value = -0.02
    L.new(sep.outputs["Z"], below.inputs[0])

    mix2 = N.new("ShaderNodeMix")
    mix2.data_type = "RGBA"
    L.new(below.outputs[0], mix2.inputs["Factor"])
    L.new(mix1.outputs["Result"], mix2.inputs["A"])
    L.new(gnd.outputs[0], mix2.inputs["B"])

    bg = N.new("ShaderNodeBackground")
    bg.name = "BG"
    L.new(mix2.outputs["Result"], bg.inputs["Color"])

    out = N.new("ShaderNodeOutputWorld")
    L.new(bg.outputs["Background"], out.inputs["Surface"])


def look(name, at=0.0):
    """Switch high-key lighting preset at time `at` (constant keyframe step on hard cut)."""
    cfg = LOOKS.get(name, LOOKS["sunny_morning"])
    f = fr(at)
    w = bpy.context.scene.world
    N = w.node_tree.nodes
    for k, node_nm in (("zen", "ZEN"), ("hor", "HOR"), ("gnd", "GND")):
        N[node_nm].outputs[0].default_value = (*cfg[k], 1.0)
        N[node_nm].outputs[0].keyframe_insert("default_value", frame=f)
    N["BG"].inputs["Strength"].default_value = cfg["world"]
    N["BG"].inputs["Strength"].keyframe_insert("default_value", frame=f)
    _set_interp(w.node_tree, "CONSTANT")

    sun = bpy.data.objects["key_sun"]
    sun.data.energy = cfg["sun"]
    sun.data.color = cfg["sun_col"]
    sun.data.keyframe_insert("energy", frame=f)
    sun.data.keyframe_insert("color", frame=f)
    sun.rotation_euler = Euler((math.radians(90.0 - cfg["elev"]), 0.0, math.radians(cfg["azim"])))
    sun.keyframe_insert("rotation_euler", frame=f)
    _set_interp(sun, "CONSTANT")
    _set_interp(sun.data, "CONSTANT")

    fill = bpy.data.objects["fill_bounce"]
    fill.data.energy = cfg.get("fill", 1.0)
    fill.data.color = (0.94, 0.96, 1.0)
    fill.data.keyframe_insert("energy", frame=f)
    _set_interp(fill.data, "CONSTANT")


# ------------------------------------------------------------------ toyetic procedural materials

def M(color="#FFFFFF", kind="toy_plastic", alpha=1.0, emit=0.0):
    """Toyetic non-metallic shaders tailored for preschool CGI."""
    key = (str(color), kind, round(alpha, 3), round(emit, 3))
    if key in _MATS:
        return _MATS[key]

    rgb = _hex(color)
    mat = bpy.data.materials.new(f"mat_{kind}_{len(_MATS)}")
    mat.use_nodes = True
    nt = mat.node_tree
    N, L = nt.nodes, nt.links
    N.clear()

    out = N.new("ShaderNodeOutputMaterial")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _bsdf_set(bsdf, "Base Color", (*rgb, 1.0))
    _bsdf_set(bsdf, "Metallic", 0.0)  # Never metallic in CoComelon aesthetic!

    if kind == "skin":
        _bsdf_set(bsdf, "Roughness", 0.42)
        _bsdf_set(bsdf, ("Subsurface Weight", "Subsurface"), 0.18)
        _bsdf_set(bsdf, ("Coat Weight", "Clearcoat"), 0.08)
        _bsdf_set(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.45)
    elif kind == "toy_plastic":
        _bsdf_set(bsdf, "Roughness", 0.30)
        _bsdf_set(bsdf, ("Coat Weight", "Clearcoat"), 0.32)
        _bsdf_set(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.30)
    elif kind in ("plush_fabric", "clothes"):
        _bsdf_set(bsdf, "Roughness", 0.72)
        _bsdf_set(bsdf, ("Sheen Weight", "Sheen"), 0.28)
    elif kind == "pastel_wood":
        _bsdf_set(bsdf, "Roughness", 0.48)
        _bsdf_set(bsdf, ("Coat Weight", "Clearcoat"), 0.12)
    elif kind == "grass_bright":
        _bsdf_set(bsdf, "Roughness", 0.68)
    elif kind == "glossy_eye":
        _bsdf_set(bsdf, "Roughness", 0.06)
        _bsdf_set(bsdf, ("Coat Weight", "Clearcoat"), 0.9)
        _bsdf_set(bsdf, ("Coat Roughness", "Clearcoat Roughness"), 0.04)
    elif kind == "water_pond":
        _bsdf_set(bsdf, "Roughness", 0.09)
        _bsdf_set(bsdf, ("Coat Weight", "Clearcoat"), 0.8)
    elif kind == "bubble":
        _bsdf_set(bsdf, "Roughness", 0.05)
        _bsdf_set(bsdf, ("Coat Weight", "Clearcoat"), 1.0)
        alpha = min(alpha, 0.38)
    else:
        _bsdf_set(bsdf, "Roughness", 0.45)

    if emit > 0.0:
        _bsdf_set(bsdf, ("Emission Color", "Emission"), (*rgb, 1.0))
        _bsdf_set(bsdf, "Emission Strength", emit)

    if alpha < 0.999:
        _bsdf_set(bsdf, "Alpha", alpha)
        _try(mat, "blend_method", "BLEND")
        _try(mat, "surface_render_method", "BLENDED")
        _try(mat, "shadow_method", "NONE")

    _MATS[key] = mat
    return mat


def striped_mat(c1, c2, scale=14.0):
    key = ("striped", c1, c2, scale)
    if key in _MATS:
        return _MATS[key]
    mat = bpy.data.materials.new(f"mat_stripe_{len(_MATS)}")
    mat.use_nodes = True
    N, L = mat.node_tree.nodes, mat.node_tree.links
    N.clear()
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs["Vector"])
    wave_n = N.new("ShaderNodeTexWave")
    wave_n.wave_type = "BANDS"
    wave_n.bands_direction = "Z"
    wave_n.inputs["Scale"].default_value = scale
    L.new(tc.outputs["Generated"], wave_n.inputs["Vector"])
    gt = N.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = 0.5
    L.new(wave_n.outputs["Fac"], gt.inputs[0])
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*_hex(c1), 1.0)
    mix.inputs["B"].default_value = (*_hex(c2), 1.0)
    L.new(gt.outputs[0], mix.inputs["Factor"])
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    _bsdf_set(bsdf, "Roughness", 0.68)
    _bsdf_set(bsdf, "Metallic", 0.0)
    L.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    out = N.new("ShaderNodeOutputMaterial")
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _MATS[key] = mat
    return mat


def contact_shadow_mat():
    key = ("contact_shadow",)
    if key in _MATS:
        return _MATS[key]
    mat = bpy.data.materials.new("contact_shadow")
    mat.use_nodes = True
    N, L = mat.node_tree.nodes, mat.node_tree.links
    N.clear()
    tc = N.new("ShaderNodeTexCoord")
    sub = N.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    L.new(tc.outputs["Generated"], sub.inputs[0])
    ln = N.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    L.new(sub.outputs["Vector"], ln.inputs[0])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 2.0
    L.new(ln.outputs["Value"], mul.inputs[0])
    inv = N.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.use_clamp = True
    inv.inputs[0].default_value = 1.0
    L.new(mul.outputs[0], inv.inputs[1])
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 1.8
    L.new(inv.outputs[0], pw.inputs[0])
    op = N.new("ShaderNodeMath")
    op.operation = "MULTIPLY"
    op.inputs[1].default_value = 0.28
    L.new(pw.outputs[0], op.inputs[0])

    bsdf = N.new("ShaderNodeBsdfPrincipled")
    _bsdf_set(bsdf, "Base Color", (0.14, 0.16, 0.24, 1.0))  # Tinted soft blue-slate, never harsh black
    _bsdf_set(bsdf, "Roughness", 1.0)
    L.new(op.outputs[0], bsdf.inputs["Alpha"])
    out = N.new("ShaderNodeOutputMaterial")
    L.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    _try(mat, "blend_method", "BLEND")
    _try(mat, "surface_render_method", "BLENDED")
    _try(mat, "shadow_method", "NONE")
    _MATS[key] = mat
    return mat


# ------------------------------------------------------------------ rounded 3D bmesh builders (fast, headless-safe)

def _new_obj(name, bm, mat=None, parent=None, at=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), smooth=True):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    if mat is not None:
        mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = V(at)
    ob.rotation_euler = Euler(tuple(math.radians(x) for x in rot))
    ob.scale = V(scale)
    return ob


def empty(name, at=(0, 0, 0), rot=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = V(at)
    ob.rotation_euler = Euler(tuple(math.radians(x) for x in rot))
    return ob


def _bm_sphere(bm, r=0.5, u=28, v=18):
    try:
        bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    except TypeError:
        bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, diameter=r)


def soft_ball(r=0.5, at=(0, 0, 0), mat=None, scale=(1, 1, 1), rot=(0, 0, 0), parent=None, u=28, v=18, name="ball"):
    bm = bmesh.new()
    _bm_sphere(bm, r=r, u=u, v=v)
    return _new_obj(name, bm, mat=mat, parent=parent, at=at, rot=rot, scale=scale, smooth=True)


def rounded_box(size=(1, 1, 1), at=(0, 0, 0), mat=None, bevel=0.06, segs=3, origin_bottom=True, rot=(0, 0, 0), parent=None, name="rbox"):
    sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co.x *= sx
        vert.co.y *= sy
        vert.co.z = (vert.co.z + (0.5 if origin_bottom else 0.0)) * sz
    if bevel > 0:
        b = min(bevel, min(sx, sy, sz) * 0.42)
        try:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=segs, affect="EDGES")
        except TypeError:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=segs)
    return _new_obj(name, bm, mat=mat, parent=parent, at=at, rot=rot, smooth=(bevel > 0))


def rounded_cyl(r=0.2, h=1.0, r2=None, at=(0, 0, 0), mat=None, segs=24, origin_bottom=True, rot=(0, 0, 0), parent=None, name="rcyl"):
    bm = bmesh.new()
    rb = r if r2 is None else r2
    try:
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=rb, depth=h)
    except TypeError:
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, diameter1=r, diameter2=rb, depth=h)
    if origin_bottom:
        for vert in bm.verts:
            vert.co.z += h * 0.5
    return _new_obj(name, bm, mat=mat, parent=parent, at=at, rot=rot, smooth=True)


def capsule_limb(r=0.04, length=0.20, at=(0, 0, 0), mat=None, dir_z=-1.0, parent=None, name="limb"):
    """Smooth chubby capsule starting at shoulder/hip pivot (0,0,0) and extending along Z by dir_z * length."""
    grp = empty(name + "_grp", at=at, parent=parent)
    zc = 0.5 * dir_z * length
    rounded_cyl(r=r, h=length, at=(0, 0, min(0.0, dir_z * length)), mat=mat, segs=20, origin_bottom=True, parent=grp, name=name + "_mid")
    soft_ball(r=r, at=(0, 0, 0), mat=mat, u=18, v=12, parent=grp, name=name + "_cap0")
    soft_ball(r=r, at=(0, 0, dir_z * length), mat=mat, u=18, v=12, parent=grp, name=name + "_cap1")
    return grp


def disc_plane(r=0.5, at=(0, 0, 0), mat=None, parent=None, name="disc"):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=True, segments=28, radius=r)
    return _new_obj(name, bm, mat=mat, parent=parent, at=at, smooth=False)


def star_3d(r_outer=0.16, r_inner=0.075, depth=0.05, at=(0, 0, 0), mat=None, rot=(0, 0, 0), parent=None, name="star3d"):
    bm = bmesh.new()
    pts_front, pts_back = [], []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        rad = r_outer if i % 2 == 0 else r_inner
        x, z = rad * math.cos(ang), rad * math.sin(ang)
        pts_front.append(bm.verts.new((x, -depth * 0.5, z)))
        pts_back.append(bm.verts.new((x, depth * 0.5, z)))
    cf = bm.verts.new((0, -depth * 0.65, 0))
    cb = bm.verts.new((0, depth * 0.65, 0))
    for i in range(10):
        j = (i + 1) % 10
        bm.faces.new((cf, pts_front[j], pts_front[i]))
        bm.faces.new((cb, pts_back[i], pts_back[j]))
        bm.faces.new((pts_front[i], pts_front[j], pts_back[j], pts_back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new_obj(name, bm, mat=mat, parent=parent, at=at, rot=rot, smooth=False)


def puffy_cloud(at=(0, 20, 8), scale=1.0, parent=None, name="cloud"):
    grp = empty(name, at=at, parent=parent)
    m = M("#FFFFFF", "plush_fabric")
    offsets = [
        ((0.0, 0.0, 0.0), 1.15),
        ((-0.95, 0.05, -0.15), 0.82),
        ((0.98, -0.05, -0.12), 0.86),
        ((-0.45, 0.1, 0.45), 0.78),
        ((0.48, -0.05, 0.40), 0.75),
    ]
    for i, (pos, rad) in enumerate(offsets):
        soft_ball(r=rad * scale, at=V(pos) * scale, mat=m, scale=(1.15, 0.75, 0.88), u=20, v=14, parent=grp, name=f"{name}_{i}")
    return grp


def lollipop_tree(at=(0, 0, 0), scale=1.0, crown_color="#38C958", parent=None, name="tree"):
    grp = empty(name, at=at, parent=parent)
    m_trunk = M("#B87A4B", "pastel_wood")
    m_leaf1 = M(crown_color, "grass_bright")
    m_leaf2 = M("#56DF6E", "grass_bright")
    rounded_cyl(r=0.18 * scale, r2=0.13 * scale, h=1.45 * scale, at=(0, 0, 0), mat=m_trunk, parent=grp, name=name + "_trunk")
    soft_ball(r=0.88 * scale, at=(0, 0, 1.85 * scale), mat=m_leaf1, scale=(1.08, 1.08, 0.96), parent=grp, name=name + "_c0")
    soft_ball(r=0.58 * scale, at=(-0.48 * scale, -0.22 * scale, 1.65 * scale), mat=m_leaf2, parent=grp, name=name + "_c1")
    soft_ball(r=0.55 * scale, at=(0.50 * scale, 0.18 * scale, 1.72 * scale), mat=m_leaf2, parent=grp, name=name + "_c2")
    disc_plane(r=0.85 * scale, at=(0, 0, 0.004), mat=contact_shadow_mat(), parent=grp, name=name + "_sh")
    return grp


# ------------------------------------------------------------------ True 3D Articulated Kinderschema Chibi Character Rig

class KidsChar:
    """Articulated 3D CoComelon-style Chibi Toddler / Kid / Adult Rig.
    Front faces -Y at yaw=0 so it directly faces a shot(..., yaw=0) camera!
    """

    def __init__(self, name, cfg, at=(0, 0, 0), yaw=0.0):
        self.name = name
        self.cfg = cfg
        self.rig = cfg["rig"]
        self.phase = (shash(name) % 1000) / 1000.0 * math.tau

        r = self.rig
        self.height = r["height"]
        self.hip_z = r["shoe_r"] * 0.8 + r["leg_h"]

        self.root = empty(f"char_{name}", at=at, rot=(0, 0, yaw))
        self.shadow = disc_plane(r=r["head_r"] * 1.18, at=(0, 0, 0.005), mat=contact_shadow_mat(), parent=self.root, name=f"{name}_shadow")

        # Hips / Squash-and-Stretch bounce pivot
        self.hips = empty(f"{name}_hips", at=(0, 0, self.hip_z), parent=self.root)

        m_skin = M(cfg["skin"], "skin")
        m_blush = M(cfg.get("blush", "#FF9AA2"), "skin", alpha=0.75)
        m_hair = M(cfg["hair_color"], "pastel_wood")
        m_eye_white = M("#FFFFFF", "glossy_eye")
        m_iris = M(cfg["eyes"], "glossy_eye")
        m_pupil = M("#12161F", "glossy_eye")
        m_catch = M("#FFFFFF", "glossy_eye", emit=1.15)
        m_pants = M(cfg["pants"], "clothes")
        m_shoes = M(cfg["shoes"], "toy_plastic")
        m_trim = M(cfg["trim"], "toy_plastic")

        if cfg["outfit_kind"] == "striped_tee":
            m_outfit = striped_mat(cfg["outfit"], cfg["trim"], scale=12.0)
        else:
            m_outfit = M(cfg["outfit"], "clothes")

        # Chubby Legs & Sneakers (parented to root/leg_pivots so bounce bends knees naturally)
        hip_x = r["torso_r"] * 0.50
        self.leg_L = empty(f"{name}_legL", at=(-hip_x, 0, self.hip_z), parent=self.root)
        self.leg_R = empty(f"{name}_legR", at=(hip_x, 0, self.hip_z), parent=self.root)
        for side_nm, piv in (("L", self.leg_L), ("R", self.leg_R)):
            capsule_limb(r=r["limb_r"] * 1.08, length=r["leg_h"], at=(0, 0, 0), mat=m_pants, dir_z=-1.0, parent=piv, name=f"{name}_thigh_{side_nm}")
            soft_ball(
                r=r["shoe_r"], at=(0, -r["shoe_r"] * 0.30, -r["leg_h"] - r["shoe_r"] * 0.15),
                mat=m_shoes, scale=(0.95, 1.38, 0.72), parent=piv, name=f"{name}_shoe_{side_nm}",
            )

        # Rounded Chubby Torso
        self.torso = empty(f"{name}_torso", at=(0, 0, 0), parent=self.hips)
        soft_ball(
            r=r["torso_r"], at=(0, 0, r["torso_h"] * 0.48), mat=m_outfit,
            scale=(1.04, 0.90, r["torso_h"] / (2.0 * r["torso_r"]) * 1.18),
            parent=self.torso, name=f"{name}_body",
        )
        # Cute front motif badge (star / circle)
        if cfg.get("motif", "none") != "none":
            star_3d(
                r_outer=r["torso_r"] * 0.34, r_inner=r["torso_r"] * 0.17, depth=0.018,
                at=(0, -r["torso_r"] * 0.88, r["torso_h"] * 0.52), mat=m_trim, parent=self.torso, name=f"{name}_motif",
            )

        # Articulated Arms & Chubby Mitten Hands
        sh_z = r["torso_h"] * 0.84
        sh_x = r["torso_r"] * 0.96
        self.arm_L = empty(f"{name}_armL", at=(-sh_x, 0, sh_z), rot=(0, -22, 0), parent=self.torso)
        self.arm_R = empty(f"{name}_armR", at=(sh_x, 0, sh_z), rot=(0, 22, 0), parent=self.torso)
        for sx, side_nm, piv in ((-1, "L", self.arm_L), (1, "R", self.arm_R)):
            sleeve_len = r["arm_len"] * 0.48
            fore_len = r["arm_len"] * 0.52
            capsule_limb(r=r["limb_r"] * 1.02, length=sleeve_len, at=(0, 0, 0), mat=m_outfit, dir_z=-1.0, parent=piv, name=f"{name}_uarm_{side_nm}")
            capsule_limb(r=r["limb_r"] * 0.92, length=fore_len, at=(0, 0, -sleeve_len), mat=m_skin, dir_z=-1.0, parent=piv, name=f"{name}_farm_{side_nm}")
            hand = soft_ball(r=r["limb_r"] * 1.18, at=(0, 0, -r["arm_len"]), mat=m_skin, scale=(0.95, 0.85, 1.08), parent=piv, name=f"{name}_hand_{side_nm}")
            soft_ball(r=r["limb_r"] * 0.52, at=(-sx * r["limb_r"] * 0.85, -r["limb_r"] * 0.45, 0.01), mat=m_skin, parent=hand, name=f"{name}_thumb_{side_nm}")
            if side_nm == "R":
                self.hand_socket_R = empty(f"{name}_prop_socket_R", at=(0, -r["limb_r"] * 0.9, -r["arm_len"]), parent=piv)

        # Neck & Oversized Kinderschema Chibi Head
        hr = r["head_r"]
        cw = r["cheek_w"]
        ry = hr * 0.95
        self.head = empty(f"{name}_head", at=(0, 0, r["torso_h"] * 0.95), parent=self.torso)
        h_cz = hr * 0.88
        soft_ball(r=hr, at=(0, 0, h_cz), mat=m_skin, scale=(cw, 0.95, 1.0), u=36, v=24, parent=self.head, name=f"{name}_skull")
        # Lower chubby toddler cheek puff
        if cfg["archetype"] in ("toddler", "kid"):
            soft_ball(r=hr * 0.72, at=(0, -ry * 0.16, h_cz - hr * 0.22), mat=m_skin, scale=(cw * 1.24, 0.85, 0.68), u=28, v=18, parent=self.head, name=f"{name}_cheeks")

        # Cute Rounded Ears
        for sx in (-1, 1):
            soft_ball(r=hr * 0.21, at=(sx * hr * cw * 0.96, 0.0, h_cz - hr * 0.06), mat=m_skin, scale=(0.55, 0.75, 0.95), parent=self.head, name=f"{name}_ear_{sx}")

        # 3-Layer Glossy CoComelon Eyes + Dual Catchlights + 3D Eyelids + 3D Eyebrows
        ez = h_cz - hr * (0.5 - r["eye_y_frac"]) * 0.85
        ey = -ry * 0.90
        er = r["eye_r"]
        self.lids = []
        self.brows = []
        for sx, tag in ((-1, "L"), (1, "R")):
            ex = sx * r["eye_sep"]
            egrp = empty(f"{name}_eye_{tag}", at=(ex, ey, ez), parent=self.head)
            soft_ball(r=er, at=(0, 0, 0), mat=m_eye_white, scale=(1.0, 0.48, 1.06), u=24, v=16, parent=egrp, name=f"{name}_sclera_{tag}")
            soft_ball(r=er * 0.72, at=(0, -er * 0.34, -er * 0.02), mat=m_iris, scale=(1.0, 0.32, 1.04), u=22, v=14, parent=egrp, name=f"{name}_iris_{tag}")
            soft_ball(r=er * 0.43, at=(0, -er * 0.44, -er * 0.02), mat=m_pupil, scale=(1.0, 0.24, 1.04), u=18, v=12, parent=egrp, name=f"{name}_pupil_{tag}")
            # Dual white specular catchlight spheres (always alive!)
            soft_ball(r=er * 0.22, at=(-er * 0.28, -er * 0.52, er * 0.30), mat=m_catch, scale=(1.0, 0.3, 1.0), u=12, v=10, parent=egrp, name=f"{name}_catch1_{tag}")
            soft_ball(r=er * 0.12, at=(er * 0.26, -er * 0.51, -er * 0.26), mat=m_catch, scale=(1.0, 0.3, 1.0), u=10, v=8, parent=egrp, name=f"{name}_catch2_{tag}")

            # 3D Animated Upper Eyelid (scale.z = 0.08 open, 1.05 closed blink!)
            lid = soft_ball(r=er * 1.07, at=(0, -er * 0.08, er * 0.55), mat=m_skin, scale=(1.05, 0.56, 0.10), u=20, v=12, parent=egrp, name=f"{name}_lid_{tag}")
            self.lids.append(lid)

            # 3D Expressive Eyebrow
            brow = rounded_box(
                size=(er * 1.75, er * 0.38, er * 0.32), at=(ex, ey - er * 0.16, ez + er * 1.28),
                mat=m_hair, bevel=er * 0.14, origin_bottom=False, rot=(0, sx * -4, 0), parent=self.head, name=f"{name}_brow_{tag}",
            )
            self.brows.append((sx, brow, ez + er * 1.28))

            # Rosy Cheek Blush
            soft_ball(
                r=er * 0.62, at=(sx * (r["eye_sep"] + er * 0.82), -ry * 0.85, ez - er * 0.92),
                mat=m_blush, scale=(1.25, 0.32, 0.72), parent=self.head, name=f"{name}_blush_{tag}",
            )

        # Cute Button Nose
        soft_ball(r=er * 0.42, at=(0, -ry * 0.99, ez - er * 0.62), mat=m_skin, scale=(1.12, 0.78, 0.88), parent=self.head, name=f"{name}_nose")

        # 3D Articulated Lip-Sync Mouth (closed cute smile + open singing mouth with tongue & baby tooth!)
        mz = ez - er * 1.62
        my = -ry * 0.92
        self.mouth_smile = rounded_box(
            size=(hr * 0.34, 0.015, 0.014), at=(0, my, mz), mat=M("#D94862", "skin"),
            bevel=0.006, origin_bottom=False, parent=self.head, name=f"{name}_smile",
        )
        self.mouth_open = empty(f"{name}_mouth_open", at=(0, my - 0.003, mz - 0.006), parent=self.head)
        soft_ball(r=hr * 0.17, at=(0, 0, 0), mat=M("#8C1D32", "clothes"), scale=(1.18, 0.35, 0.88), parent=self.mouth_open, name=f"{name}_oral")
        soft_ball(r=hr * 0.11, at=(0, -0.003, -hr * 0.06), mat=M("#FF758F", "skin"), scale=(1.1, 0.32, 0.65), parent=self.mouth_open, name=f"{name}_tongue")
        rounded_box(size=(hr * 0.11, 0.012, hr * 0.045), at=(0, -0.005, hr * 0.085), mat=M("#FFFFFF", "toy_plastic"), bevel=0.004, origin_bottom=False, parent=self.mouth_open, name=f"{name}_tooth")
        self.mouth_open.scale = V((0.85, 1.0, 0.18))  # Default gentle resting smile opening

        # 3D Hair Styles
        self._build_hair(cfg["hair"], hr, cw, ry, h_cz, m_hair, m_trim)
        self.toothbrush_prop = None

        # Register & initialize lifelike idle breathing + blinking across full video duration
        _CHARS.append(self)
        self._init_alive_idle()

    def _build_hair(self, style, hr, cw, ry, h_cz, m_hair, m_trim):
        if style == "jj_curl":
            # Soft baby hair back/top cap + iconic bouncy curl tuft in front!
            soft_ball(r=hr * 0.99, at=(0, hr * 0.10, h_cz + hr * 0.12), mat=m_hair, scale=(cw * 0.98, 0.92, 0.92), parent=self.head, name=f"{self.name}_haircap")
            curl = empty(f"{self.name}_curl", at=(0.01, -ry * 0.78, h_cz + hr * 0.88), parent=self.head)
            soft_ball(r=hr * 0.19, at=(0, 0, 0), mat=m_hair, scale=(0.85, 1.15, 1.05), parent=curl, name=f"{self.name}_curl0")
            soft_ball(r=hr * 0.13, at=(hr * 0.14, -0.02, hr * 0.08), mat=m_hair, parent=curl, name=f"{self.name}_curl1")
        elif style == "pigtails":
            soft_ball(r=hr * 1.03, at=(0, hr * 0.06, h_cz + hr * 0.12), mat=m_hair, scale=(cw * 1.02, 0.96, 0.95), parent=self.head, name=f"{self.name}_haircap")
            for sx in (-1, 1):
                soft_ball(r=hr * 0.36, at=(sx * hr * cw * 1.12, hr * 0.04, h_cz + hr * 0.34), mat=m_hair, parent=self.head, name=f"{self.name}_pigtail_{sx}")
                soft_ball(r=hr * 0.13, at=(sx * hr * cw * 0.92, -hr * 0.10, h_cz + hr * 0.42), mat=m_trim, parent=self.head, name=f"{self.name}_bow_{sx}")
        elif style == "mom_bun":
            soft_ball(r=hr * 1.05, at=(0, hr * 0.08, h_cz + hr * 0.10), mat=m_hair, scale=(cw * 1.04, 0.98, 0.98), parent=self.head, name=f"{self.name}_haircap")
            soft_ball(r=hr * 0.42, at=(0, hr * 0.32, h_cz + hr * 0.98), mat=m_hair, parent=self.head, name=f"{self.name}_bun")
        else:
            soft_ball(r=hr * 1.04, at=(0, hr * 0.07, h_cz + hr * 0.14), mat=m_hair, scale=(cw * 1.03, 0.97, 0.95), parent=self.head, name=f"{self.name}_haircap")
            soft_ball(r=hr * 0.28, at=(-hr * 0.22, -ry * 0.72, h_cz + hr * 0.74), mat=m_hair, scale=(1.5, 0.75, 0.55), parent=self.head, name=f"{self.name}_bang")

    def _init_alive_idle(self):
        """Irregular natural 3D eyelid blinks + gentle anti-twinning idle breathing."""
        rng = random.Random(shash(self.name) + 7)
        t = 0.6 + rng.uniform(0.0, 1.4)
        dur = max(B.dur, T.dur)
        for lid in self.lids:
            lid.scale = V((1.05, 0.56, 0.10))
            lid.keyframe_insert("scale", frame=1)
        while t < dur - 0.3:
            f0, f_mid, f1 = fr(t), fr(t + 0.09), fr(t + 0.20)
            for idx, lid in enumerate(self.lids):
                off = idx  # 1-frame micro-asymmetry feels organic, never robotic
                lid.scale = V((1.05, 0.56, 0.10))
                lid.keyframe_insert("scale", frame=f0 + off)
                lid.scale = V((1.05, 0.62, 1.08))
                lid.keyframe_insert("scale", frame=f_mid + off)
                lid.scale = V((1.05, 0.56, 0.10))
                lid.keyframe_insert("scale", frame=f1 + off)
            t += rng.uniform(2.1, 3.7)

    def place(self, t, at, yaw=None):
        """Instant reposition across a hard camera cut (constant step prior frame -> cut frame)."""
        f = fr(t)
        if f > 1:
            self.root.keyframe_insert("location", frame=f - 1)
            self.root.keyframe_insert("rotation_euler", frame=f - 1)
        self.root.location = V(at)
        self.root.keyframe_insert("location", frame=f)
        if yaw is not None:
            self.root.rotation_euler = Euler((0, 0, math.radians(yaw)))
            self.root.keyframe_insert("rotation_euler", frame=f)

    def walk(self, t0, t1, to, hop=0.032):
        """Bouncy toddler waddle-walk from current location at t0 to `to` at t1."""
        p0 = V(self.root.location)
        p1 = V(to)
        diff = p1 - p0
        if diff.xy.length > 0.02:
            # Face travel direction (-Y is forward, so yaw = atan2(dx, -dy))
            yaw_travel = math.degrees(math.atan2(diff.x, -diff.y))
            self.turn(t0, min(t1, t0 + 0.25), yaw_travel)

        steps = max(4, int(round((t1 - t0) / (B.beat_dur * 0.5))))
        for i in range(steps + 1):
            s = i / steps
            t = lerp(t0, t1, s)
            f = fr(t)
            pos = lerp(p0, p1, ease(s, "inout"))
            bob = abs(math.sin(i * math.pi * 0.5)) * hop if 0 < i < steps else 0.0
            self.root.location = pos
            self.root.keyframe_insert("location", frame=f)
            self.hips.location = V((0, 0, self.hip_z + bob))
            self.hips.keyframe_insert("location", frame=f)

            sw = math.sin(i * math.pi * 0.5) * 28.0 if 0 < i < steps else 0.0
            self.leg_L.rotation_euler = Euler((math.radians(sw), 0, 0))
            self.leg_R.rotation_euler = Euler((math.radians(-sw), 0, 0))
            self.leg_L.keyframe_insert("rotation_euler", frame=f)
            self.leg_R.keyframe_insert("rotation_euler", frame=f)

            self.arm_L.rotation_euler = Euler((math.radians(-sw * 0.7), math.radians(-22), 0))
            self.arm_R.rotation_euler = Euler((math.radians(sw * 0.7), math.radians(22), 0))
            self.arm_L.keyframe_insert("rotation_euler", frame=f)
            self.arm_R.keyframe_insert("rotation_euler", frame=f)

    def turn(self, t0, t1, yaw):
        f0, f1 = fr(t0), max(fr(t0) + 1, fr(t1))
        self.root.keyframe_insert("rotation_euler", frame=f0)
        self.root.rotation_euler = Euler((0, 0, math.radians(yaw)))
        self.root.keyframe_insert("rotation_euler", frame=f1)

    def bounce_beat(self, t0, t1, amp=0.042, every_beats=1.0):
        """Signature CoComelon rhythmic knee-bend + squash-and-stretch + joyful head sway locked to BPM!"""
        step = B.beat_dur * every_beats * 0.5
        t = t0
        k = 0
        while t <= t1 + 1e-4:
            f = fr(t)
            down = (k % 2 == 0)
            dz = -amp if down else amp * 0.35
            sq = 0.94 if down else 1.03
            inv_sq = 1.0 / math.sqrt(sq)
            self.hips.location = V((0, 0, self.hip_z + dz))
            self.hips.scale = V((inv_sq, inv_sq, sq))
            self.hips.keyframe_insert("location", frame=f)
            self.hips.keyframe_insert("scale", frame=f)

            tilt = (6.5 if (k // 2) % 2 == 0 else -6.5) if down else 0.0
            self.head.rotation_euler = Euler((math.radians(2.5 if down else -2.0), math.radians(tilt), 0))
            self.head.keyframe_insert("rotation_euler", frame=f)
            t += step
            k += 1
        # Settle cleanly at t1
        f_end = fr(t1)
        self.hips.location = V((0, 0, self.hip_z))
        self.hips.scale = V((1, 1, 1))
        self.hips.keyframe_insert("location", frame=f_end)
        self.hips.keyframe_insert("scale", frame=f_end)

    def clap(self, t0, t1, every_beats=1.0):
        """Joyful forward hand-claps synchronized to the musical beat."""
        step = B.beat_dur * every_beats * 0.5
        t = t0
        k = 0
        while t <= t1 + 1e-4:
            f = fr(t)
            together = (k % 2 == 0)
            inward = 34.0 if together else 6.0
            self.arm_L.rotation_euler = Euler((math.radians(68), math.radians(inward), math.radians(-15)))
            self.arm_R.rotation_euler = Euler((math.radians(68), math.radians(-inward), math.radians(15)))
            self.arm_L.keyframe_insert("rotation_euler", frame=f)
            self.arm_R.keyframe_insert("rotation_euler", frame=f)
            t += step
            k += 1
        f_end = fr(t1 + 0.15)
        self.arm_L.rotation_euler = Euler((0, math.radians(-22), 0))
        self.arm_R.rotation_euler = Euler((0, math.radians(22), 0))
        self.arm_L.keyframe_insert("rotation_euler", frame=f_end)
        self.arm_R.keyframe_insert("rotation_euler", frame=f_end)

    def wave(self, t0, t1, hand="R"):
        """Friendly raised forward wave (pitched forward so chubby hand clears oversized chibi head!)."""
        arm = self.arm_R if hand == "R" else self.arm_L
        sx = 1 if hand == "R" else -1
        arm.keyframe_insert("rotation_euler", frame=fr(t0))
        t = t0 + 0.15
        k = 0
        while t < t1 - 0.12:
            w = 18.0 if k % 2 == 0 else -14.0
            arm.rotation_euler = Euler((math.radians(125), math.radians(sx * (28 + w)), 0))
            arm.keyframe_insert("rotation_euler", frame=fr(t))
            t += 0.18
            k += 1
        arm.rotation_euler = Euler((0, math.radians(sx * 22), 0))
        arm.keyframe_insert("rotation_euler", frame=fr(t1))

    def dance(self, t0, t1, style="happy_sway"):
        self.bounce_beat(t0, t1, amp=0.050 if style == "jump_joy" else 0.042)
        if style == "clap_bounce":
            self.clap(t0, t1, every_beats=1.0)
            return
        step = B.beat_dur
        t = t0
        k = 0
        while t <= t1 + 1e-4:
            f = fr(t)
            side = 1 if k % 2 == 0 else -1
            self.torso.rotation_euler = Euler((0, math.radians(side * 7.5), math.radians(side * 6.0)))
            self.torso.keyframe_insert("rotation_euler", frame=f)
            self.arm_L.rotation_euler = Euler((math.radians(95 if side > 0 else 45), math.radians(-35), 0))
            self.arm_R.rotation_euler = Euler((math.radians(45 if side > 0 else 95), math.radians(35), 0))
            self.arm_L.keyframe_insert("rotation_euler", frame=f)
            self.arm_R.keyframe_insert("rotation_euler", frame=f)
            t += step
            k += 1
        fe = fr(t1 + 0.15)
        self.torso.rotation_euler = Euler((0, 0, 0))
        self.torso.keyframe_insert("rotation_euler", frame=fe)
        self.arm_L.rotation_euler = Euler((0, math.radians(-22), 0))
        self.arm_R.rotation_euler = Euler((0, math.radians(22), 0))
        self.arm_L.keyframe_insert("rotation_euler", frame=fe)
        self.arm_R.keyframe_insert("rotation_euler", frame=fe)

    def brush_teeth(self, t0, t1, color="#FF4B6E"):
        """Equips a cute 3D toothbrush in right hand and animates rhythmic tooth-brushing on the beat!"""
        if self.toothbrush_prop is None:
            tb = empty(f"{self.name}_toothbrush", at=(0, -0.02, -0.02), parent=self.hand_socket_R)
            rounded_box(size=(0.018, 0.17, 0.014), at=(0, -0.07, 0), mat=M(color, "toy_plastic"), bevel=0.005, origin_bottom=False, parent=tb, name=f"{self.name}_tb_handle")
            rounded_box(size=(0.020, 0.034, 0.018), at=(0, -0.145, 0.012), mat=M("#FFFFFF", "plush_fabric"), bevel=0.004, origin_bottom=False, parent=tb, name=f"{self.name}_tb_bristle")
            soft_ball(r=0.012, at=(0, -0.145, 0.024), mat=M("#5CE1E6", "toy_plastic"), parent=tb, name=f"{self.name}_tb_paste")
            self.toothbrush_prop = tb

        # Show toothbrush only during [t0, t1]
        for ob in [self.toothbrush_prop] + list(self.toothbrush_prop.children_recursive):
            ob.hide_render = True
            ob.keyframe_insert("hide_render", frame=1)
            ob.hide_render = False
            ob.keyframe_insert("hide_render", frame=fr(t0))
            ob.hide_render = True
            ob.keyframe_insert("hide_render", frame=fr(t1 + 0.05))
            _set_interp(ob, "CONSTANT")

        self.bounce_beat(t0, t1, amp=0.030)
        step = B.beat_dur * 0.5
        t = t0
        k = 0
        while t <= t1 + 1e-4:
            f = fr(t)
            scrub = 12.0 if k % 2 == 0 else -10.0
            self.arm_R.rotation_euler = Euler((math.radians(102 + scrub * 0.4), math.radians(-26 + scrub), math.radians(18)))
            self.arm_R.keyframe_insert("rotation_euler", frame=f)
            self.mouth_open.scale = V((1.15, 1.0, 0.65))
            self.mouth_open.keyframe_insert("scale", frame=f)
            t += step
            k += 1
        self.arm_R.rotation_euler = Euler((0, math.radians(22), 0))
        self.arm_R.keyframe_insert("rotation_euler", frame=fr(t1 + 0.15))

    def wash_hands(self, t0, t1):
        """Rubs both hands in front of chest/sink with soapy white foam bubbles visible only during [t0, t1]."""
        foam_grp = empty(f"{self.name}_soap_foam", at=(0, -0.14, self.rig["torso_h"] * 0.58), parent=self.torso)
        m_foam = M("#FFFFFF", "plush_fabric")
        for i in range(6):
            ang = i * math.tau / 6.0
            soft_ball(
                r=0.022 + (i % 2) * 0.008,
                at=(math.cos(ang) * 0.032, math.sin(ang) * 0.022, (i % 3 - 1) * 0.016),
                mat=m_foam,
                parent=foam_grp,
                name=f"{self.name}_foam_{i}",
            )
        for ob in [foam_grp] + list(foam_grp.children_recursive):
            ob.hide_render = True
            ob.keyframe_insert("hide_render", frame=1)
            ob.hide_render = False
            ob.keyframe_insert("hide_render", frame=fr(t0))
            ob.hide_render = True
            ob.keyframe_insert("hide_render", frame=fr(t1 + 0.05))
            _set_interp(ob, "CONSTANT")

        self.bounce_beat(t0, t1, amp=0.025)
        step = B.beat_dur * 0.5
        t, k = t0, 0
        while t <= t1 + 1e-4:
            f = fr(t)
            rub = 10.0 if k % 2 == 0 else -10.0
            self.arm_L.rotation_euler = Euler((math.radians(82 + rub * 0.5), math.radians(30), math.radians(-14 + rub * 0.4)))
            self.arm_R.rotation_euler = Euler((math.radians(82 - rub * 0.5), math.radians(-30), math.radians(14 - rub * 0.4)))
            self.arm_L.keyframe_insert("rotation_euler", frame=f)
            self.arm_R.keyframe_insert("rotation_euler", frame=f)
            foam_grp.scale = V((1.12, 1.12, 1.12) if k % 2 == 0 else (0.88, 0.88, 0.88))
            foam_grp.keyframe_insert("scale", frame=f)
            t += step
            k += 1
        fe = fr(t1 + 0.15)
        self.arm_L.rotation_euler = Euler((0, math.radians(-22), 0))
        self.arm_R.rotation_euler = Euler((0, math.radians(22), 0))
        self.arm_L.keyframe_insert("rotation_euler", frame=fe)
        self.arm_R.keyframe_insert("rotation_euler", frame=fe)

    def eat_bite(self, t, color="#FF3B4E", dur=1.1):
        """Raises a cute 3D snack/fruit in right hand to mouth, takes a happy bite, and chews."""
        food = soft_ball(r=0.042, at=(0, -0.02, -0.02), mat=M(color, "toy_plastic"), parent=self.hand_socket_R, name=f"{self.name}_food_{fr(t)}")
        food.hide_render = True
        food.keyframe_insert("hide_render", frame=1)
        food.hide_render = False
        food.keyframe_insert("hide_render", frame=fr(t))
        food.hide_render = True
        food.keyframe_insert("hide_render", frame=fr(t + dur * 0.65))
        _set_interp(food, "CONSTANT")

        self.arm_R.keyframe_insert("rotation_euler", frame=fr(t))
        self.arm_R.rotation_euler = Euler((math.radians(112), math.radians(-24), math.radians(15)))
        self.arm_R.keyframe_insert("rotation_euler", frame=fr(t + dur * 0.35))
        self.mouth_open.scale = V((1.15, 1.0, 0.95))
        self.mouth_open.keyframe_insert("scale", frame=fr(t + dur * 0.38))

        # Two happy chew pulses
        for ci, frac in enumerate((0.52, 0.72)):
            self.mouth_open.scale = V((1.05, 1.0, 0.25 if ci % 2 == 0 else 0.72))
            self.mouth_open.keyframe_insert("scale", frame=fr(t + dur * frac))
            self.head.rotation_euler = Euler((math.radians(4.0 if ci % 2 == 0 else -2.0), 0, 0))
            self.head.keyframe_insert("rotation_euler", frame=fr(t + dur * frac))

        self.mouth_open.scale = V((1.0, 1.0, 0.35))
        self.mouth_open.keyframe_insert("scale", frame=fr(t + dur))
        self.head.rotation_euler = Euler((0, 0, 0))
        self.head.keyframe_insert("rotation_euler", frame=fr(t + dur))
        self.arm_R.rotation_euler = Euler((0, math.radians(22), 0))
        self.arm_R.keyframe_insert("rotation_euler", frame=fr(t + dur))

    def point_at(self, t0, t1, target=(0, 0, 0.5), hand="R"):
        """Points arm forward/upward toward `target` and turns head slightly during [t0, t1]."""
        arm = self.arm_R if hand == "R" else self.arm_L
        sx = 1 if hand == "R" else -1
        diff = V(target) - self.root.location
        head_yaw = max(-18.0, min(18.0, math.degrees(math.atan2(diff.x, max(0.3, -diff.y))) * 0.35))
        f0, fa, fb, f1 = fr(t0), fr(t0 + 0.18), fr(max(t0 + 0.22, t1 - 0.16)), fr(t1 + 0.15)

        arm.keyframe_insert("rotation_euler", frame=f0)
        self.head.keyframe_insert("rotation_euler", frame=f0)
        arm.rotation_euler = Euler((math.radians(95), math.radians(sx * 12), 0))
        arm.keyframe_insert("rotation_euler", frame=fa)
        arm.keyframe_insert("rotation_euler", frame=fb)
        self.head.rotation_euler = Euler((0, 0, math.radians(head_yaw)))
        self.head.keyframe_insert("rotation_euler", frame=fa)
        self.head.keyframe_insert("rotation_euler", frame=fb)
        arm.rotation_euler = Euler((0, math.radians(sx * 22), 0))
        arm.keyframe_insert("rotation_euler", frame=f1)
        self.head.rotation_euler = Euler((0, 0, 0))
        self.head.keyframe_insert("rotation_euler", frame=f1)

    def head_tilt(self, t0, t1, deg=10.0):
        """Cute curious head tilt during [t0, t1]."""
        f0, fa, fb, f1 = fr(t0), fr(t0 + 0.18), fr(max(t0 + 0.22, t1 - 0.18)), fr(t1 + 0.15)
        self.head.keyframe_insert("rotation_euler", frame=f0)
        self.head.rotation_euler = Euler((0, math.radians(deg), 0))
        self.head.keyframe_insert("rotation_euler", frame=fa)
        self.head.keyframe_insert("rotation_euler", frame=fb)
        self.head.rotation_euler = Euler((0, 0, 0))
        self.head.keyframe_insert("rotation_euler", frame=f1)

    def nod(self, t, times=2):
        """Cheerful affirmative head nod."""
        self.head.keyframe_insert("rotation_euler", frame=fr(t))
        cur = t
        for _ in range(int(times)):
            self.head.rotation_euler = Euler((math.radians(-11), 0, 0))
            self.head.keyframe_insert("rotation_euler", frame=fr(cur + 0.12))
            self.head.rotation_euler = Euler((math.radians(4), 0, 0))
            self.head.keyframe_insert("rotation_euler", frame=fr(cur + 0.26))
            cur += 0.32
        self.head.rotation_euler = Euler((0, 0, 0))
        self.head.keyframe_insert("rotation_euler", frame=fr(cur + 0.08))

    def jump(self, t, height=0.20, dur=0.62):
        """Squash anticipation -> upward stretch -> peak -> landing squash -> settle (with reactive contact shadow!)."""
        poses = [
            (t, 0.0, 1.0, 1.0),
            (t + dur * 0.15, -0.04, 0.88, 1.08),
            (t + dur * 0.48, height, 1.10, 0.62),
            (t + dur * 0.80, -0.045, 0.87, 1.10),
            (t + dur, 0.0, 1.0, 1.0),
        ]
        for tk, dz, sq, sh_s in poses:
            f = fr(tk)
            inv = 1.0 / math.sqrt(sq)
            self.hips.location = V((0, 0, self.hip_z + dz))
            self.hips.scale = V((inv, inv, sq))
            self.hips.keyframe_insert("location", frame=f)
            self.hips.keyframe_insert("scale", frame=f)
            self.shadow.scale = V((sh_s, sh_s, 1.0))
            self.shadow.keyframe_insert("scale", frame=f)
            arm_up = 135.0 if dz > 0.05 else 0.0
            self.arm_L.rotation_euler = Euler((math.radians(arm_up), math.radians(-28), 0))
            self.arm_R.rotation_euler = Euler((math.radians(arm_up), math.radians(28), 0))
            self.arm_L.keyframe_insert("rotation_euler", frame=f)
            self.arm_R.keyframe_insert("rotation_euler", frame=f)

    def expr(self, t, kind="happy"):
        """Broad, unambiguous toddler-readable 3D facial expressions."""
        f = fr(t)
        presets = {
            "happy":     (0.008, -5, 1.05, 0.42),
            "laugh":     (0.014, -8, 1.25, 0.95),
            "wonder":    (0.020, -2, 0.78, 0.88),
            "curious":   (0.012, 10, 0.90, 0.35),
            "proud":     (0.010, -7, 1.12, 0.50),
            "surprised": (0.024, 0,  0.85, 1.05),
        }
        dz_b, tilt_b, mw, mh = presets.get(kind, presets["happy"])
        for sx, brow, base_z in self.brows:
            brow.location.z = base_z + dz_b
            brow.rotation_euler = Euler((0, math.radians(sx * tilt_b), 0))
            brow.keyframe_insert("location", frame=f)
            brow.keyframe_insert("rotation_euler", frame=f)
        self.mouth_open.scale = V((mw, 1.0, mh))
        self.mouth_open.keyframe_insert("scale", frame=f)

    def sing(self, line_idx):
        """Automatic 3D jaw/mouth syllable lip-sync matched to timing.json words of line `line_idx`."""
        if line_idx >= len(T.lines):
            return
        words = T.line_words(line_idx)
        for w in words:
            s, e = float(w["s"]), float(w["e"])
            syls = max(1, int(w.get("syl", 1)))
            sub_d = max(0.08, (e - s) / syls)
            for k in range(syls):
                ts = s + k * sub_d
                tm = ts + sub_d * 0.45
                te = ts + sub_d * 0.95
                self.mouth_open.scale = V((0.92, 1.0, 0.24))
                self.mouth_open.keyframe_insert("scale", frame=fr(ts))
                self.mouth_open.scale = V((1.18, 1.0, 0.95))
                self.mouth_open.keyframe_insert("scale", frame=fr(tm))
                self.mouth_open.scale = V((0.95, 1.0, 0.30))
                self.mouth_open.keyframe_insert("scale", frame=fr(te))

    def sing_range(self, t0, t1):
        """Rhythmic syllable mouth animation across [t0, t1] when not tied to a single line index."""
        t = float(t0)
        while t < t1 - 0.08:
            self.mouth_open.scale = V((0.92, 1.0, 0.24))
            self.mouth_open.keyframe_insert("scale", frame=fr(t))
            self.mouth_open.scale = V((1.16, 1.0, 0.92))
            self.mouth_open.keyframe_insert("scale", frame=fr(t + 0.11))
            self.mouth_open.scale = V((0.95, 1.0, 0.30))
            self.mouth_open.keyframe_insert("scale", frame=fr(t + 0.22))
            t += 0.24

    def head_top_world(self):
        return self.root.location + V((0, 0, self.height + 0.04))


class AnimalChar:
    """Cute 3D Rounded Animal Buddy (duckling, puppy, bunny, teddy, melon_buddy)."""

    def __init__(self, name, cfg, at=(0, 0, 0), yaw=0.0):
        self.name = name
        self.height = float(cfg.get("height", 0.44))
        sp = cfg.get("species", "duckling")
        self.root = empty(f"anim_{name}", at=at, rot=(0, 0, yaw))
        self.shadow = disc_plane(r=self.height * 0.48, at=(0, 0, 0.005), mat=contact_shadow_mat(), parent=self.root, name=f"{name}_sh")
        self.body = empty(f"{name}_body", at=(0, 0, self.height * 0.36), parent=self.root)

        m_col = M(cfg.get("color", "#FFD426"), "toy_plastic")
        m_acc = M(cfg.get("accent", "#FF8A2B"), "toy_plastic")
        m_eye = M("#12161F", "glossy_eye")
        m_catch = M("#FFFFFF", "glossy_eye", emit=1.15)

        br = self.height * 0.30
        hr = self.height * 0.27
        soft_ball(r=br, at=(0, 0, 0), mat=m_col, scale=(1.02, 1.14, 0.95), parent=self.body, name=f"{name}_torso")
        self.head = empty(f"{name}_head", at=(0, -br * 0.32, br * 0.92), parent=self.body)
        soft_ball(r=hr, at=(0, 0, 0), mat=m_col, scale=(1.05, 1.0, 0.98), parent=self.head, name=f"{name}_skull")

        # Cute Wings / Flippers / Paws
        self.wing_L = soft_ball(r=br * 0.45, at=(-br * 0.98, 0, 0.02), mat=m_col, scale=(0.35, 0.85, 0.65), parent=self.body, name=f"{name}_wingL")
        self.wing_R = soft_ball(r=br * 0.45, at=(br * 0.98, 0, 0.02), mat=m_col, scale=(0.35, 0.85, 0.65), parent=self.body, name=f"{name}_wingR")

        # Feet
        for sx in (-1, 1):
            soft_ball(r=br * 0.34, at=(sx * br * 0.44, -br * 0.2, -br * 0.95), mat=m_acc, scale=(0.9, 1.35, 0.40), parent=self.body, name=f"{name}_foot_{sx}")

        # Beak or snout + glossy catchlight eyes
        if sp == "duckling":
            soft_ball(r=hr * 0.38, at=(0, -hr * 0.95, -hr * 0.12), mat=m_acc, scale=(1.15, 0.95, 0.48), parent=self.head, name=f"{name}_beak")
        else:
            soft_ball(r=hr * 0.30, at=(0, -hr * 0.92, -hr * 0.15), mat=m_acc, parent=self.head, name=f"{name}_snout")
            if sp == "bunny":
                for sx in (-1, 1):
                    soft_ball(r=hr * 0.32, at=(sx * hr * 0.45, 0, hr * 1.25), mat=m_col, scale=(0.45, 0.30, 1.5), parent=self.head, name=f"{name}_ear_{sx}")

        for sx in (-1, 1):
            soft_ball(r=hr * 0.20, at=(sx * hr * 0.46, -hr * 0.86, hr * 0.12), mat=m_eye, parent=self.head, name=f"{name}_eye_{sx}")
            soft_ball(r=hr * 0.08, at=(sx * hr * 0.46 - 0.01, -hr * 1.02, hr * 0.17), mat=m_catch, parent=self.head, name=f"{name}_catch_{sx}")

        _ANIMALS.append(self)

    def place(self, t, at, yaw=None):
        f = fr(t)
        if f > 1:
            self.root.keyframe_insert("location", frame=f - 1)
            self.root.keyframe_insert("rotation_euler", frame=f - 1)
        self.root.location = V(at)
        self.root.keyframe_insert("location", frame=f)
        if yaw is not None:
            self.root.rotation_euler = Euler((0, 0, math.radians(yaw)))
            self.root.keyframe_insert("rotation_euler", frame=f)

    def bounce_beat(self, t0, t1, amp=0.045):
        base_z = self.height * 0.36
        step = B.beat_dur * 0.5
        t, k = t0, 0
        while t <= t1 + 1e-4:
            f = fr(t)
            up = (k % 2 == 1)
            self.body.location.z = base_z + (amp if up else -amp * 0.35)
            self.body.keyframe_insert("location", frame=f)
            flap = 35.0 if up else -10.0
            self.wing_L.rotation_euler = Euler((0, math.radians(-flap), 0))
            self.wing_R.rotation_euler = Euler((0, math.radians(flap), 0))
            self.wing_L.keyframe_insert("rotation_euler", frame=f)
            self.wing_R.keyframe_insert("rotation_euler", frame=f)
            t += step
            k += 1

    def waddle(self, t0, t1, to):
        p0, p1 = V(self.root.location), V(to)
        diff = p1 - p0
        if diff.xy.length > 0.02:
            yaw = math.degrees(math.atan2(diff.x, -diff.y))
            self.root.rotation_euler = Euler((0, 0, math.radians(yaw)))
            self.root.keyframe_insert("rotation_euler", frame=fr(t0))
        steps = max(4, int(round((t1 - t0) / (B.beat_dur * 0.5))))
        for i in range(steps + 1):
            s = i / steps
            f = fr(lerp(t0, t1, s))
            self.root.location = lerp(p0, p1, ease(s))
            self.root.keyframe_insert("location", frame=f)
            roll = math.sin(i * math.pi) * 10.0 if 0 < i < steps else 0.0
            self.body.rotation_euler = Euler((0, math.radians(roll), 0))
            self.body.keyframe_insert("rotation_euler", frame=f)

    def hop(self, t, height=0.16, dur=0.55):
        """Playful animal hop with reactive contact shadow scaling."""
        base_z = self.height * 0.36
        poses = [
            (t, 0.0, 1.0),
            (t + dur * 0.18, -0.025, 1.08),
            (t + dur * 0.50, height, 0.65),
            (t + dur * 0.84, -0.025, 1.08),
            (t + dur, 0.0, 1.0),
        ]
        for tk, dz, sh_s in poses:
            f = fr(tk)
            self.body.location.z = base_z + dz
            self.body.keyframe_insert("location", frame=f)
            self.shadow.scale = V((sh_s, sh_s, 1.0))
            self.shadow.keyframe_insert("scale", frame=f)

    def flap(self, t0, t1):
        """Rapid cheerful wing flapping during [t0, t1]."""
        step = B.beat_dur * 0.25
        t, k = t0, 0
        while t <= t1 + 1e-4:
            f = fr(t)
            ang = 42.0 if k % 2 == 0 else -12.0
            self.wing_L.rotation_euler = Euler((0, math.radians(-ang), 0))
            self.wing_R.rotation_euler = Euler((0, math.radians(ang), 0))
            self.wing_L.keyframe_insert("rotation_euler", frame=f)
            self.wing_R.keyframe_insert("rotation_euler", frame=f)
            t += step
            k += 1
        fe = fr(t1 + 0.1)
        self.wing_L.rotation_euler = Euler((0, 0, 0))
        self.wing_R.rotation_euler = Euler((0, 0, 0))
        self.wing_L.keyframe_insert("rotation_euler", frame=fe)
        self.wing_R.keyframe_insert("rotation_euler", frame=fe)

    def wag(self, t0, t1):
        """Playful side-to-side body wiggle on the beat."""
        step = B.beat_dur * 0.5
        t, k = t0, 0
        while t <= t1 + 1e-4:
            f = fr(t)
            ang = 14.0 if k % 2 == 0 else -14.0
            self.body.rotation_euler = Euler((0, 0, math.radians(ang)))
            self.body.keyframe_insert("rotation_euler", frame=f)
            t += step
            k += 1
        self.body.rotation_euler = Euler((0, 0, 0))
        self.body.keyframe_insert("rotation_euler", frame=fr(t1 + 0.1))


def char(name, at=(0, 0, 0), yaw=0.0, **overrides):
    cfg = dict(CAST_META.get("chars", {}).get(name, {}))
    if not cfg:
        cfg = {
            "name": name, "kind": "human", "archetype": overrides.get("archetype", "toddler"),
            "skin": "#FFD6B8", "blush": "#FF9AA2", "eyes": "#2B6CB0",
            "hair": "jj_curl", "hair_color": "#5C3A21", "outfit_kind": "onesie",
            "outfit": "#2997FF", "trim": "#FFE135", "pants": "#2997FF", "shoes": "#FFFFFF", "motif": "star",
            "rig": {"height": 0.78, "head_r": 0.175, "cheek_w": 1.08, "torso_h": 0.22, "torso_r": 0.115,
                    "leg_h": 0.17, "limb_r": 0.038, "arm_len": 0.19, "eye_r": 0.036, "eye_sep": 0.068, "eye_y_frac": 0.43, "shoe_r": 0.048},
        }
    cfg.update(overrides)
    return KidsChar(name, cfg, at=at, yaw=yaw)


def animal(name, at=(0, 0, 0), yaw=0.0, **overrides):
    cfg = dict(CAST_META.get("animals", {}).get(name, {}))
    if not cfg:
        cfg = {"name": name, "kind": "animal", "species": overrides.get("species", "duckling"), "height": 0.42, "color": "#FFD426", "accent": "#FF8A2B"}
    cfg.update(overrides)
    return AnimalChar(name, cfg, at=at, yaw=yaw)


# ------------------------------------------------------------------ 6 Modular Toyetic 3D CoComelon Worlds

def set_playroom(origin=(0, 0, 0)):
    O = V(origin)
    grp = empty("set_playroom", at=O)
    # Warm pastel wood floor & pastel cream/sky walls with wainscoting
    rounded_box((14, 14, 0.12), O + V((0, 0, -0.12)), M("#F6DFC0", "pastel_wood"), bevel=0.01, name="play_floor")
    rounded_box((14, 0.25, 4.2), O + V((0, 4.2, 0)), M("#DCEFFF", "pastel_wood"), bevel=0.02, name="play_wall_back")
    rounded_box((14, 0.28, 1.05), O + V((0, 4.16, 0)), M("#FFFDF9", "pastel_wood"), bevel=0.02, name="play_wainscot_b")
    rounded_box((0.25, 14, 4.2), O + V((-5.6, 0, 0)), M("#FFE8EE", "pastel_wood"), bevel=0.02, name="play_wall_L")
    rounded_box((0.25, 14, 4.2), O + V((5.6, 0, 0)), M("#FFF5D9", "pastel_wood"), bevel=0.02, name="play_wall_R")

    # Colorful 3x3 Foam Playmat Tiles in the center
    tile_cols = ["#FF4B6E", "#FFD426", "#2997FF", "#30D158", "#FF8A2B", "#9B5DE5"]
    k = 0
    for ix in (-1, 0, 1):
        for iy in (-1, 0, 1):
            rounded_box((1.05, 1.05, 0.022), O + V((ix * 1.08, 0.4 + iy * 1.08, 0)), M(tile_cols[k % len(tile_cols)], "plush_fabric"), bevel=0.01, name=f"play_tile_{k}")
            k += 1

    # Sunny Window with Curtains on back wall
    rounded_box((2.1, 0.10, 1.65), O + V((0.0, 4.05, 1.35)), M("#9AE6FF", "toy_plastic", emit=0.45), bevel=0.03, name="play_win_glass")
    rounded_box((2.28, 0.14, 0.12), O + V((0.0, 4.03, 1.28)), M("#FFFFFF", "pastel_wood"), bevel=0.02, name="play_win_sill")
    for sx in (-1, 1):
        rounded_box((0.38, 0.16, 1.85), O + V((sx * 1.18, 3.98, 1.25)), M("#FFD426", "plush_fabric"), bevel=0.06, name=f"play_curtain_{sx}")

    # Stacked Toy Blocks & Bookshelf & Toy Train
    bcols = [("#FF3B4E", (-1.45, 0.85, 0.0)), ("#2997FF", (-1.14, 0.88, 0.0)), ("#FFD426", (-1.29, 0.86, 0.28))]
    for i, (col, pos) in enumerate(bcols):
        rounded_box((0.28, 0.28, 0.28), O + V(pos), M(col, "toy_plastic"), bevel=0.04, rot=(0, 0, i * 12 - 8), name=f"toy_block_{i}")

    rounded_box((2.2, 0.55, 1.55), O + V((-3.2, 3.7, 0)), M("#FFFDF9", "pastel_wood"), bevel=0.04, name="play_shelf")
    for i, bc in enumerate(("#FF4B6E", "#30D158", "#2997FF", "#FFD426")):
        rounded_box((0.36, 0.42, 0.36), O + V((-3.85 + i * 0.45, 3.62, 0.42)), M(bc, "toy_plastic"), bevel=0.03, name=f"shelf_bin_{i}")

    # Cute Toy Train on the right
    rounded_box((0.46, 0.26, 0.24), O + V((1.55, 0.9, 0.06)), M("#FF3B4E", "toy_plastic"), bevel=0.04, name="train_eng")
    rounded_cyl(0.08, 0.18, at=O + V((1.42, 0.9, 0.28)), mat=M("#FFD426", "toy_plastic"), name="train_stack")
    for wx in (1.38, 1.70):
        for wy in (0.76, 1.04):
            soft_ball(0.065, at=O + V((wx, wy, 0.065)), mat=M("#2D3748", "toy_plastic"), scale=(1.0, 0.4, 1.0), name="train_whl")

    return {"origin": O, "center": O + V((0, 0.35, 0)), "mat": O + V((0, 0.2, 0.022)), "blocks": O + V((-1.29, 0.86, 0.15)), "window": O + V((0, 3.8, 1.8))}


def set_bathroom(origin=(35, 0, 0)):
    O = V(origin)
    rounded_box((12, 12, 0.12), O + V((0, 0, -0.12)), M("#FFF9F0", "toy_plastic"), bevel=0.01, name="bath_floor")
    rounded_box((12, 0.25, 4.0), O + V((0, 3.4, 0)), M("#BCEEFF", "toy_plastic"), bevel=0.02, name="bath_wall_b")
    rounded_box((12, 0.28, 1.25), O + V((0, 3.36, 0)), M("#7AD9F5", "toy_plastic"), bevel=0.02, name="bath_tile_band")
    rounded_box((0.25, 12, 4.0), O + V((-4.8, 0, 0)), M("#D9F5FF", "toy_plastic"), bevel=0.02, name="bath_wall_L")

    # Kid-friendly Vanity Counter, Rounded Sink & Mirror
    rounded_box((2.1, 0.72, 0.76), O + V((0, 2.85, 0)), M("#FFFDF9", "pastel_wood"), bevel=0.05, name="bath_vanity")
    rounded_box((2.16, 0.78, 0.08), O + V((0, 2.85, 0.74)), M("#FFE169", "toy_plastic"), bevel=0.03, name="bath_counter")
    rounded_cyl(0.04, 0.22, at=O + V((0, 3.05, 0.82)), mat=M("#CBD5E0", "toy_plastic"), name="bath_faucet")
    rounded_box((1.55, 0.08, 1.25), O + V((0, 3.22, 1.08)), M("#E6FAFF", "glossy_eye", emit=0.20), bevel=0.05, name="bath_mirror")
    # Toothbrush Cup on Counter
    rounded_cyl(0.07, 0.16, at=O + V((0.55, 2.70, 0.82)), mat=M("#FF4B6E", "toy_plastic"), name="bath_cup")

    # Toddler Step-Stool right in front of vanity (so toddler stands slightly raised & visible!)
    rounded_box((0.76, 0.52, 0.16), O + V((0, 2.05, 0)), M("#30D158", "toy_plastic"), bevel=0.04, name="bath_stool")

    # Rounded Bubble Bathtub + Rubber Ducky on the side
    rounded_box((1.95, 1.05, 0.58), O + V((-2.5, 2.2, 0)), M("#FFFFFF", "toy_plastic"), bevel=0.14, name="bath_tub")
    soft_ball(0.11, at=O + V((-2.1, 2.0, 0.62)), mat=M("#FFD426", "toy_plastic"), name="tub_duck")

    return {"origin": O, "center": O + V((0, 1.65, 0)), "stool_top": O + V((0, 2.05, 0.16)), "sink": O + V((0, 2.75, 0.82)), "tub": O + V((-2.5, 2.2, 0.55))}


def set_playground(origin=(75, 0, 0)):
    O = V(origin)
    # Lush bright meadow + soft background rolling hills + puffy 3D clouds
    rounded_box((46, 46, 0.2), O + V((0, 0, -0.2)), M("#4CD964", "grass_bright"), bevel=0.02, name="park_lawn")
    rounded_box((9.0, 2.4, 0.025), O + V((0, 0.2, 0)), M("#FFE4B5", "pastel_wood"), bevel=0.01, name="park_path")

    soft_ball(14.0, at=O + V((-12, 24, -8.5)), mat=M("#63E275", "grass_bright"), scale=(1.5, 0.8, 0.72), name="park_hill_L")
    soft_ball(16.0, at=O + V((13, 27, -9.5)), mat=M("#52D165", "grass_bright"), scale=(1.6, 0.8, 0.72), name="park_hill_R")

    puffy_cloud(O + V((-7.5, 22, 7.2)), scale=1.25, name="park_cloud1")
    puffy_cloud(O + V((6.5, 24, 8.0)), scale=1.40, name="park_cloud2")
    puffy_cloud(O + V((0.5, 26, 6.5)), scale=1.05, name="park_cloud3")

    # White Picket Fence across back of lawn
    for ix in range(-12, 13):
        rounded_box((0.12, 0.05, 0.78), O + V((ix * 0.65, 7.5, 0)), M("#FFFDF9", "pastel_wood"), bevel=0.02, name=f"picket_{ix}")
    rounded_box((16.2, 0.06, 0.08), O + V((0, 7.53, 0.52)), M("#FFFDF9", "pastel_wood"), bevel=0.02, name="fence_rail")

    # Colorful Toddler Slide on Left
    rounded_box((0.95, 0.95, 1.15), O + V((-2.8, 3.2, 0)), M("#2997FF", "toy_plastic"), bevel=0.06, name="slide_tower")
    rounded_box((0.75, 2.15, 0.12), O + V((-1.95, 2.6, 0.55)), M("#FFD426", "toy_plastic"), bevel=0.04, rot=(28, 0, -55), name="slide_chute")

    # Swing Frame & Duck Pond on Right
    for sx in (-1, 1):
        rounded_cyl(0.06, 2.1, at=O + V((2.6 + sx * 0.85, 3.8, 0)), mat=M("#FF3B4E", "toy_plastic"), name=f"swing_post_{sx}")
    rounded_box((1.9, 0.12, 0.12), O + V((2.6, 3.8, 2.05)), M("#FF3B4E", "toy_plastic"), bevel=0.03, name="swing_bar")
    rounded_box((0.48, 0.24, 0.06), O + V((2.6, 3.8, 0.58)), M("#FFD426", "toy_plastic"), bevel=0.02, name="swing_seat")

    soft_ball(1.85, at=O + V((3.6, 0.8, -0.18)), mat=M("#34B3FF", "water_pond"), scale=(1.25, 0.92, 0.12), name="duck_pond")

    # Rounded Lollipop Trees & Daisy Clusters
    for i, pos in enumerate(((-5.2, 6.2, 0), (-1.4, 8.6, 0), (4.8, 6.6, 0), (7.2, 4.0, 0))):
        lollipop_tree(O + V(pos), scale=1.05 + (i % 2) * 0.15, name=f"park_tree_{i}")

    rng = random.Random(19)
    fcols = ("#FFE135", "#FF5E7E", "#FFFFFF")
    for i in range(18):
        fx = rng.uniform(-5.5, 5.5)
        fy = rng.uniform(1.6, 6.5)
        soft_ball(0.075, at=O + V((fx, fy, 0.04)), mat=M(fcols[i % 3], "toy_plastic"), scale=(1.2, 1.2, 0.5), name=f"daisy_{i}")

    return {"origin": O, "center": O + V((0, 0.5, 0)), "slide_foot": O + V((-1.2, 1.8, 0)), "pond": O + V((2.2, 0.8, 0)), "swing": O + V((2.6, 2.8, 0))}


def set_kitchen(origin=(120, 0, 0)):
    O = V(origin)
    rounded_box((12, 12, 0.12), O + V((0, 0, -0.12)), M("#FCE8C8", "pastel_wood"), bevel=0.01, name="kit_floor")
    rounded_box((12, 0.25, 4.0), O + V((0, 3.8, 0)), M("#FFF3D6", "pastel_wood"), bevel=0.02, name="kit_wall")
    rounded_box((4.4, 0.75, 0.88), O + V((0, 3.3, 0)), M("#7EE081", "pastel_wood"), bevel=0.04, name="kit_cabinets")
    rounded_box((1.8, 1.1, 0.68), O + V((0, 1.3, 0)), M("#FFFDF9", "pastel_wood"), bevel=0.06, name="kit_table")
    # Colorful 3D Fruit Bowl
    soft_ball(0.24, at=O + V((0, 1.3, 0.72)), mat=M("#2997FF", "toy_plastic"), scale=(1.2, 1.2, 0.5), name="fruit_bowl")
    soft_ball(0.08, at=O + V((-0.08, 1.28, 0.80)), mat=M("#FF3B4E", "toy_plastic"), name="apple")
    soft_ball(0.08, at=O + V((0.09, 1.32, 0.80)), mat=M("#FF8A2B", "toy_plastic"), name="orange")
    return {"origin": O, "table": O + V((0, 1.3, 0.70)), "front": O + V((0, 0.3, 0))}


def set_classroom(origin=(160, 0, 0)):
    O = V(origin)
    rounded_box((14, 14, 0.12), O + V((0, 0, -0.12)), M("#F7E5C8", "pastel_wood"), bevel=0.01, name="cls_floor")
    rounded_box((14, 0.25, 4.2), O + V((0, 4.0, 0)), M("#E5F6FF", "pastel_wood"), bevel=0.02, name="cls_wall")
    disc_plane(r=2.2, at=O + V((0, 1.0, 0.008)), mat=M("#FFD426", "plush_fabric"), name="cls_rug")
    rounded_box((1.9, 0.12, 1.25), O + V((0, 3.7, 1.1)), M("#2F6B4F", "pastel_wood"), bevel=0.04, name="cls_board")
    return {"origin": O, "center": O + V((0, 0.8, 0))}


def set_school_bus(origin=(200, 0, 0)):
    O = V(origin)
    rounded_box((36, 30, 0.15), O + V((0, 0, -0.15)), M("#52D165", "grass_bright"), bevel=0.01, name="bus_grass")
    rounded_box((36, 4.5, 0.03), O + V((0, 1.8, 0)), M("#9AA5B4", "pastel_wood"), bevel=0.01, name="bus_road")
    bus = empty("yellow_school_bus", at=O + V((0, 1.8, 0)))
    rounded_box((3.8, 1.55, 1.65), (0, 0, 0.32), M("#FFD426", "toy_plastic"), bevel=0.18, parent=bus, name="bus_body")
    rounded_box((0.95, 1.48, 0.92), (-2.1, 0, 0.32), M("#FFD426", "toy_plastic"), bevel=0.16, parent=bus, name="bus_nose")
    rounded_box((3.2, 1.59, 0.55), (0.1, 0, 1.15), M("#BCEEFF", "glossy_eye"), bevel=0.06, parent=bus, name="bus_windows")
    wheels = []
    for wx in (-1.45, 1.25):
        for wy in (-0.78, 0.78):
            whl = soft_ball(0.34, at=(wx, wy, 0.34), mat=M("#2D3748", "toy_plastic"), scale=(1.0, 0.38, 1.0), parent=bus, name="bus_wheel")
            wheels.append(whl)
    lollipop_tree(O + V((-4.5, 5.8, 0)), scale=1.2, name="bus_tree1")
    lollipop_tree(O + V((4.5, 5.8, 0)), scale=1.15, name="bus_tree2")
    return {"origin": O, "bus": bus, "wheels": wheels, "sidewalk": O + V((0, -0.8, 0))}


def animate_bus(bus_set, t0, t1, x0=3.5, x1=-1.5):
    bus = bus_set["bus"]
    O = bus_set["origin"]
    f0, f1 = fr(t0), fr(t1)
    bus.location = O + V((x0, 1.8, 0))
    bus.keyframe_insert("location", frame=f0)
    bus.location = O + V((x1, 1.8, 0))
    bus.keyframe_insert("location", frame=f1)
    for w in bus_set["wheels"]:
        w.rotation_euler = Euler((0, 0, 0))
        w.keyframe_insert("rotation_euler", frame=f0)
        w.rotation_euler = Euler((0, math.radians(-720), 0))
        w.keyframe_insert("rotation_euler", frame=f1)


# ------------------------------------------------------------------ 3D Educational & Musical Pop-Up Rewards

def bubble_stream(at, t0, t1, count=12):
    rng = random.Random(int(t0 * 100) + count)
    base = V(at)
    m = M("#D6F8FF", "bubble", alpha=0.35)
    for i in range(count):
        ts = lerp(t0, max(t0 + 0.2, t1 - 0.8), i / max(1, count - 1))
        te = min(t1 + 0.4, ts + rng.uniform(1.1, 1.9))
        r = rng.uniform(0.035, 0.075)
        p0 = base + V((rng.uniform(-0.35, 0.35), rng.uniform(-0.25, 0.25), rng.uniform(0.0, 0.2)))
        p1 = p0 + V((rng.uniform(-0.25, 0.25), rng.uniform(-0.15, 0.15), rng.uniform(0.55, 1.05)))
        b = soft_ball(r=r, at=p0, mat=m, u=16, v=12, name=f"bubble_{i}")
        _try(b, "visible_shadow", False)
        b.scale = V((0.01, 0.01, 0.01))
        b.keyframe_insert("scale", frame=max(1, fr(ts) - 1))
        b.scale = V((1, 1, 1))
        b.keyframe_insert("scale", frame=fr(ts + 0.12))
        b.location = p0
        b.keyframe_insert("location", frame=fr(ts))
        b.location = p1
        b.keyframe_insert("location", frame=fr(te))
        b.scale = V((1.25, 1.25, 1.25))
        b.keyframe_insert("scale", frame=fr(te - 0.04))
        b.scale = V((0.001, 0.001, 0.001))
        b.keyframe_insert("scale", frame=fr(te))


def floating_notes(at, t0, t1, count=6):
    cols = ["#FF3B4E", "#FFD426", "#2997FF", "#30D158", "#9B5DE5"]
    base = V(at)
    for i in range(count):
        mat = M(cols[i % len(cols)], "toy_plastic", emit=0.22)
        ts = lerp(t0, max(t0 + 0.1, t1 - 0.9), i / max(1, count - 1))
        te = min(t1 + 0.3, ts + 1.4)
        ang = (i / max(1, count)) * math.tau
        p0 = base + V((math.cos(ang) * 0.45, math.sin(ang) * 0.25, 0.1))
        p1 = p0 + V((math.cos(ang) * 0.22, 0.0, 0.72))
        n_grp = empty(f"note_{i}", at=p0)
        soft_ball(0.055, at=(0, 0, 0), mat=mat, scale=(1.2, 0.7, 0.9), parent=n_grp, name=f"note_hd_{i}")
        rounded_box((0.018, 0.018, 0.18), (0.045, 0, 0), mat, bevel=0.004, parent=n_grp, name=f"note_st_{i}")
        rounded_box((0.09, 0.018, 0.032), (0.08, 0, 0.15), mat, bevel=0.004, rot=(0, 15, 0), parent=n_grp, name=f"note_fl_{i}")
        n_grp.scale = V((0.001, 0.001, 0.001))
        n_grp.keyframe_insert("scale", frame=max(1, fr(ts) - 1))
        n_grp.scale = V((1.1, 1.1, 1.1))
        n_grp.keyframe_insert("scale", frame=fr(ts + 0.15))
        n_grp.location = p0
        n_grp.keyframe_insert("location", frame=fr(ts))
        n_grp.location = p1
        n_grp.keyframe_insert("location", frame=fr(te))
        n_grp.scale = V((0.001, 0.001, 0.001))
        n_grp.keyframe_insert("scale", frame=fr(te))


def star_burst(at, t, count=8):
    base = V(at)
    mat = M("#FFE135", "toy_plastic", emit=0.45)
    for i in range(count):
        ang = i * math.tau / count
        p1 = base + V((math.cos(ang) * 0.62, math.sin(ang) * 0.20, math.sin(ang) * 0.52 + 0.25))
        st = star_3d(r_outer=0.09, r_inner=0.042, depth=0.025, at=base, mat=mat, name=f"burst_star_{i}")
        st.scale = V((0.001, 0.001, 0.001))
        st.keyframe_insert("scale", frame=max(1, fr(t) - 1))
        st.location = base
        st.keyframe_insert("location", frame=fr(t))
        st.scale = V((1.2, 1.2, 1.2))
        st.keyframe_insert("scale", frame=fr(t + 0.16))
        st.location = p1
        st.rotation_euler = Euler((0, math.radians(180), 0))
        st.keyframe_insert("location", frame=fr(t + 0.65))
        st.keyframe_insert("rotation_euler", frame=fr(t + 0.65))
        st.scale = V((0.001, 0.001, 0.001))
        st.keyframe_insert("scale", frame=fr(t + 0.72))


def learning_badge_3d(text, at, t0, t1, color="#FF3B4E"):
    """Oversized rounded 3D educational letter/number tile ('A', '1', 'GO') with bounce pop-in and gentle bob."""
    base = V(at)
    grp = empty(f"badge_{text}_{fr(t0)}", at=base)
    _bw = 0.46 * max(1.0, len(str(text)) / 2.4)
    rounded_box((_bw, 0.10, 0.46), (0, 0, -0.23), M(color, "toy_plastic"), bevel=0.06, parent=grp, name=f"badge_tile_{text}")

    txt_curve = bpy.data.curves.new(f"badge_txt_{text}", type="FONT")
    txt_curve.body = str(text)
    txt_curve.extrude = 0.03
    txt_curve.bevel_depth = 0.008
    txt_curve.align_x = "CENTER"
    txt_curve.align_y = "CENTER"
    txt_curve.size = 0.30 if len(str(text)) <= 2 else 0.66 / len(str(text))
    txt_ob = bpy.data.objects.new(f"badge_glyph_{text}", txt_curve)
    bpy.context.scene.collection.objects.link(txt_ob)
    txt_ob.parent = grp
    txt_ob.location = V((0, -0.06, 0))
    txt_ob.rotation_euler = Euler((math.radians(90.0), 0, 0))
    txt_ob.data.materials.append(M("#FFFFFF", "toy_plastic", emit=0.25))

    grp.scale = V((0.001, 0.001, 0.001))
    grp.keyframe_insert("scale", frame=max(1, fr(t0) - 1))
    grp.scale = V((1.18, 1.18, 1.18))
    grp.keyframe_insert("scale", frame=fr(t0 + 0.16))
    grp.scale = V((1.0, 1.0, 1.0))
    grp.keyframe_insert("scale", frame=fr(t0 + 0.28))

    t = t0 + 0.35
    k = 0
    while t < t1 - 0.18:
        dz = 0.04 if k % 2 == 0 else -0.02
        grp.location = base + V((0, 0, dz))
        grp.keyframe_insert("location", frame=fr(t))
        t += B.beat_dur
        k += 1

    grp.scale = V((1.0, 1.0, 1.0))
    grp.keyframe_insert("scale", frame=fr(max(t0 + 0.3, t1 - 0.14)))
    grp.scale = V((0.001, 0.001, 0.001))
    grp.keyframe_insert("scale", frame=fr(t1))
    return grp


# ------------------------------------------------------------------ Beat-Locked Toddler Eye-Level Camera

def _cam_transform(target, yaw_deg, pitch_deg, dist, sway_off=0.0):
    tgt = V(target)
    yr = math.radians(yaw_deg) + sway_off
    pr = math.radians(pitch_deg)
    # At yaw=0, camera stands at -Y looking +Y (directly facing char(..., yaw=0) whose face points -Y!)
    offset = Vector((
        math.sin(yr) * math.cos(pr) * dist,
        -math.cos(yr) * math.cos(pr) * dist,
        math.sin(pr) * dist,
    ))
    pos = tgt + offset
    direction = (tgt - pos).normalized()
    rot = direction.to_track_quat("-Z", "Y").to_euler()
    return pos, rot, (tgt - pos).length


def shot(
    t0, t1,
    target=(0, 0, 0.48), target_to=None,
    yaw=0.0, yaw_to=None,
    pitch=6.0, pitch_to=None,
    dist=2.35, dist_to=None,
    lens=40.0, lens_to=None,
    sway=0.015,
    look_name=None,
):
    """Add one continuous, gently moving toddler-eye-level camera shot over [t0, t1] with a clean hard cut at t0."""
    if look_name:
        look(look_name, at=t0)

    tgt1 = V(target if target_to is None else target_to)
    y1 = (yaw + 6.0) if (yaw_to is None and dist_to is None and target_to is None) else (yaw if yaw_to is None else yaw_to)
    p1 = pitch if pitch_to is None else pitch_to
    d1 = dist if dist_to is None else dist_to
    l1 = lens if lens_to is None else lens_to

    # Auto-widen camera distance slightly in 9:16 portrait mode so side characters stay comfortably inside frame!
    aspect_scale = 1.28 if B.aspect == "9:16" else 1.0
    d0_eff, d1_eff = dist * aspect_scale, d1 * aspect_scale

    rec = {
        "i": len(_SHOTS), "t0": float(t0), "t1": float(t1),
        "target0": V(target), "target1": tgt1,
        "yaw0": float(yaw), "yaw1": float(y1),
        "pitch0": float(pitch), "pitch1": float(p1),
        "dist0": float(d0_eff), "dist1": float(d1_eff),
        "lens0": float(lens), "lens1": float(l1),
        "sway": float(sway),
    }
    _SHOTS.append(rec)
    return rec


def shot_list():
    return list(_SHOTS)


def finalize():
    """Bake per-frame camera keyframes across all shots so cuts are razor-clean 1-frame transitions with zero overshoot."""
    sc = bpy.context.scene
    cam = sc.camera
    if not _SHOTS:
        shot(0.0, max(B.dur, T.dur), target=(0, 0, 0.5), yaw=0, yaw_to=12, dist=2.6)

    shots_sorted = sorted(_SHOTS, key=lambda s: s["t0"])
    for f in range(sc.frame_start, sc.frame_end + 1):
        t = (f - 1) / FPS
        active = shots_sorted[-1]
        for sh in shots_sorted:
            if sh["t0"] - 1e-5 <= t < sh["t1"] - 1e-5:
                active = sh
                break
            if t < sh["t0"]:
                active = sh
                break
        span = max(1e-4, active["t1"] - active["t0"])
        u = ease((t - active["t0"]) / span, "inout")
        tgt = lerp(active["target0"], active["target1"], u)
        yw = lerp(active["yaw0"], active["yaw1"], u)
        pt = lerp(active["pitch0"], active["pitch1"], u)
        ds = lerp(active["dist0"], active["dist1"], u)
        ln = lerp(active["lens0"], active["lens1"], u)
        sw = active["sway"] * math.sin(2.0 * math.pi * (t / B.bar_dur))
        pos, rot, focus_d = _cam_transform(tgt, yw, pt, ds, sway_off=sw)

        cam.location = pos
        cam.rotation_euler = rot
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        cam.data.lens = ln
        cam.data.dof.focus_distance = focus_d
        cam.data.keyframe_insert("lens", frame=f)
        cam.data.dof.keyframe_insert("focus_distance", frame=f)

    _set_interp(cam, "LINEAR")
    _set_interp(cam.data, "LINEAR")


def check_framing_at(sc, f, label=""):
    """Project visible characters into camera [0..1] screen coords (y=0 top, y=1 bottom) to flag cropped chibi heads!"""
    from bpy_extras.object_utils import world_to_camera_view
    sc.frame_set(f)
    bpy.context.view_layer.update()
    cam = sc.camera
    warnings = []
    for c in _CHARS:
        feet_w = c.root.matrix_world.translation
        head_w = feet_w + Vector((0, 0, c.height + 0.04))
        cf = world_to_camera_view(sc, cam, feet_w)
        ch = world_to_camera_view(sc, cam, head_w)
        if cf.z <= 0 or ch.z <= 0:
            continue
        fx, fy = cf.x, 1.0 - cf.y
        hx, hy = ch.x, 1.0 - ch.y
        if -0.15 < hx < 1.15 and -0.25 < hy < 1.15:
            status = "OK"
            if hy < 0.04:
                status = "WARN_HEAD_CROPPED_TOP"
                warnings.append(f"{label}: {c.name} head top cropped (hy={hy:.2f} < 0.04) -> increase dist or lower target.z")
            elif hx < 0.05 or hx > 0.95:
                status = "WARN_EDGE_CLIP"
                warnings.append(f"{label}: {c.name} near side edge (hx={hx:.2f})")
            print(f"[framing] {label} {c.name:<10} head=({hx:5.2f}, {hy:5.2f}) feet=({fx:5.2f}, {fy:5.2f}) dist={ch.z:4.2f}m [{status}]")
    return warnings
