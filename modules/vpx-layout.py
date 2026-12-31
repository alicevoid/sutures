"""Fit VPinballX.ini to one monitor, then exec the given command."""
import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

REF_W, REF_H = 3456, 2160
GUTTER, TOP = 24, 64
# Overlay inner edge to screen center, in screen heights. Measured on BK SoR.
CLEAR = 0.315

# (prefix, x anchor, y, width, height) in athreos pixels.
OVERLAYS = [
    ("PUPBackglassWindow", "left", TOP, 1024, 576),
    ("PUPDMDWindow", "left", 664, 896, 504),
    ("B2SBackglass", "right", TOP, 1000, 614),
]
# Written to the table ini. Other tables keep the small default PinMAME window.
TABLE_OVERLAYS = {
    "who-dunnit": [("PinMAMEWindow", "left", 664, 896, 224)],
}
SIDE = GUTTER + max(ow for *_, ow, _ in OVERLAYS)

# Table inis override VPinballX.ini.
MANAGED = {
    f"{p}{k}".lower()
    for p, *_ in OVERLAYS
    for k in ("X", "Y", "Width", "Height")
}

# Iris Xe at 3456x2160. Set every launch, so in-game changes do not stick.
GRAPHICS_HOSTS = {"athreOS"}
GRAPHICS = {
    "AAFactor": 0.5,
    "MSAASamples": 1,  # off
    "FXAA": 1,  # Fast FXAA
    "Sharpen": 1,  # CAS
    "SSRefl": 0,
    "PFReflection": 3,  # Static & Balls
    # Static AO prerender segfaults VPX 10.8.0 on The Addams Family.
    "DisableAO": 1,
    "MaxTexDimension": 2048,
}

NATIVE = {"FXAA": 1, "Sharpen": 1}
LIGHT = {"PFReflection": 3, "DisableAO": 1, "MaxTexDimension": 2048}
# Radeon 780M on the 1440p monitor. Results: mindvirus nixos/VPX-KUNOROS.md
# slug: (fraction of native resolution, extra settings)
MONITOR_HOSTS = {"kunorOS"}
MONITOR_TABLES = {
    "addams-family": (0.9, LIGHT),
    "eight-ball-deluxe": (0.9, {"MaxTexDimension": 2048}),
    # Reflections set the frame time here, not resolution.
    "fathom": (1, {"FXAA": 0, "Sharpen": 0, "PFReflection": 1, "MaxTexDimension": 2048}),
    "full-house": (1, {"MSAASamples": 4}),
    "harlem-globetrotters": (1, LIGHT),
    "mata-hari": (1, LIGHT),
    "medieval-madness": (0.8, LIGHT),
    "monster-bash": (1, LIGHT),
    "white-water": (0.9, LIGHT),
    "x-men": (0.8, LIGHT),
}

# Calibration levels, best picture first: (fraction of native resolution, settings).
# Each level sets every key, because a host preset can hold other values.
FULL = {"MSAASamples": 1, "FXAA": 1, "Sharpen": 1, "SSRefl": 0,
        "PFReflection": 4, "DisableAO": 0, "MaxTexDimension": 0}
LEVELS = [
    (1, FULL),
    (1, {**FULL, **LIGHT}),
    (0.8, {**FULL, **LIGHT}),
    (0.8, {**FULL, **LIGHT, "FXAA": 0, "Sharpen": 0, "PFReflection": 1}),
]

STATE = Path(os.environ.get("PINBALL_STATE_DIR")
             or Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "pinball")
INI = Path.home() / ".vpinball/VPinballX.ini"
CALIBRATION = Path(os.environ.get("XDG_STATE_HOME")
                   or Path.home() / ".local/state") / "pinball/calibration.json"
INTERNAL = ("eDP", "LVDS", "DSI")


def monitors():
    out = subprocess.run(["xrandr", "--query"], capture_output=True, text=True, check=True).stdout
    mons = []
    for m in re.finditer(r"^(\S+) connected (primary )?(\d+)x(\d+)\+(\d+)\+(\d+).*\n((?: .*\n)*)", out, re.M):
        name, prim, w, h, x, y, modes = m.groups()
        native = re.search(r"^ +(\d+x\d+) .*\+", modes, re.M)
        mons.append((name, int(x), int(y), int(w), int(h), bool(prim),
                     native[1] if native else f"{w}x{h}"))
    return mons


def pick(mons):
    forced = os.environ.get("VPX_LAYOUT_OUTPUT")
    if forced:
        return next(m for m in mons if m[0] == forced)
    external = [m for m in mons if not m[0].startswith(INTERNAL)]
    return (external or mons)[0]


def sdl_index(mons, chosen):
    # SDL on X11 lists the primary output first, then the others in xrandr order.
    order = sorted(mons, key=lambda m: not m[5])
    return order.index(chosen)


