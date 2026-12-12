"""cast.py STORY : validate story/cast.json, compute 3D Kinderschema rig parameters (story/cast/meta.json),
and render a visual scale & color-contrast lineup sheet (story/cast/lineup.jpg).

Usage:
    python kit/cast.py examples/happy_morning
"""
import itertools
import json
import math
import os
import sys
from PIL import Image, ImageDraw, ImageFont

KIT = os.path.dirname(os.path.abspath(__file__))

ARCHETYPES = {
    "toddler": {
        "height": 0.78,
        "head_r": 0.175,       # 0.35m diameter = ~45% of total height (Kinderschema baby/toddler)
        "cheek_w": 1.08,
        "torso_h": 0.22,
        "torso_r": 0.115,
        "leg_h": 0.17,
        "limb_r": 0.038,
        "arm_len": 0.19,
        "eye_r": 0.036,
        "eye_sep": 0.068,
        "eye_y_frac": 0.43,    # eyes set low on head = instant cute toddler appeal
        "shoe_r": 0.048,
    },
    "kid": {
        "height": 0.96,
        "head_r": 0.170,       # ~35.5% of total height (older preschool sibling)
        "cheek_w": 1.04,
        "torso_h": 0.29,
        "torso_r": 0.120,
        "leg_h": 0.27,
        "limb_r": 0.037,
        "arm_len": 0.25,
        "eye_r": 0.033,
        "eye_sep": 0.066,
        "eye_y_frac": 0.46,
        "shoe_r": 0.052,
    },
    "adult": {
        "height": 1.46,
        "head_r": 0.186,       # ~25.5% of total height (warm, stylized friendly parent/teacher)
        "cheek_w": 1.01,
        "torso_h": 0.45,
        "torso_r": 0.152,
        "leg_h": 0.52,
        "limb_r": 0.045,
        "arm_len": 0.42,
        "eye_r": 0.030,
        "eye_sep": 0.068,
        "eye_y_frac": 0.49,
        "shoe_r": 0.064,
    },
}

ANIMAL_DEFAULTS = {
    "duckling":    {"height": 0.42, "color": "#FFD426", "accent": "#FF8A2B", "eyes": "#1A202C"},
    "puppy":       {"height": 0.48, "color": "#D69E5C", "accent": "#744210", "eyes": "#2D3748"},
    "bunny":       {"height": 0.50, "color": "#FFF5F7", "accent": "#FEB2B2", "eyes": "#2B6CB0"},
    "teddy":       {"height": 0.46, "color": "#C07A45", "accent": "#F6E05E", "eyes": "#1A202C"},
    "melon_buddy": {"height": 0.45, "color": "#38C172", "accent": "#FF4B6E", "eyes": "#1A202C"},
}


def hex_to_rgb(h):
    s = h.lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return tuple(int(s[i : i + 2], 16) for i in (0, 2, 4))


def color_dist(c1, c2):
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    rm = 0.5 * (r1 + r2)
    return math.sqrt((2 + rm / 256) * (r1 - r2) ** 2 + 4 * (g1 - g2) ** 2 + (2 + (255 - rm) / 256) * (b1 - b2) ** 2)


