"""Measure tables with vpx-layout.py's LEVELS and save the best level that runs smoothly."""
import argparse
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LAYOUT = os.environ["VPX_LAYOUT"]
FLAKE = os.environ["PINBALL_FLAKE"]
NIX = ["nix", "--extra-experimental-features", "nix-command flakes"]

SETTLE, MEASURE, SYNC_MEASURE = 5, 10, 20
LOAD_TIMEOUT = 90
# For a 60 Hz screen (16.7 ms per frame).
SMOOTH_MS = 12
LATE_MS, LATE_MAX = 25, 0.25  # percent of frames
MIN_GAIN = 0.10

spec = importlib.util.spec_from_file_location("vpx_layout", LAYOUT)
layout = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(layout)


class Failed(Exception):
    pass


def nix(*args):
    return subprocess.run([*NIX, *args], check=True, stdout=subprocess.PIPE, text=True).stdout


def list_tables():
    out = nix("eval", "--json", f"{FLAKE}#packages.x86_64-linux",
              "--apply", 'builtins.mapAttrs (_: p: p.table.title or "")')
    return {slug: title for slug, title in json.loads(out).items() if title}


def choose(tables):
    slugs = list(tables)
    for i, slug in enumerate(slugs, 1):
        print(f"{i:2}) {tables[slug]}")
    while True:
        answer = input("Table number to calibrate, or all: ").strip()
        if answer in ("all", "*"):
            return slugs
        if answer.isdigit() and 1 <= int(answer) <= len(slugs):
            return [slugs[int(answer) - 1]]


def mute(pid):
    """Mute the audio streams of one process. Return True when one was found."""
    try:
        objects = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True).stdout)
    except (FileNotFoundError, ValueError):
        return False
    props = {o["id"]: (o.get("info") or {}).get("props") or {} for o in objects}
    pids = ("application.process.id", "pipewire.sec.pid")
    found = False
    for oid, p in props.items():
        if p.get("media.class") != "Stream/Output/Audio":
            continue
        owner = props.get(p.get("client.id"), {})
        if str(pid) in {str(q.get(k)) for q in (p, owner) for k in pids}:
            subprocess.run(["wpctl", "set-mute", str(oid), "1"], check=False)
            found = True
    return found


def stop(proc):
    # VPX can take many seconds to close, and its files are throwaway.
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