def set_keys(path, section, values):
    # configparser drops the ini comments.
    lines = path.read_text().splitlines(keepends=True)
    todo = dict(values)
    out, in_sec = [], False
    for line in lines:
        s = line.strip()
        if s.startswith("["):
            if in_sec:
                out += [f"{k} = {v}\n" for k, v in todo.items()]
                todo = {}
            in_sec = s == f"[{section}]"
        elif in_sec and "=" in s and not s.startswith((";", "#")):
            key = s.split("=", 1)[0].strip()
            if key in todo:
                line = f"{key} = {todo.pop(key)}\n"
        out.append(line)
    if todo:
        if not in_sec:
            out.append(f"\n[{section}]\n")
        out += [f"{k} = {v}\n" for k, v in todo.items()]
    path.write_text("".join(out))


def drop_keys(path, keys):
    lines = path.read_text().splitlines(keepends=True)
    keep = [l for l in lines
            if not ("=" in l and l.split("=", 1)[0].strip().lower() in keys
                    and not l.lstrip().startswith((";", "#")))]
    if keep != lines:
        path.write_text("".join(keep))


def place(overlays, s, ox, oy, w):
    values = {}
    for prefix, anchor, y, ow, oh in overlays:
        sw, sh = round(ow * s), round(oh * s)
        x = round(GUTTER * s) if anchor == "left" else w - round(GUTTER * s) - sw
        values.update({f"{prefix}X": ox + x, f"{prefix}Y": oy + round(y * s),
                       f"{prefix}Width": sw, f"{prefix}Height": sh})
    return values


def screen_key(chosen):
    # Connector names change between ports, so they cannot be the key.
    kind = "internal" if chosen[0].startswith(INTERNAL) else "external"
    return f"{kind} {chosen[-1]}"


def load_calibration():
    try:
        return json.loads(CALIBRATION.read_text())
    except FileNotFoundError:
        return {}


def graphics(chosen):
    """Return the global render settings and the built-in per-table ones."""
    host = socket.gethostname()
    if host in GRAPHICS_HOSTS:
        return GRAPHICS, {}
    scale = native_scale(chosen)
    base = {**NATIVE, "AAFactor": round(scale, 3)}
    if host not in MONITOR_HOSTS or chosen[0].startswith(INTERNAL):
        return base, {}
    return base, {slug: {**extra, "AAFactor": round(scale * part, 3)}
                  for slug, (part, extra) in MONITOR_TABLES.items()}


def native_scale(chosen):
    # Xwayland can report more pixels than the panel has.
    return min(1, int(chosen[-1].split("x")[1]) / chosen[4])


def calibrated(chosen, saved):
    scale = native_scale(chosen)
    out = {}
    for slug, entry in saved.get(screen_key(chosen), {}).items():
        part, settings = LEVELS[entry["level"]]
        out[slug] = {**settings, "AAFactor": round(scale * part, 3)}
    return out


def main():
    mons = monitors()
    chosen = pick(mons)
    _, ox, oy, w, h, *_ = chosen
    s = min(h / REF_H, (w / 2 - CLEAR * h) / SIDE)
    values = place(OVERLAYS, s, ox, oy, w)
    base, per_table = graphics(chosen)
    saved = load_calibration()
    per_table = {**per_table, **calibrated(chosen, saved)}
    ever_calibrated = {slug for tables in saved.values() for slug in tables}

    if INI.exists():
        # Copied read-only from the store.
        INI.chmod(0o644)
        # 1 (threaded) breaks the ImGui menu shaders.
        set_keys(INI, "Standalone", {**values, "WindowRenderMode": 0})
        # 1 can leave the window under the GNOME top bar.
        set_keys(INI, "Player", {"Display": sdl_index(mons, chosen), "FullScreen": 0,
                                 "WindowPosX": ox, "WindowPosY": oy, "Width": w, "Height": h,
                                 **base})
        print(f"vpx-layout: {chosen[0]} {w}x{h}+{ox}+{oy}, scale {s:.3f}", file=sys.stderr)
    # A table's first launch still uses its own geometry.
    for table_ini in STATE.glob("*/*.ini"):
        drop_keys(table_ini, MANAGED)
        if socket.gethostname() not in GRAPHICS_HOSTS or table_ini.parent.name in ever_calibrated:
            # Fathom ships AAFactor = 1.
            drop_keys(table_ini, {k.lower() for k in GRAPHICS})
    for slug, values in per_table.items():
        folder = STATE / slug
        # vpx-calibrate.py can place the ini before the first launch copies the .vpx.
        for table_ini in {p.with_suffix(".ini") for p in folder.glob("*.*") if p.suffix in (".vpx", ".ini")}:
            table_ini.touch()
            set_keys(table_ini, "Player", values)
    for slug, overlays in TABLE_OVERLAYS.items():
        for vpx in (STATE / slug).glob("*.vpx"):
            table_ini = vpx.with_suffix(".ini")
            table_ini.touch()
            set_keys(table_ini, "Standalone", place(overlays, s, ox, oy, w))

    if len(sys.argv) > 1:
        os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
