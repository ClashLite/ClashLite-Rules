# ClashLite Rules

[![校验预设](https://github.com/ClashLite/ClashLite-Rules/actions/workflows/validate.yml/badge.svg)](https://github.com/ClashLite/ClashLite-Rules/actions/workflows/validate.yml)

为 [Clash Lite](https://github.com/ClashLite/Clash-Lite) 准备的中国大陆和海外回国分流预设。两套预设共用域名分类，方向相反。这里仅提供 YAML 配置片段，不提供节点或订阅。Clash Lite 按订阅启用智能分流。旧版只加载域名预设，程序清单通过独立的 `applications` 字段提供。

| 使用场景 | 中国大陆服务 | 国际服务及其余流量 | 分流文件 | 可选 DNS |
| --- | --- | --- | --- | --- |
| 在中国大陆使用 | 直连 | 指定代理组 | [mainland.yaml](presets/mainland.yaml) | [大陆 DNS](dns/mainland.yaml) |
| 在海外使用国内服务 | 指定回国组 | 直连 | [overseas.yaml](presets/overseas.yaml) | [海外 DNS](dns/overseas.yaml) |

例如，微信公众平台、哔哩哔哩和网易云音乐使用第一类策略，GitHub、YouTube 和 ChatGPT 使用第二类。两套预设都优先直连已列出的本地地址。回国需要自备中国大陆出口，实际访问权限取决于服务商。

## 使用分流文件

1. 复制当前配置做一份本地副本，使用规则模式。确认内核支持 GEOSITE 和 GEOIP，并已安装 GeoSite 和 Country 数据。
2. 选表中的一份分流文件。将目标 `PROXY` 换成已有代理组或节点的完整名称，或用下方命令生成。国内、海外两套预设不要同时加载。
3. 在副本中合并到唯一的 `rules` 列表，检查配置后再使用。保留自己的节点、代理组、规则提供者和内网例外，勿把片段当作完整订阅导入。

### 与已有规则重合时

规则按顺序取首次匹配。先保留自己的局域网、公司内网、拒绝规则与必要例外。随后选一种合并方式。

- **补充订阅**：保留订阅原有具体规则，将预设中除最后一条 `MATCH` 外的规则放在订阅兜底之前，保留订阅原来的兜底。已有宽泛规则可能提前命中，未分类流量仍遵循原订阅。
- **按预设分流**：在保留的例外后使用完整预设，替换原有通用分流和兜底。不要把要保留的规则放在 `MATCH` 后面。

预设依次匹配 [局域网](rules/private.yaml)、[国内域名](rules/china.yaml)、[国际域名](rules/international.yaml)、可选进程、中国大陆 GeoSite、国内 IP、剩余流量。域名规则覆盖对应子域名。网站分类按常见使用场景维护，跨国服务、共享域名和 CDN 可能需要自定义例外。

## 可选的 DNS 分流

希望沿用订阅或公司 DNS 时，跳过这一步。需要分地区解析时，把对应的 DNS 片段合并到唯一的 `dns` 节点。保留自有内网解析策略、hosts、监听地址和增强模式。仅内核接管的 DNS 请求受此配置影响。

| 查询 | 中国大陆预设 | 海外回国预设 |
| --- | --- | --- |
| GeoSite CN 或 .cn 域名 | 阿里 DNS、DNSPod | 阿里 DNS、DNSPod |
| 其他域名 | Cloudflare、Google | Cloudflare、Google |
| 代理节点域名 | 国内 DoH | 国际 DoH |
| 解析上游服务器名称的引导 DNS | 223.5.5.5、119.29.29.29 | 1.1.1.1、8.8.8.8 |

普通查询使用 DNS over HTTPS，启用 `respect-rules`，上游连接按路由规则选择出口。节点域名由 `proxy-server-nameserver` 单独解析。引导 DNS 使用普通 DNS，可能暴露上游名称。DNS 分类依据 GeoSite 和后缀，与显式网站清单可能存在差异。原订阅若提前匹配上游地址，实际路径也会变化。

上游地址参考 [阿里云文档](https://help.aliyun.com/en/vod/developer-reference/faq-about-apsaravideo-player-for-web-1)、[Cloudflare](https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/make-api-requests/) 和 [Google Public DNS](https://developers.google.com/speed/public-dns/docs/secure-transports)。

## 生成自己的规则

使用 Python 3.10 或更高版本，在仓库根目录运行。输出仅含 `rules`，不会访问订阅或修改系统代理。为避免误覆盖，输出文件必须尚不存在。

```sh
python -m pip install -r requirements.txt
python scripts/build.py --preset mainland --group "节点选择" --output local.yaml
```

海外回国示例，额外启用 Windows 进程规则。

```sh
python scripts/build.py --preset overseas --group "回国专线" --apps windows --output return.yaml
```

[进程清单](applications/) 支持 `windows`、`macos`、`linux`。生成脚本默认不加程序，传入 `--apps` 后使用对应平台的进程名。应用内以「使用应用程序规则」勾选状态为准。域名优先于预设进程，例如在国内聊天软件中下载 GitHub 附件，仍按 GitHub 域名分流。未收录的域名可能跟随应用。同名进程无法区分，不要添加通用浏览器、解释器、系统服务和代理内核。

### 软件源和模型下载

- 追踪索引、重定向和最终文件域名，例如 GitHub 的 `release-assets.githubusercontent.com`、pip 的 `files.pythonhosted.org`、Gradle 插件、Rust 和 Go 模块、Docker 镜像及 Hugging Face 模型文件。优先添加服务专属域名，避免为单一下载站加入整个共享云存储后缀。
- 官方海外源按国际服务处理，清华、科大、阿里云、华为云、npmmirror、rsproxy 等国内镜像按国内服务处理。GLM 国内开放平台 `open.bigmodel.cn` 和国际站 `api.z.ai` 分开判断。
- 域名覆盖的回归样例见 [下载与镜像测试](scripts/test_rules.py)。新增生态时同时补充真实主机名和两套预设的预期结果。

## 维护规则

编辑 `rules/` 或 `applications/` 下的分类文件，DNS 在 `dns/` 中独立维护。不要直接编辑生成的 `presets/` 和 [manifest.json](manifest.json)。清单列出了相对路径、规则数和 SHA-256。需要固定版本时，从同一提交读取清单和文件。

```sh
python scripts/build.py --write
python scripts/build.py --check
python -m unittest discover -s scripts -v
```

每次推送和拉取请求都会校验配置、域名重叠、规则方向、进程覆盖、DNS 上游策略和生成文件一致性。请勿提交订阅链接、节点信息或私人配置。
