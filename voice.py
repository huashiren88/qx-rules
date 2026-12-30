"""从 OpenAI 官方语音清单生成 QX、Mihomo 和 Loon 规则。"""
import gzip
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.request import urlopen

SOURCE = "https://openai.com/chatgpt-voice.json"
NAME = "geoip-openai-voice"
CORE = "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.35/mihomo-linux-amd64-v1.19.35.gz"
SHA256 = "1230ba33f77f9da3a79583a4ebaacf12c4fb61884a4e9f178e96ced3f685f72a"


def compile_mrs(cidrs, behavior="ipcidr"):
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp, "ips.txt"), Path(tmp, "ips.mrs")
        src.write_text("\n".join(cidrs) + "\n", encoding="ascii")
        core = os.environ.get("MIHOMO")
        if not core:
            with urlopen(CORE, timeout=120) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != SHA256:
                raise ValueError("mihomo SHA-256 mismatch")
            core = Path(tmp, "mihomo")
            core.write_bytes(gzip.decompress(data))
            core.chmod(0o700)
        subprocess.run([core, "convert-ruleset", behavior, "text", src, dst], check=True)
        data = dst.read_bytes()
        if not data.startswith(b"\x28\xb5\x2f\xfd"):
            raise ValueError("invalid MRS")
        return data


def update(folder):
    target = Path(folder, NAME + ".list")
    mrs = None
    try:
        with urlopen(SOURCE, timeout=60) as r:
            rows = json.load(r)["prefixes"]
        ips = set()
        for row in rows:
            addr = ipaddress.IPv4Network(row["ipv4Prefix"])
            if set(row) != {"ipv4Prefix"} or addr.prefixlen != 32 or not addr.is_global or addr.is_multicast:
                raise ValueError("expected public IPv4 /32")
            ips.add(addr)
        old = target.read_text(encoding="utf-8") if target.exists() else ""
        previous = sum(1 for line in old.splitlines() if line and not line.startswith("#"))
        if not ips or len(ips) != len(rows) or len(ips) < previous * 0.8:
            raise ValueError(f"unexpected address count: {previous} -> {len(ips)}")
        cidrs = [str(ip) for ip in sorted(ips)]
        if folder == "loon":
            lines = [f"AND,((PROTOCOL,UDP),(DEST-PORT,3478),(IP-CIDR,{c},no-resolve))" for c in cidrs]
        else:
            lines = [f"ip-cidr, {c}, {NAME}, no-resolve" for c in cidrs]
        content = f"# NAME: {NAME}\n# SOURCE: {SOURCE}\n# TOTAL: {len(lines)}\n" + "\n".join(lines) + "\n"
        if folder == "rules" and (old != content or not target.with_suffix(".mrs").exists()):
            mrs = compile_mrs(cidrs)
    except Exception as exc:
        if not target.exists():
            raise
        print(f"::warning::Keep previous {NAME} in {folder}: {exc}")
        return
    if mrs is not None:
        target.with_suffix(".mrs").write_bytes(mrs)
    target.write_text(content, encoding="utf-8", newline="\n")
    if folder == "loon":
        name = NAME + "-dual"
        tcp = [f"AND,((PROTOCOL,TCP),(DEST-PORT,443),(IP-CIDR,{c},no-resolve))" for c in cidrs]
        header = f"# NAME: {name}\n# SOURCE: {SOURCE}\n# TOTAL: {len(lines) + len(tcp)}\n"
        Path(folder, name + ".list").write_text(header + "\n".join(lines + tcp) + "\n",
                                                encoding="utf-8", newline="\n")
