# qx-rules

每天自动把 [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat)（与 mihomo / Nikki 同源）转换成 iOS 代理软件能用的规则。

| 文件夹 | 格式 | 用途 |
|---|---|---|
| `loon/` | Loon（`DOMAIN-SUFFIX,x` / `IP-CIDR,x,no-resolve`） | **主用** |
| `rules/` | Quantumult X（`host-suffix, x, 策略`） | 备用 / 给朋友 |

- 更新时间：QX 规则北京时间 04:00（`update.yml`），Loon 规则 04:30（`update-loon.yml`）。
- 引用地址：`https://testingcf.jsdelivr.net/gh/huashiren88/qx-rules@main/loon/<名>.list`（QX 把 `loon/` 换成 `rules/`）。
- 新增规则集：改 `convert.py` 里的 `GEOSITE` / `GEOIP` 列表，两种格式会一起生成。
- 仓库名保留 `qx-rules` 不改，避免所有配置里的规则地址失效。

### 语音与游戏 IP 规则

- [OpenAI 官方语音清单](https://openai.com/chatgpt-voice.json) 由现有两个每日任务调用 `voice.py` 转换。只收公网 IPv4 /32。清单为空、重复、较上次减少超过 20% 或下载转换失败时保留上版，并在任务中警告。
- `rules/geoip-openai-voice.mrs` 是纯 IP 集，使用时需在配置中同时限定 UDP 和目标端口 3478。`loon/geoip-openai-voice.list` 已含这两个条件。`rules/geoip-openai-voice.list` 供 QX 按 IP 匹配，覆盖这些地址的所有端口。三者仅针对语音清单。
- MRS 随 QX 更新。Linux x86-64 默认使用固定版本并校验 SHA-256 的 Mihomo，本地可用环境变量 `MIHOMO` 指向已有内核。
- `loon/geoip-valve.list`、`rules/geoip-valve.list` 跟随 MetaCubeX 的 AS32590 双栈网段。
