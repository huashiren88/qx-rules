"""把 MetaCubeX 规则集转换成 Quantumult X 格式，输出到 rules/ 目录。
GitHub Actions 每天运行一次（见 .github/workflows/update.yml）。"""
import os
import urllib.request

BASE = "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta"

# 与 Nikki 配置里用到的规则集一一对应
GEOSITE = [
    "private", "google-gemini", "anthropic", "hcaptcha", "category-ai-!cn", "telegram", "youtube", "netflix",
    "apple-intelligence", "apple@cn", "apple", "twitter", "instagram", "facebook", "tiktok", "disney",
    "spotify", "amazon@cn", "amazon", "paypal", "github", "category-cryptocurrency", "bilibili",
    "linkedin", "onedrive", "xbox", "google-scholar", "category-scholar-!cn",
    "microsoft@cn", "microsoft", "nvidia", "google", "fastly", "duolingo", "steam@cn", "steam",
    "nintendo@cn", "nintendo", "epicgames", "playstation", "hbo", "mytvsuper",
    "bahamut", "primevideo", "talkatone", "category-emby", "category-communication",
    "category-social-media-!cn", "category-game-platforms-download", "xunlei",
    "speedtest", "category-speedtest", "tencent", "bytedance", "alibaba", "baidu",
    "xiaohongshu", "jd", "pinduoduo", "meituan", "kuaishou", "sina", "zhihu",
    "category-games@cn", "netease", "mihoyo", "taptap", "iqiyi", "youku", "douyu",
    "huya", "huawei", "xiaomi", "category-pt", "category-public-tracker", "tracker", "cn",
    "reddit", "category-porn", "category-games", "category-ecommerce",
    "category-entertainment", "category-dev", "geolocation-!cn",
    # 国内大厂的海外业务（@!cn 标签，2026-11-01 加）：放在各公司直连规则前走代理
    "bilibili@!cn", "bytedance@!cn", "tencent@!cn", "alibaba@!cn", "huawei@!cn", "sina@!cn",
    "jd@!cn", "xiaohongshu@!cn", "xiaomi@!cn", "netease@!cn", "taptap@!cn", "iqiyi@!cn",
    # Roblox 走 Steam 组（2026-11-03 加）
    "roblox",
    "huggingface", "teamviewer", "wise", "futu", "itiger", "oracle",
]
# (输出名, 源路径)
GEOIP = [
    ("private", "geo/geoip/private"), ("cn", "geo/geoip/cn"), ("telegram", "geo/geoip/telegram"),
    ("cn-without-bgp", "geo/geoip/cn-without-bgp"),
    ("twitter", "geo/geoip/twitter"), ("facebook", "geo/geoip/facebook"),
    ("google", "geo/geoip/google"), ("netflix", "geo/geoip/netflix"),
    ("apple", "geo-lite/geoip/apple"),
    ("valve", "asn/AS32590"),
    ("roblox", "asn/AS22697"),  # Roblox 游戏服务器网段（AS22697），2026-11-03 加
]


def fetch(path):
    url = f"{BASE}/{path}.list"
    with urllib.request.urlopen(url, timeout=60) as r:
        return [l.strip() for l in r.read().decode("utf-8").splitlines()
                if l.strip() and not l.startswith("#")]


def write(name, lines, src):
    os.makedirs("rules", exist_ok=True)
    with open(f"rules/{name}.list", "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# NAME: {name}\n# SOURCE: MetaCubeX/meta-rules-dat {src}\n# TOTAL: {len(lines)}\n")
        f.write("\n".join(lines) + "\n")


def check_cn(folder, name, lines):
    if name not in ("cn", "cn-without-bgp"):
        return
    from pathlib import Path

    def count(rows):
        return sum(r.startswith(("IP-CIDR6,", "ip6-cidr,")) for r in rows)

    target = Path(folder, f"geoip-{name}.list")
    previous = count(target.read_text(encoding="utf-8").splitlines()) if target.exists() else 0
    current = count(lines)
    if not current or current < 0.8 * previous:
        raise ValueError(f"unexpected IPv6 shrinkage in {name}")


def foreign6(folder, write):
    """生成 2000::/3 扣除本次两份中国 IPv6 库后的互斥网段。缺库时让任务失败，不提交。"""
    from ipaddress import IPv6Network, collapse_addresses, summarize_address_range
    from pathlib import Path

    public = IPv6Network("2000::/3")
    nets = []
    for source in ("cn", "cn-without-bgp"):
        rows = Path(folder, f"geoip-{source}.list").read_text(encoding="utf-8").splitlines()
        part = [IPv6Network(line.split(",")[1].strip()) for line in rows
                if line.startswith(("IP-CIDR6,", "ip6-cidr,"))]
        part = [net for net in part if net.subnet_of(public)]
        if not part:
            raise ValueError(f"missing public IPv6 in {source}")
        nets.extend(part)
    cursor = public.network_address
    end = public.broadcast_address
    result = []
    for net in collapse_addresses(nets):
        if cursor < net.network_address:
            result.extend(summarize_address_range(cursor, net.network_address - 1))
        cursor = net.broadcast_address + 1
    if cursor <= end:
        result.extend(summarize_address_range(cursor, end))
    if not result:
        raise ValueError("empty IPv6 complement")
    lines = [f"IP-CIDR6,{net},no-resolve" if folder == "loon"
             else f"ip6-cidr, {net}, reject, no-resolve" for net in result]
    write("geoip-foreign6", lines, "2000::/3 minus geo/geoip/{cn,cn-without-bgp}")


def main():
    for n in GEOSITE:
        out = []
        for d in fetch(f"geo/geosite/{n}"):
            if d.startswith("+."):
                out.append(f"host-suffix, {d[2:]}, {n}")
            else:
                out.append(f"host, {d}, {n}")
        write(f"geosite-{n}", out, f"geosite/{n}")
    for name, path in GEOIP:
        out = []
        for c in fetch(path):
            kind = "ip6-cidr" if ":" in c else "ip-cidr"
            out.append(f"{kind}, {c}, geoip-{name}, no-resolve")
        check_cn("rules", name, out)
        write(f"geoip-{name}", out, path)


if __name__ == "__main__":
    main()
    foreign6("rules", write)
    from voice import update
    update("rules")
    import downloads
    downloads.update("rules")
