"""Compile the two policy variants without reading or editing any subscription."""
import argparse
from functools import lru_cache
import hashlib
import ipaddress
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PRESETS = ("mainland", "overseas")
SYSTEMS = ("windows", "macos", "linux")


def read(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_rules():
    rules = {}
    domains = set()
    for region in ("private", "china", "international"):
        entries = read(f"rules/{region}.yaml")["payload"]
        if not isinstance(entries, list) or not entries or len(entries) != len(set(entries)):
            raise ValueError(f"Invalid or duplicate entries in {region}")
        for entry in entries:
            kind, value, *flags = entry.split(",")
            if kind in ("IP-CIDR", "IP-CIDR6") and region == "private":
                net = ipaddress.ip_network(value)
                if flags != ["no-resolve"] or net.version != (6 if kind.endswith("6") else 4):
                    raise ValueError(entry)
                continue
            if kind not in ("DOMAIN", "DOMAIN-SUFFIX") or flags or not re.fullmatch(
                r"[a-z0-9-]+(\.[a-z0-9-]+)*", value
            ):
                raise ValueError(entry)
            if any(value == d or value.endswith("." + d) or d.endswith("." + value)
                   for d in domains):
                raise ValueError(f"Overlapping domain: {value}")
            domains.add(value)
        rules[region] = entries
    return rules


# Keep in sync with the client validator. Shared hosts cannot identify an app.
SHARED = set("chrome msedge firefox safari chromium brave opera msedgewebview2 webview2 "
             "node java javaw python python3 pythonw git curl wget electron svchost system "
             "cmd powershell pwsh bash sh zsh clashlite concord".split())


def applications(system):
    if system not in SYSTEMS:
        raise ValueError(system)
    names = read(f"applications/{system}.yaml")
    if set(names) != {"china", "international"}:
        raise ValueError(system)
    seen = set()
    for group in names.values():
        if not isinstance(group, list) or not group:
            raise ValueError(system)
        for name in group:
            if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9一-鿿][a-zA-Z0-9一-鿿 ._-]{0,126}", name):
                raise ValueError(name)
            key = name.casefold()
            if (key in seen or key.removesuffix(".exe") in SHARED or name != name.strip()
                    or key.endswith(".exe") != (system == "windows")):
                raise ValueError(name)
            seen.add(key)
    return names


def compile_rules(preset, group="PROXY", apps=None):
    if (
        preset not in PRESETS or not group.strip() or group != group.strip()
        or group.upper() in ("DIRECT", "REJECT", "PASS", "REJECT-DROP")
        or "," in group or not group.isprintable()
    ):
        raise ValueError("Expected a valid preset and proxy group name")
    cn, abroad = ("DIRECT", group) if preset == "mainland" else (group, "DIRECT")
    source = load_rules()
    result = []
    for entry in source["private"]:
        kind, value, *flags = entry.split(",")
        result.append(",".join([kind, value, "DIRECT", *flags]))
    for region, target in (("china", cn), ("international", abroad)):
        result.extend(f"{entry},{target}" for entry in source[region])
    # First match wins: a domestic mirror used by a foreign launcher still
    # follows its domain. Geo rules are only a fallback for unknown destinations.
    if apps:
        names = applications(apps)
        for region, target in (("china", cn), ("international", abroad)):
            result.extend(f"PROCESS-NAME,{name},{target}" for name in names[region])
    result.extend([f"GEOSITE,cn,{cn}", f"GEOIP,CN,{cn}", f"MATCH,{abroad}"])
    return result


def render(rules):
    return yaml.safe_dump({"rules": rules}, allow_unicode=True, sort_keys=False,
                          width=10000).encode("utf-8")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--preset", choices=PRESETS)
    parser.add_argument("--group", default="PROXY")
    parser.add_argument("--apps", choices=SYSTEMS)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.preset:
        data = render(compile_rules(args.preset, args.group, args.apps))
        if args.output:
            with args.output.open("xb") as out:
                out.write(data)
        else:
            sys.stdout.buffer.write(data)
        return
    if args.output or args.apps or args.group != "PROXY":
        parser.error("--output, --apps and --group require --preset")
    files = {}
    manifest = {"schema": 1, "presets": {}}
    for preset in PRESETS:
        rules = compile_rules(preset)
        path = f"presets/{preset}.yaml"
        files[path] = render(rules)
        dns_path = f"dns/{preset}.yaml"
        manifest["presets"][preset] = {
            "dns": {"path": dns_path, "sha256": hashlib.sha256((ROOT / dns_path).read_bytes()).hexdigest()},
            "path": path, "count": len(rules),
            "sha256": hashlib.sha256(files[path]).hexdigest(),
        }
    # Separate entries keep the schema-1 domain files usable by older clients
    # and let new clients update just the process names for their own OS.
    manifest["applications"] = {}
    for system in SYSTEMS:
        names = applications(system)
        path = f"applications/{system}.yaml"
        manifest["applications"][system] = {
            "path": path, "count": sum(map(len, names.values())),
            "sha256": hashlib.sha256((ROOT / path).read_bytes()).hexdigest(),
        }
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    for name, data in files.items():
        path = ROOT / name
        if args.write:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        elif not path.exists() or path.read_bytes() != data:
            raise SystemExit(f"Stale {name}, run python scripts/build.py --write")


if __name__ == "__main__":
    main()