class Bench:
    """One table in a throwaway HOME, so scores and settings stay untouched."""

    def __init__(self, root, slug, launcher, table):
        self.slug, self.launcher = slug, launcher
        self.home = root / "home"
        self.state = root / "state"
        self.ini = self.home / ".vpinball/VPinballX.ini"
        self.log = self.home / ".vpinball/vpinball.log"
        self.frames = root / "frames"
        self.ini.parent.mkdir(parents=True)
        # vpx-layout.py needs the table files before the launcher copies them.
        folder = self.state / slug
        folder.mkdir(parents=True)
        for src in [*table.glob("*.vpx"), *table.glob("*.ini")]:
            shutil.copyfile(src, folder / src.name)
        (folder / ".source").write_text(f"{table}\n")

    def run(self, key, level, sync=False):
        """Return sorted frame times in ms."""
        if layout.INI.exists():
            shutil.copyfile(layout.INI, self.ini)
        else:
            self.ini.write_text("")
        layout.set_keys(self.ini, "Player", {"SyncMode": 2 if sync else 0})
        trial = self.home / ".local/state/pinball/calibration.json"
        trial.parent.mkdir(parents=True, exist_ok=True)
        trial.write_text(json.dumps({key: {self.slug: {"level": level}}}))
        self.log.unlink(missing_ok=True)
        self.frames.unlink(missing_ok=True)
        env = {k: v for k, v in os.environ.items() if k not in ("XDG_STATE_HOME", "XDG_DATA_HOME")}
        env.update(HOME=str(self.home), PINBALL_STATE_DIR=str(self.state),
                   VPX_FRAME_LOG=str(self.frames), LD_PRELOAD=os.environ["VPX_FRAMETIMER"],
                   # Without this, WirePlumber keeps the mute for normal play.
                   PIPEWIRE_ALSA="{ state.restore-props=false }")
        proc = subprocess.Popen([sys.executable, LAYOUT, str(self.launcher)], env=env,
                                start_new_session=True, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            return self.measure(proc, SYNC_MEASURE if sync else MEASURE)
        finally:
            stop(proc)

    def measure(self, proc, seconds):
        launched, started, muted = time.monotonic(), None, False
        while started is None or time.monotonic() < started + SETTLE + seconds:
            time.sleep(0.4)
            if proc.poll() is not None:
                raise Failed("VPX stopped")
            muted = muted or mute(proc.pid)
            if started is None:
                if self.log.exists() and "Startup done" in self.log.read_text(errors="replace"):
                    started = time.monotonic()
                elif time.monotonic() - launched > LOAD_TIMEOUT:
                    raise Failed("VPX did not finish loading")
        begin = (started + SETTLE) * 1e6
        # The last line can be incomplete.
        stamps = [int(l) for l in self.frames.read_text().splitlines()[:-1]]
        stamps = [t for t in stamps if begin <= t <= begin + seconds * 1e6]
        if len(stamps) < 5 * seconds:
            raise Failed("too few frames")
        return sorted((b - a) / 1000 for a, b in zip(stamps, stamps[1:]))


def calibrate(bench, key):
    """Return the result entry for one table."""
    typical, late = {}, {}

    def attempt(level, sync=False):
        for retry in (True, False):
            try:
                return bench.run(key, level, sync)
            except Failed as e:
                print(f"  level {level}: {e}{', trying again' if retry else ''}")
        return None

    def smooth_at_sync(level):
        times = attempt(level, sync=True)
        if times is None:
            return False
        late[level] = round(100 * sum(t > LATE_MS for t in times) / len(times), 2)
        print(f"  level {level}: {late[level]}% late frames at normal sync")
        return late[level] <= LATE_MAX

    def entry(level, status):
        return {"level": level, "status": status, "ms": round(typical[level], 1),
                "late": late.get(level)}

    keep = None
    for level in range(len(layout.LEVELS)):
        times = attempt(level)
        if times is None:
            continue
        typical[level] = times[len(times) // 2]
        slowest = times[int(len(times) * 0.99)]
        print(f"  level {level}: {typical[level]:.1f} ms typical, {slowest:.1f} ms slowest 1%")
        if slowest <= SMOOTH_MS:
            return entry(level, "smooth")
        # Short CPU spikes fail the test above but often fit in a 60 Hz frame.
        if typical[level] <= SMOOTH_MS and smooth_at_sync(level):
            return entry(level, "smooth")
        if keep is None or typical[level] < (1 - MIN_GAIN) * typical[keep]:
            keep = level
    if keep is None:
        raise Failed("no level ran")
    if keep not in late and smooth_at_sync(keep):
        return entry(keep, "smooth")
    return entry(keep, "not perfect")


def save(key, slug, entry):
    path = layout.CALIBRATION
    saved = layout.load_calibration()
    saved.setdefault(key, {})[slug] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(saved, indent=2, sort_keys=True) + "\n")
    tmp.replace(path)


def place_ini(slug, table):
    # The launcher keeps an existing ini, so the first real launch gets the saved level.
    folder = layout.STATE / slug
    folder.mkdir(parents=True, exist_ok=True)
    for vpx in table.glob("*.vpx"):
        ini = folder / f"{vpx.stem}.ini"
        shipped = vpx.with_suffix(".ini")
        if not ini.exists():
            ini.write_text(shipped.read_text() if shipped.exists() else "")


def main():
    ap = argparse.ArgumentParser(prog="pinball --calibrate")
    ap.add_argument("--force", action="store_true", help="measure tables that are already done")
    ap.add_argument("tables", nargs="*", metavar="table", help="table names, or all")
    args = ap.parse_args()

    if subprocess.run(["pgrep", "-x", "VPinballX_GL"], capture_output=True).returncode == 0:
        sys.exit("VPX is running. Close it first.")
    tables = list_tables()
    if not args.tables:
        slugs = choose(tables)
    elif {"all", "*"} & set(args.tables):
        slugs = list(tables)
    else:
        slugs = args.tables
    unknown = [s for s in slugs if s not in tables]
    if unknown:
        sys.exit(f"Unknown table: {', '.join(unknown)}\nTables: {', '.join(tables)}")

    key = layout.screen_key(layout.pick(layout.monitors()))
    done = {} if args.force else layout.load_calibration().get(key, {})
    print(f"Screen: {key}. Do not use the computer while a table runs. Ctrl+C stops.")
    failed = []
    for i, slug in enumerate(slugs, 1):
        print(f"[{i}/{len(slugs)}] {tables[slug]}")
        try:
            built = nix("build", "--no-link", "--print-out-paths",
                        f"{FLAKE}#{slug}", f"{FLAKE}#{slug}.table").split()
            launcher = next(p for p in map(Path, built) if (p / "bin" / slug).exists())
            table = next(p for p in map(Path, built) if p != launcher)
            if done.get(slug, {}).get("source") == str(table):
                print("  already done, use --force to measure again")
                continue
            began = time.monotonic()
            with tempfile.TemporaryDirectory(prefix="vpx-calibrate-") as tmp:
                entry = calibrate(Bench(Path(tmp), slug, launcher / "bin" / slug, table), key)
            save(key, slug, {**entry, "source": str(table)})
            place_ini(slug, table)
            print(f"  saved level {entry['level']} ({entry['status']}), {time.monotonic() - began:.0f} s")
        except (Failed, subprocess.CalledProcessError) as e:
            print(f"  skipped: {e}")
            failed.append(slug)
    if failed:
        sys.exit(f"Not calibrated: {', '.join(failed)}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped. Finished tables are saved.")
