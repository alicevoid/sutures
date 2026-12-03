"""Write SMART and zpool facts for node-exporter's textfile collector.

The cluster's node-exporter reads OUT through its /host/root mount (staples
monitoring/kube-prometheus-stack/values.yaml). The newspaper's homelab panel reads the metrics.
Reads only: no self-tests, and disks in standby stay asleep.
"""

import json
import os
import shutil
import subprocess
import sys
import time

OUT = "/var/lib/prometheus-node-exporter/host.prom"

# ATA attributes that count sectors going bad. Any rise is worth a look.
BAD_SECTORS = {5: "reallocated", 197: "pending", 198: "uncorrectable"}


def run_json(cmd: list[str]) -> dict:
    # smartctl's exit status is a bit mask that also flags disk problems, so it is not an error here.
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    return json.loads(out) if out.strip() else {}


def label(**kw) -> str:
    return "{" + ",".join(f'{k}="{str(v).replace(chr(34), "")}"' for k, v in kw.items()) + "}"


def smart(lines: list[str]) -> None:
    for dev in run_json(["smartctl", "--scan-open", "--json"]).get("devices", []):
        name = dev["name"]
        kind_flag = ["--device", dev["type"]] if dev.get("type") else []
        d = run_json(["smartctl", "--json", "--nocheck=standby", "--info", "--health", "--attributes", *kind_flag, name])
        disk = label(disk=os.path.basename(name))
        messages = " ".join(m.get("string", "") for m in d.get("smartctl", {}).get("messages", []))
        if "STANDBY" in messages:
            lines.append(f"smart_standby{disk} 1")
            continue
        if "smart_status" not in d and "model_name" not in d:
            lines.append(f"smart_read_failed{disk} 1")
            continue
        # Old drives may not report a rotation rate at all; only an explicit 0 means solid state.
        rate = d.get("rotation_rate")
        kind = "nvme" if dev.get("type") == "nvme" else "ssd" if rate == 0 else "hdd" if rate else "unknown"
        lines.append(f"smart_info{label(disk=os.path.basename(name), model=d.get('model_name', ''), kind=kind)} 1")
        lines.append(f"smart_capacity_bytes{disk} {d.get('user_capacity', {}).get('bytes', 0)}")
        if "smart_status" in d:
            lines.append(f"smart_healthy{disk} {int(d['smart_status'].get('passed', False))}")
        if "temperature" in d:
            lines.append(f"smart_temperature_celsius{disk} {d['temperature'].get('current', 0)}")
        if "power_on_time" in d:
            lines.append(f"smart_power_on_hours{disk} {d['power_on_time'].get('hours', 0)}")
        attrs = {a["id"]: a["raw"]["value"] for a in d.get("ata_smart_attributes", {}).get("table", [])}
        for i, kind_ in BAD_SECTORS.items():
            if i in attrs:
                lines.append(f"smart_bad_sectors{label(disk=os.path.basename(name), kind=kind_)} {attrs[i]}")
        nvme = d.get("nvme_smart_health_information_log")
        if nvme:
            lines.append(f"smart_wear_ratio{disk} {nvme.get('percentage_used', 0) / 100}")
            lines.append(f"smart_media_errors{disk} {nvme.get('media_errors', 0)}")


def leaves(vdev: dict):
    children = vdev.get("vdevs", {})
    if not children:
        yield vdev
    for child in children.values():
        yield from leaves(child)


def whole_disk(path: str) -> str:
    """sdb for /dev/disk/by-id/ata-...-part1, so pool members match smart_* disk labels."""
    name = os.path.basename(os.path.realpath(path))
    if os.path.exists(f"/sys/class/block/{name}/partition"):
        name = os.path.basename(os.path.realpath(f"/sys/class/block/{name}/.."))
    return name


def zpool(lines: list[str]) -> None:
    if not shutil.which("zpool"):
        return
    listed = run_json(["zpool", "list", "--json", "--json-int", "-o", "size,allocated,free,fragmentation,health"])
    status = run_json(["zpool", "status", "--json", "--json-int", "-p"])
    for name, p in listed.get("pools", {}).items():
        pool = label(pool=name)
        props = {k: v["value"] for k, v in p["properties"].items()}
        lines.append(f"zpool_info{label(pool=name, state=props['health'])} 1")
        lines.append(f"zpool_healthy{pool} {int(props['health'] == 'ONLINE')}")
        lines.append(f"zpool_size_bytes{pool} {props['size']}")
        lines.append(f"zpool_allocated_bytes{pool} {props['allocated']}")
        lines.append(f"zpool_free_bytes{pool} {props['free']}")
        lines.append(f"zpool_fragmentation_ratio{pool} {props['fragmentation'] / 100}")
        s = status.get("pools", {}).get(name, {})
        disks = [v for root in s.get("vdevs", {}).values() for v in leaves(root)]
        for v in disks:
            if v.get("path"):
                lines.append(f"zpool_disk{label(pool=name, disk=whole_disk(v['path']))} 1")
        for kind in ("read", "write", "checksum"):
            lines.append(f"zpool_errors{label(pool=name, kind=kind)} {sum(int(v.get(f'{kind}_errors', 0)) for v in disks)}")
        scan = s.get("scan_stats", {})
        if scan.get("function") == "SCRUB":
            lines.append(f"zpool_scrub_running{pool} {int(scan.get('state') == 'SCANNING')}")
            if scan.get("state") == "FINISHED":
                lines.append(f"zpool_scrub_end_timestamp_seconds{pool} {scan['end_time']}")
                lines.append(f"zpool_scrub_errors{pool} {scan.get('errors', 0)}")


def main() -> None:
    lines: list[str] = []
    smart(lines)
    zpool(lines)
    lines.append(f"host_metrics_updated_timestamp_seconds {int(time.time())}")
    text = "\n".join(lines) + "\n"
    if "--print" in sys.argv:
        print(text, end="")
        return
    # Write then rename, so node-exporter never reads half a file.
    with open(OUT + ".tmp", "w") as f:
        f.write(text)
    os.chmod(OUT + ".tmp", 0o644)
    os.replace(OUT + ".tmp", OUT)


if __name__ == "__main__":
    main()
