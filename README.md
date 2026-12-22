<div align="center">

# ⚡ free-aggregator

**把散落在十几个平台的免费大模型额度，聚合成一个接口。**

填一次 Key，之后只用一个地址、一个模型名 `auto` ——
哪家额度先过期先花哪家，哪家挂了自动切下一家。

![macOS](https://img.shields.io/badge/macOS-%E4%BB%85%E6%94%AF%E6%8C%81-black?logo=apple)
![Python](https://img.shields.io/badge/Python-%E9%9B%B6%E4%BE%9D%E8%B5%96%E6%A0%87%E5%87%86%E5%BA%93-3776AB?logo=python&logoColor=white)
![Channels](https://img.shields.io/badge/%E6%B8%A0%E9%81%93-15_%E6%9D%A1-brightgreen)
![License](https://img.shields.io/badge/%E7%AC%AC%E4%B8%89%E6%96%B9%E7%BB%84%E4%BB%B6-MIT-blue)

</div>

---

## 😖 痛点

- 免费额度到处都是：魔搭、OpenRouter、Groq、百炼、智谱……每家一个 Key、一个接口，客户端里要配十几遍。
- 额度还会**过期**：魔粒 24 小时清零、每日额度不用白不用、签到积分月底作废 —— 手动根本花不完顺序。
- 每天还要手动登录领魔粒、签到，漏一天亏一天。

## ✨ 它帮你做什么

| | |
|---|---|
| 🔌 **一个接口** | 客户端只填 `http://127.0.0.1:4000/v1` + 模型 `auto`（看图用 `vision`），Key 任意填 |
| ⏳ **按过期日花额度** | 15 条%E6%B8%A0%E9%81%93按「到手积分实际过期日」排序：先花要过期的，长期免费的垫底 |
| 🔁 **自动故障转移** | 限流、报错、超时自动切下一家，你无感 |
| 🎁 **自动领取** | 魔搭魔粒每天自动领（200 + 绑阿里云 50），不用再手动登录 |
| 🆕 **模型自动跟新** | 每天 07:00 拉最新%E6%B8%A0%E9%81%93清单，OpenRouter/NIM 免费模型自动挑最新 |
| 🪶 **极轻** | 主体零依赖，只用 macOS 自带 Python 标准库；自启只占一个登录项 |
| 🔒 **Key 不出本机** | 所有 Key 只存在你电脑的 `.env` 里，网关只监听 `127.0.0.1` |

## 🚀 30 秒上手

> ⚠️ 文件夹必须放在主目录 `~/free-aggregator`，不要放 Downloads / 桌面 / 文稿
> （macOS 隐私保护会让后台服务读不到脚本）。

```bash
git clone https://github.com/leezhxxx/free-aggregator.git ~/free-aggregator
cd ~/free-aggregator
cp .env.example .env        # 打开 .env，把你有的 Key 填进去，没填的%E6%B8%A0%E9%81%93自动跳过
./install.sh                # 注册自启 + 启动网关，看到「网关已启动」就是成了
```

然后在你的客户端（WorkBuddy / Cherry Studio / 任何 OpenAI 兼容客户端）里加一个自定义模型：

| 填什么 | 值 |
|---|---|
| 接口地址 | `http://127.0.0.1:4000/v1` |
| 模型名 | `auto`（发图片时用 `vision`） |
| API Key | 任意填，比如 `sk-local` |

验证一下网关活着：

```bash
curl http://127.0.0.1:4000/v1/models
# {"object": "list", "data": [{"id": "auto", ...}, {"id": "vision", ...}]}
```

完事。以后开机自动运行，每天 07:00 自动更新%E6%B8%A0%E9%81%93、自动领魔粒，不用再管它。

## 📋 %E6%B8%A0%E9%81%93一览（按使用顺序）

排序原则一句话：**先花会过期的，长期免费的留着兜底。**

| 顺序 | 平台 | 默认模型 | 额度过期 | 领 Key |
|---|---|---|---|---|
| 1–2 | 魔搭 ModelScope | DeepSeek-V4-Pro / V4.1-Flash | 魔粒 **24 小时** | [访问令牌](https://modelscope.cn/my/myaccesstoken)（需绑已实名阿里云） |
| 3–5 | OpenRouter 免费模型 ×3 | 每天自动挑最新 | 每日重置 | [Keys](https://openrouter.ai/settings/keys) |
| 6 | Groq | gpt-oss-120b | 每日重置 | [Keys](https://console.groq.com/keys)（大陆可能连不上，连不上自动跳过） |
| 7 | AMD 中国站 | DeepSeek-V4.1-Flash（看图） | 每日重置 | [开发者计划](https://developer.amd.com.cn/radeon) |
| 8 | workbuddy2api（可选） | deepseek-v4.1-flash-1214 | 签到积分当月清零 | 见下方进阶节 |
| 9 | SCNet 国家超算 | GLM-5.3-Flash | 新客额度到账后 30 天 | [控制台](https://www.scnet.cn/ui/llm/) |
| 10 | 阿里百炼 | deepseek-v4.1-flash | 新人额度约 90 天 | [百炼控制台](https://bailian.console.aliyun.com)（先开「免费额度用完即停」） |
| 11 | 腾讯 TokenHub | GLM 系列 | 新人额度约 1 年 | [TokenHub](https://console.cloud.tencent.com/tokenhub) |
| 12 | 智谱 | glm-4.7-flash | 长期免费 | [开放平台](https://open.bigmodel.cn/) |
| 13–14 | NVIDIA NIM ×2 | 每天自动挑 | 只有速率限制 | [build.nvidia.com](https://build.nvidia.com) |
| 15 | 硅基流动 | Xing4.0-29B | 长期免费 | [API 密钥](https://cloud.siliconflow.cn/account/ak) |

只填一两家的 Key 也能跑，填得越多，链越长、越不容易断。

## 🧩 进阶（可选）：把客户端额度也聚合进来

WorkBuddy、Trae、Qoder 这类客户端里的积分，本来只能在客户端里花。
装上 [workbuddy2api](docs/workbuddy2api-setup.md) 后，它会变成链上的一条%E6%B8%A0%E9%81%93
（默认挑 `deepseek-v4.1-flash-1214`），签到也由它全局自动完成。
不装完全不影响其余 14 条%E6%B8%A0%E9%81%93。

## ⚙️ 配置开关（都在 `.env` 里）

| 开关 | 默认 | 说明 |
|---|---|---|
| `MODELSCOPE_AUTO_CLAIM` | `1` | 魔搭魔粒自动领取，`=0` 关闭 |
| `WORKBUDDY2API_AUTOSTART` | `1` | 总管自动拉起 workbuddy2api（需装 [uv](https://docs.astral.sh/uv/)），`=0` 关闭 |
| `WORKBUDDY_AUTO_SIGNIN` | `0` | 备用签到脚本，签到已归 workbuddy2api，一般不用开 |
| `MANIFEST_URL` | 本仓库清单 | 删掉这行 = 纯本地运行，不再拉远程清单 |

改完 `.env` 重跑一次 `./install.sh` 生效（幂等，随便重跑）。

## 🏗️ 架构

```
你的客户端 ──▶ 127.0.0.1:4000 (proxy.py 网关)
                  │  按过期顺序逐家试，失败自动切下一家
                  ├─▶ 魔搭 / OpenRouter / Groq / AMD / 百炼 / 智谱 / …（直连各家官方接口）
                  └─▶ 127.0.0.1:8787 workbuddy2api（可选，客户端额度）

总管 free-aggregator（唯一登录项）：拉起网关 + workbuddy2api，崩了自动重启
每天 07:00：领魔粒 → 拉最新清单 → 生成%E6%B8%A0%E9%81%93 → 重启网关
GitHub Actions 每天刷新清单里的 OpenRouter / NIM 最新免费模型
```

## ❓ 常见问题

**装完网关连不上？**
先看文件夹是不是在 `~/free-aggregator`。在 Downloads/桌面/文稿里，后台服务会被 macOS 隐私保护拦住，挪到主目录重跑 `./install.sh`。

**某条%E6%B8%A0%E9%81%93一直失败？**
看 `supervisor.log` 和 `gateway.log`。海外%E6%B8%A0%E9%81%93（OpenRouter、Groq、NIM）需要代理能通，脚本会自动读 macOS 系统代理；没填 Key 的%E6%B8%A0%E9%81%93会自动跳过，不算故障。

**%E6%B8%A0%E9%81%93数突然变少？**
多半是远程清单没拉到或某家模型列表抓取失败，看 `supervisor.log` 当天 07:00 的输出；重跑 `./install.sh` 即可重新生成。

**怎么停掉它？**
系统设置 → 通用 → 登录项与扩展，关掉 `free-aggregator`；或终端执行
`launchctl bootout gui/$(id -u)/com.freeagg.free-aggregator`。

## ⚠️ 免责声明

- 本项目与各平台无任何官方关系。魔搭自动领取、WorkBuddy 签到、workbuddy2api
  属于模拟客户端/逆向接口，**可能违反各家服务条款，有封号或冻结风险**，
  客户端更新后也可能失效。不想冒某家的风险，关掉对应开关即可，其余%E6%B8%A0%E9%81%93不受影响。
- 各平台免费额度的规则、有效期以官方最新说明为准，本 README 的数字为 2026-12-22 核实值。
- Key 和登录态只存本机，请勿把 `.env` 提交到任何仓库或发给任何人。

## 📄 License

本仓库自有代码可自由使用。%E7%AC%AC%E4%B8%89%E6%96%B9%E7%BB%84%E4%BB%B6：

- `checkin/signin.py` 来自 [88lin/workbuddy-auto-signin](https://github.com/88lin/workbuddy-auto-signin)（MIT，Copyright (c) 2026 88lin），原样复制，出处见 [checkin/README.md](checkin/README.md)。
- workbuddy2api 为外部项目 [hawklithm/workbuddy2api](https://github.com/hawklithm/workbuddy2api)（MIT），不打包在本仓库内，自行安装。