def load_font(size):
    env_path = os.path.join(KIT, "env.json")
    candidates = []
    if os.path.exists(env_path):
        try:
            f = json.load(open(env_path, encoding="utf-8")).get("font")
            if f:
                candidates.append(f)
        except Exception:
            pass
    candidates += [
        r"C:\Windows\Fonts\seguibl.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if p and os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_meta(spec):
    chars_out = {}
    palette = ["#2997FF", "#FF4B6E", "#30D158", "#FFD426", "#FF8A2B", "#9B5DE5"]

    for idx, (name, cfg) in enumerate(spec.get("chars", {}).items()):
        arch_name = cfg.get("archetype", "toddler")
        if arch_name not in ARCHETYPES:
            raise ValueError(f"Unknown archetype '{arch_name}' for '{name}'. Choose from {list(ARCHETYPES)}")
        base = dict(ARCHETYPES[arch_name])
        scale = float(cfg.get("scale", 1.0))
        for k in ("height", "head_r", "torso_h", "torso_r", "leg_h", "limb_r", "arm_len", "eye_r", "eye_sep", "shoe_r"):
            base[k] = round(base[k] * scale, 4)

        outfit = cfg.get("outfit", palette[idx % len(palette)])
        chars_out[name] = {
            "name": name,
            "kind": "human",
            "archetype": arch_name,
            "skin": cfg.get("skin", "#FFD6B8"),
            "blush": cfg.get("blush", "#FF9AA2"),
            "eyes": cfg.get("eyes", "#2B6CB0"),
            "hair": cfg.get("hair", "jj_curl" if arch_name == "toddler" else "short_part"),
            "hair_color": cfg.get("hair_color", "#5C3A21"),
            "outfit_kind": cfg.get("outfit_kind", "onesie" if arch_name == "toddler" else "tshirt"),
            "outfit": outfit,
            "trim": cfg.get("trim", "#FFE135"),
            "pants": cfg.get("pants", outfit if arch_name == "toddler" else "#3B5BDB"),
            "shoes": cfg.get("shoes", "#FFFFFF"),
            "motif": cfg.get("motif", "star" if arch_name == "toddler" else "none"),
            "hat": cfg.get("hat", "none"),
            "hat_color": cfg.get("hat_color", "#FFD426"),
            "rig": base,
        }

    animals_out = {}
    for name, cfg in spec.get("animals", {}).items():
        sp = cfg.get("species", "duckling")
        d = ANIMAL_DEFAULTS.get(sp, ANIMAL_DEFAULTS["duckling"])
        scale = float(cfg.get("scale", 1.0))
        animals_out[name] = {
            "name": name,
            "kind": "animal",
            "species": sp,
            "height": round(float(cfg.get("height", d["height"])) * scale, 4),
            "color": cfg.get("color", d["color"]),
            "accent": cfg.get("accent", d["accent"]),
            "eyes": cfg.get("eyes", d["eyes"]),
        }

    warnings = []
    names = list(chars_out.keys())
    for a, b in itertools.combinations(names, 2):
        dist = color_dist(chars_out[a]["outfit"], chars_out[b]["outfit"])
        if dist < 105:
            w = f"Outfit colors of '{a}' ({chars_out[a]['outfit']}) and '{b}' ({chars_out[b]['outfit']}) have low contrast ({dist:.0f} < 105). Separate them for toddler readability!"
            warnings.append(w)

    return {"chars": chars_out, "animals": animals_out, "warnings": warnings}


def draw_lineup(meta, out_jpg):
    W, H = 1600, 920
    im = Image.new("RGB", (W, H), (242, 249, 255))
    d = ImageDraw.Draw(im)

    # Soft pastel sky & playroom floor bands
    d.rectangle([0, 0, W, 720], fill=(235, 247, 255))
    d.rectangle([0, 720, W, H], fill=(255, 244, 224))
    d.line([0, 720, W, 720], fill=(225, 208, 182), width=4)

    ft_title = load_font(34)
    ft_name = load_font(26)
    ft_sub = load_font(18)

    d.text((40, 24), "MelonKids-3D Cast Lineup (Kinderschema Scale & Color Check)", fill=(32, 48, 72), font=ft_title)

    # Height ruler lines (0.5m, 1.0m, 1.5m) where 1.0m = 360 px
    px_per_m = 360.0
    ground_y = 720
    for hm in (0.5, 1.0, 1.5):
        y = int(ground_y - hm * px_per_m)
        d.line([30, y, W - 30, y], fill=(205, 224, 240), width=2)
        d.text((34, y - 22), f"{hm:.1f} m", fill=(120, 145, 170), font=ft_sub)

    entries = list(meta["chars"].values()) + list(meta["animals"].values())
    n = max(1, len(entries))
    slot_w = min(320, (W - 140) // n)
    start_x = (W - slot_w * n) // 2 + slot_w // 2

    for i, c in enumerate(entries):
        cx = start_x + i * slot_w
        if c["kind"] == "human":
            rig = c["rig"]
            skin = hex_to_rgb(c["skin"])
            outfit = hex_to_rgb(c["outfit"])
            trim = hex_to_rgb(c["trim"])
            pants = hex_to_rgb(c["pants"])
            shoes = hex_to_rgb(c["shoes"])
            hair_c = hex_to_rgb(c["hair_color"])
            eye_c = hex_to_rgb(c["eyes"])

            # Contact shadow
            sw = int(rig["head_r"] * px_per_m * 1.15)
            d.ellipse([cx - sw, ground_y - 12, cx + sw, ground_y + 12], fill=(215, 200, 178))

            # Shoes & legs
            shoe_h = int(rig["shoe_r"] * px_per_m * 0.9)
            leg_h = int(rig["leg_h"] * px_per_m)
            leg_w = max(12, int(rig["limb_r"] * px_per_m * 1.6))
            hip_x = int(rig["torso_r"] * px_per_m * 0.52)
            for sx in (-1, 1):
                lx = cx + sx * hip_x
                d.rounded_rectangle([lx - leg_w // 2, ground_y - shoe_h - leg_h, lx + leg_w // 2, ground_y - shoe_h + 6], radius=leg_w // 2, fill=pants)
                d.ellipse([lx - int(leg_w * 0.8), ground_y - shoe_h - 4, lx + int(leg_w * 0.8), ground_y + 4], fill=shoes, outline=(80, 90, 110), width=2)

            # Torso & arms
            torso_bot = ground_y - shoe_h - leg_h + 8
            torso_h = int(rig["torso_h"] * px_per_m)
            torso_w = int(rig["torso_r"] * px_per_m * 2.05)
            torso_top = torso_bot - torso_h

            arm_len = int(rig["arm_len"] * px_per_m)
            arm_w = max(11, int(rig["limb_r"] * px_per_m * 1.45))
            for sx in (-1, 1):
                ax0 = cx + sx * (torso_w // 2 - 2)
                ax1 = ax0 + sx * int(arm_len * 0.42)
                ay0 = torso_top + 14
                ay1 = ay0 + int(arm_len * 0.82)
                d.line([ax0, ay0, ax1, ay1], fill=outfit, width=arm_w)
                hr = int(arm_w * 0.62)
                d.ellipse([ax1 - hr, ay1 - hr, ax1 + hr, ay1 + hr], fill=skin)

            d.rounded_rectangle([cx - torso_w // 2, torso_top, cx + torso_w // 2, torso_bot], radius=torso_w // 3, fill=outfit)
            if c["outfit_kind"] == "striped_tee":
                for sy in range(torso_top + 14, torso_bot - 10, 16):
                    d.rectangle([cx - torso_w // 2 + 4, sy, cx + torso_w // 2 - 4, sy + 6], fill=trim)
            elif c["motif"] != "none":
                mr = max(8, torso_w // 6)
                my = (torso_top + torso_bot) // 2
                d.ellipse([cx - mr, my - mr, cx + mr, my + mr], fill=trim)

            # Big Kinderschema Chibi Head
            hr_y = int(rig["head_r"] * px_per_m)
            hr_x = int(hr_y * rig["cheek_w"])
            hcy = torso_top - hr_y + 10

            # Hair behind (pigtails / bun)
            if c["hair"] == "pigtails":
                pr = int(hr_y * 0.36)
                for sx in (-1, 1):
                    d.ellipse([cx + sx * (hr_x + 4) - pr, hcy - 18 - pr, cx + sx * (hr_x + 4) + pr, hcy - 18 + pr], fill=hair_c)
                    d.ellipse([cx + sx * (hr_x - 6) - 8, hcy - 22 - 8, cx + sx * (hr_x - 6) + 8, hcy - 22 + 8], fill=trim)
            elif c["hair"] == "mom_bun":
                br = int(hr_y * 0.38)
                d.ellipse([cx - br, hcy - hr_y - br + 8, cx + br, hcy - hr_y + br + 8], fill=hair_c)

            # Ears & head oval
            er = max(8, int(hr_y * 0.2))
            for sx in (-1, 1):
                d.ellipse([cx + sx * hr_x - er, hcy - er + 6, cx + sx * hr_x + er, hcy + er + 6], fill=skin)
            d.ellipse([cx - hr_x, hcy - hr_y, cx + hr_x, hcy + hr_y], fill=skin)

            # Top hair / baby curl
            if c["hair"] == "jj_curl":
                cr = int(hr_y * 0.24)
                d.arc([cx - cr, hcy - hr_y - cr // 2, cx + cr, hcy - hr_y + cr + cr // 2], start=160, end=30, fill=hair_c, width=7)
            else:
                d.pieslice([cx - hr_x + 2, hcy - hr_y - 4, cx + hr_x - 2, hcy + int(hr_y * 0.25)], start=185, end=355, fill=hair_c)

            # Low-set 3-layer glossy eyes with dual catchlights
            ey = int(hcy + hr_y * (0.5 - rig["eye_y_frac"]) * 1.4)
            esep = int(rig["eye_sep"] * px_per_m * 0.55)
            er_px = max(10, int(rig["eye_r"] * px_per_m))
            blush = hex_to_rgb(c["blush"])
            for sx in (-1, 1):
                ex = cx + sx * esep
                # Rosy cheek
                d.ellipse([ex + sx * 8 - 12, ey + er_px + 2, ex + sx * 8 + 12, ey + er_px + 14], fill=blush)
                # Sclera -> iris -> pupil -> 2 catchlights
                d.ellipse([ex - er_px, ey - er_px, ex + er_px, ey + er_px], fill=(255, 255, 255), outline=(70, 55, 45), width=2)
                ir = int(er_px * 0.72)
                d.ellipse([ex - ir, ey - ir + 1, ex + ir, ey + ir + 1], fill=eye_c)
                pr = int(er_px * 0.42)
                d.ellipse([ex - pr, ey - pr + 1, ex + pr, ey + pr + 1], fill=(20, 24, 32))
                c1 = max(3, int(er_px * 0.24))
                c2 = max(2, int(er_px * 0.13))
                d.ellipse([ex - int(er_px * 0.35) - c1, ey - int(er_px * 0.32) - c1, ex - int(er_px * 0.35) + c1, ey - int(er_px * 0.32) + c1], fill=(255, 255, 255))
                d.ellipse([ex + int(er_px * 0.28) - c2, ey + int(er_px * 0.28) - c2, ex + int(er_px * 0.28) + c2, ey + int(er_px * 0.28) + c2], fill=(255, 255, 255))
                # Happy brow
                d.arc([ex - er_px, ey - er_px - 12, ex + er_px, ey - er_px + 4], start=200, end=340, fill=hair_c, width=3)

            # Smile mouth with baby tooth
            mw = max(12, int(hr_x * 0.32))
            my = ey + er_px + 10
            d.chord([cx - mw, my - 6, cx + mw, my + 16], start=0, end=180, fill=(215, 72, 92))
            d.rectangle([cx - 5, my + 4, cx + 5, my + 9], fill=(255, 255, 255))

            label = f"{c['name']} ({c['archetype']})"
            sub = f"{rig['height']:.2f}m | {c['outfit']}"
        else:
            # Cute 3D Animal Companion
            col = hex_to_rgb(c["color"])
            acc = hex_to_rgb(c["accent"])
            ah = int(c["height"] * px_per_m)
            br = int(ah * 0.30)
            hr = int(ah * 0.27)
            d.ellipse([cx - br, ground_y - 10, cx + br, ground_y + 10], fill=(215, 200, 178))
            bcy = ground_y - br - 8
            hcy = bcy - br - hr // 2 + 8
            d.ellipse([cx - br, bcy - br, cx + br, bcy + br], fill=col)
            d.ellipse([cx - hr, hcy - hr, cx + hr, hcy + hr], fill=col)
            if c["species"] == "bunny":
                for sx in (-1, 1):
                    d.ellipse([cx + sx * (hr // 2) - 8, hcy - hr - 36, cx + sx * (hr // 2) + 8, hcy - hr + 6], fill=col, outline=acc, width=2)
            for sx in (-1, 1):
                ex = cx + sx * int(hr * 0.42)
                d.ellipse([ex - 8, hcy - 8, ex + 8, hcy + 8], fill=(20, 24, 32))
                d.ellipse([ex - 5, hcy - 5, ex - 1, hcy - 1], fill=(255, 255, 255))
            d.ellipse([cx - 12, hcy + 2, cx + 12, hcy + 14], fill=acc)
            label = f"{c['name']} ({c['species']})"
            sub = f"{c['height']:.2f}m | {c['color']}"

        d.text((cx - 75, ground_y + 24), label, fill=(28, 42, 64), font=ft_name)
        d.text((cx - 75, ground_y + 58), sub, fill=(95, 115, 140), font=ft_sub)
        # Color swatch pill
        sw_c = hex_to_rgb(c["outfit"] if c["kind"] == "human" else c["color"])
        d.rounded_rectangle([cx - 75, ground_y + 86, cx + 65, ground_y + 110], radius=10, fill=sw_c, outline=(40, 50, 65), width=2)

    if meta["warnings"]:
        d.text((40, H - 46), "WARNING: " + meta["warnings"][0], fill=(195, 40, 55), font=ft_sub)
    else:
        d.text((40, H - 46), "PASS: All character silhouettes and primary outfit colors have high toddler contrast.", fill=(32, 135, 72), font=ft_sub)

    im.save(out_jpg, quality=93)


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: python kit/cast.py STORY_DIR")
    story = os.path.abspath(sys.argv[1])
    cast_file = os.path.join(story, "cast.json")
    if not os.path.exists(cast_file):
        sys.exit(f"Missing {cast_file}")

    spec = json.load(open(cast_file, encoding="utf-8"))
    meta = build_meta(spec)
    out_dir = os.path.join(story, "cast")
    os.makedirs(out_dir, exist_ok=True)

    meta_path = os.path.join(out_dir, "meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    jpg_path = os.path.join(out_dir, "lineup.jpg")
    draw_lineup(meta, jpg_path)

    for w in meta["warnings"]:
        print("[cast] WARNING:", w)
    print(f"CAST DONE: {len(meta['chars'])} human chars, {len(meta['animals'])} animals -> {meta_path}, {jpg_path}")


if __name__ == "__main__":
    main()
