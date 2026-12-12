"""setup.py: find or install every free tool MelonKids-3D needs, then write kit/env.json.

Usage:
    python kit/setup.py              full setup (venv + Blender 4.0+ + Kokoro-82M + multilingual Whisper + Nunito font)
    python kit/setup.py --lite       fast discovery only (reuses installed Python, system ffmpeg/Blender/fonts, no big downloads)
    python kit/setup.py --no-blender skip portable Blender download (for audio/cast prep nodes)

Everything is 100% free and local (no paid API keys, no ElevenLabs, no Cartesia, no accounts).
If stickman-studio cache already exists on the machine, Kokoro and font caches are reused automatically.
"""
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

KIT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(KIT)
HOME = os.path.join(os.path.expanduser("~"), ".cache", "melonkids-studio")
os.makedirs(HOME, exist_ok=True)

WIN = platform.system() == "Windows"
LITE = "--lite" in sys.argv
NO_BLENDER = "--no-blender" in sys.argv or LITE

FULL_PKGS = ["kokoro-onnx", "soundfile", "numpy", "pillow", "faster-whisper", "imageio-ffmpeg"]
LITE_CHECK = "import numpy, PIL; print('OK')"
FULL_CHECK = "import kokoro_onnx, soundfile, numpy, PIL, faster_whisper, imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"

KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
NUNITO_URL = "https://github.com/google/fonts/raw/main/ofl/nunito/Nunito%5Bwght%5D.ttf"


def say(*a):
    print("[setup]", *a, flush=True)


def run_check(py, code):
    try:
        r = subprocess.run([py, "-c", code], capture_output=True, text=True, timeout=180)
        return r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else None
    except Exception:
        return None


def find_system_ffmpeg(py=None):
    if py:
        exe = run_check(py, "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
        if exe and os.path.exists(exe):
            return exe
    if os.environ.get("FFMPEG") and os.path.exists(os.environ["FFMPEG"]):
        return os.environ["FFMPEG"]
    which_ff = shutil.which("ffmpeg")
    if which_ff:
        return which_ff
    common = [
        r"D:\Youtube\tools\ffmpeg.exe",
        r"C:\ffmpeg\bin\ffmpeg.exe",
        "/usr/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
    ]
    for p in common:
        if os.path.exists(p):
            return p
    return ""


def find_python():
    pat = "Scripts/python.exe" if WIN else "bin/python"
    cands = [sys.executable]
    cands += [os.path.join(HOME, "venv", pat)]
    cands += sorted(glob.glob(os.path.join(os.path.expanduser("~"), ".cache", "*", "venv", pat)))
    cands += sorted(glob.glob(os.path.join(ROOT, ".venv", pat)))

    for c in cands:
        if os.path.exists(c):
            ff = run_check(c, FULL_CHECK)
            if ff:
                return c, ff

    if LITE:
        for c in cands:
            if os.path.exists(c) and run_check(c, LITE_CHECK):
                return c, find_system_ffmpeg(c)

    venv = os.path.join(HOME, "venv")
    say("creating Python venv in", venv, "(once)")
    subprocess.run([sys.executable, "-m", "venv", venv], check=True)
    py = os.path.join(venv, pat)
    subprocess.run([py, "-m", "pip", "install", "--upgrade", "pip"], check=False)
    subprocess.run([py, "-m", "pip", "install"] + FULL_PKGS, check=True)
    ff = run_check(py, FULL_CHECK) or find_system_ffmpeg(py)
    if not ff:
        sys.exit("packages failed to install; run: " + py + " -m pip install " + " ".join(FULL_PKGS))
    return py, ff


def blender_ok(path):
    try:
        out = subprocess.run([path, "-b", "--factory-startup", "--version"], capture_output=True, text=True, timeout=180).stdout
        m = re.search(r"Blender (\d+)\.(\d+)", out)
        # Supports Blender 4.0.2 (Muse VM), Blender 4.5.x (GitHub Actions), and Blender 5.x (Desktop GPU)
        return bool(m) and (int(m.group(1)), int(m.group(2))) >= (4, 0)
    except Exception:
        return False


def find_blender():
    cands = []
    if os.environ.get("BLENDER"):
        cands.append(os.environ["BLENDER"])
    if shutil.which("blender"):
        cands.append(shutil.which("blender"))

    local = os.path.join(HOME, "blender")
    pats = [
        os.path.join(local, "**", "blender.exe" if WIN else "blender"),
        os.path.join(os.path.expanduser("~"), ".cache", "*", "blender", "**", "blender.exe" if WIN else "blender"),
        os.path.join(ROOT, "blender", "**", "blender*"),
    ]
    if WIN:
        pats += [
            r"C:\Program Files\Blender Foundation\*\blender.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Blender Foundation\*\blender.exe"),
            r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
        ]
    elif platform.system() == "Darwin":
        pats += ["/Applications/Blender*.app/Contents/MacOS/Blender"]
    else:
        pats += ["/usr/bin/blender", "/snap/bin/blender", os.path.expanduser("~/blender*/blender")]

    for pat in pats:
        cands += sorted(glob.glob(pat, recursive=True), reverse=True)

    for c in cands:
        if c and os.path.isfile(c) and blender_ok(c):
            return c

    if NO_BLENDER:
        say("blender not found locally (skipped download in --lite / --no-blender mode)")
        return ""

    if platform.system() == "Darwin":
        sys.exit("No Blender found. Install Blender 4.2+ from https://www.blender.org/download/ then re-run.")

    base = "https://download.blender.org/release/Blender4.5/"
    arch = "windows-x64.zip" if WIN else "linux-x64.tar.xz"
    listing = urllib.request.urlopen(base, timeout=60).read().decode()
    files = sorted(
        set(re.findall(r'href="(blender-4\.5\.\d+-' + re.escape(arch) + r')"', listing)),
        key=lambda s: int(re.search(r"4\.5\.(\d+)", s).group(1)),
    )
    if not files:
        sys.exit("Could not locate portable Blender on download.blender.org; install Blender 4.0+ manually.")
    os.makedirs(local, exist_ok=True)
    dst = os.path.join(local, files[-1])
    say("downloading portable Blender (once, ~350 MB):", base + files[-1])
    urllib.request.urlretrieve(base + files[-1], dst + ".part")
    os.replace(dst + ".part", dst)
    if dst.endswith(".zip"):
        zipfile.ZipFile(dst).extractall(local)
    else:
        tarfile.open(dst).extractall(local)
    for c in glob.glob(os.path.join(local, "**", "blender.exe" if WIN else "blender"), recursive=True):
        if blender_ok(c):
            return c
    sys.exit("Downloaded Blender failed version check.")


