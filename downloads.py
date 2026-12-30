"""Public Steam and speed-test lists. Called from both daily jobs."""
import ipaddress
from pathlib import Path
import re
from urllib.request import urlopen

from voice import compile_mrs

STEAM = "https://raw.githubusercontent.com/Charles-0509/ProxyRule/main/rules/source/"
SPEED = "https://raw.githubusercontent.com/SukkaLab/ruleset.skk.moe/master/Clash/domainset/speedtest.txt"


def rows(url):
    with urlopen(url, timeout=60) as response:
        text = response.read(2_000_000).decode("utf-8-sig")
    data = [s.strip() for s in text.splitlines() if s.strip() and not s.strip().startswith("#")]
    if url.startswith(STEAM):
        if data.pop(0) != "payload:" or not all(s.startswith("- ") for s in data):
            raise ValueError("Expected simple YAML payload")
        data = [s[2:] for s in data]
    return data


def update(folder):
    loon = folder == "loon"
    speed = "sukka-speedtest"
    sources = {
        "geosite-steam-download": (STEAM + "domain/steam-download.yaml", "CC-BY-SA-4.0"),
        speed: (SPEED, "Sukka's Ruleset, AGPL-3.0"),
    }
    if loon:
        sources["geoip-steam-download-tcp"] = (STEAM + "ipcidr/steam-download-ip.yaml", "CC-BY-SA-4.0")
    for name, (url, license_name) in sources.items():
        target = Path(folder, name + ".list")
        values = rows(url)
        if name.startswith("geoip-"):
            nets = [ipaddress.IPv4Network(s) for s in values]
            if not nets or any(n.prefixlen < 20 or not n.is_global or n.is_multicast for n in nets):
                raise ValueError("Check download ranges")
            lines = [f"AND,((PROTOCOL,TCP),(DEST-PORT,{p}),(IP-CIDR,{n},no-resolve))"
                     for n in nets for p in (80, 443)]
        else:
            lines = []
            if name == speed:
                values = [v for v in values if v.removeprefix("+.") != "fast.com"
                          and not v.endswith(".fast.com")]
                if len(values) < 1000:
                    raise ValueError("Short speed list")
            elif "+.steamcontent.com" not in values:
                raise ValueError("Missing Steam content")
            for v in values:
                domain = v.removeprefix("+.")
                if not re.fullmatch(r"[\w-]+(?:\.[\w-]+)+", domain, re.ASCII):
                    raise ValueError("Invalid domain")
                suffix = v.startswith("+.")
                if loon:
                    lines.append(("DOMAIN-SUFFIX," if suffix else "DOMAIN,") + domain)
                else:
                    lines.append(("host-suffix, " if suffix else "host, ") + domain + ", " + name)
        old = target.read_text(encoding="utf-8") if target.exists() else ""
        previous = sum(1 for s in old.splitlines() if s and not s.startswith("#"))
        if not lines or len(lines) < previous * 0.8 or len(lines) != len(set(lines)):
            raise ValueError(f"Check {name}: {previous} -> {len(lines)}")
        body = (f"# NAME: {name}\n# SOURCE: {url}\n# LICENSE: {license_name}\n"
                f"# Converted by downloads.py\n# TOTAL: {len(lines)}\n" + "\n".join(lines) + "\n")
        if name == speed and not loon:
            dest = target.with_suffix(".mrs")
            if old != body or not dest.exists():
                dest.write_bytes(compile_mrs(values, "domain"))
        target.write_text(body, encoding="utf-8", newline="\n")