def find_kokoro():
    home = os.path.expanduser("~")
    hits = (
        glob.glob(os.path.join(home, ".cache", "*", "models", "kokoro-v1.0.onnx"))
        + glob.glob(os.path.join(home, ".cache", "*", "kokoro-v1.0.onnx"))
    )
    for h in hits:
        v = os.path.join(os.path.dirname(h), "voices-v1.0.bin")
        if os.path.exists(h) and os.path.getsize(h) > 300e6 and os.path.exists(v):
            return h, v

    if LITE:
        return "", ""

    d = os.path.join(HOME, "models")
    os.makedirs(d, exist_ok=True)
    for n in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        p = os.path.join(d, n)
        if not os.path.exists(p):
            say("downloading free Kokoro-82M voice model (once):", n)
            urllib.request.urlretrieve(KOKORO_URL + n, p + ".part")
            os.replace(p + ".part", p)
    return os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin")


def find_whisper(py):
    home = os.path.expanduser("~")
    # Prefer multilingual 'whisper-base' so both Indonesian ('id') and English ('en') align accurately
    for folder in ("whisper-base", "whisper-base.en"):
        hits = glob.glob(os.path.join(home, ".cache", "*", "models", folder, "model.bin"))
        if hits:
            return os.path.dirname(hits[0])

    if LITE:
        return ""

    d = os.path.join(HOME, "models", "whisper-base")
    if not os.path.exists(os.path.join(d, "model.bin")):
        say("downloading multilingual faster-whisper 'base' timing model (once, ~150 MB)")
        code = f"from faster_whisper import download_model; download_model('base', output_dir=r'{d}')"
        r = subprocess.run([py, "-c", code])
        if r.returncode != 0:
            say("whisper download skipped; voice.py will use syllable-beat estimation fallback")
            return ""
    return d


def find_font():
    home = os.path.expanduser("~")
    pats = [
        os.path.join(ROOT, "fonts", "*.ttf"),
        os.path.join(home, ".cache", "*", "fonts", "Nunito*.ttf"),
        os.path.join(home, ".cache", "*", "fonts", "Poppins*.ttf"),
    ]
    for pat in pats:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]

    d = os.path.join(HOME, "fonts")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "Nunito.ttf")
    if not os.path.exists(p):
        try:
            say("downloading rounded kids font Nunito (OFL, once)")
            urllib.request.urlretrieve(NUNITO_URL, p + ".part")
            os.replace(p + ".part", p)
            return p
        except Exception as e:
            say("font download fallback (", e, ")")

    if os.path.exists(p):
        return p

    fallbacks = [
        r"C:\Windows\Fonts\seguibl.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Rounded MT Bold.ttf",
    ]
    for f in fallbacks:
        if os.path.exists(f):
            return f
    return ""


def main():
    py, ff = find_python()
    say("python:", py)
    say("ffmpeg:", ff or "(not found)")
    bl = find_blender()
    say("blender:", bl or "(not installed on this node)")
    km, kv = find_kokoro()
    say("kokoro:", km or "(offline / lite mode)")
    wh = find_whisper(py)
    say("whisper:", wh or "(syllable-beat estimator mode)")
    font = find_font()
    say("font:", font)

    env = {
        "python": py,
        "blender": bl,
        "ffmpeg": ff,
        "kokoro_model": km,
        "kokoro_voices": kv,
        "whisper": wh,
        "font": font,
    }
    env_path = os.path.join(KIT, "env.json")
    with open(env_path, "w", encoding="utf-8") as f:
        json.dump(env, f, indent=2)
    say("wrote", env_path)
    print(json.dumps(env, indent=2))


if __name__ == "__main__":
    main()
