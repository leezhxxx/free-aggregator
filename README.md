# 免费额度聚合网关 v4（清单自动更新版）

零依赖：只用 macOS 自带 Python，不装 LiteLLM、不装 uv、不装 Docker。
两个小脚本：proxy.py 转发+故障转移，update.py 每天 07:00 抓清单。

WorkBuddy 只填一条：接口 http://127.0.0.1:4000/v1，模型 auto（看图 vision），Key 任意填。
后台顺序：魔搭Pro→魔搭Flash→百炼→TokenHub→SCNet→智谱→OpenRouter→NIM→Groq→AMD→硅基流动。
没填 Key 的渠道自动跳过。开机自启，崩了自动拉起。

安装：.env.example 改名 .env 填 Key → 终端运行 ./install.sh → WorkBuddy 测试连接。

v4 新增：渠道表抽成 manifest.json。每天更新时先拉远程清单（.env 里填 MANIFEST_URL），
再用你填的 Key 查各平台 /models 自动挑最新模型；新平台进清单后，你填上它的 Key 即自动启用，
没填的写在 missing-keys.txt 里提醒。拉不到远程清单时自动用本地副本，不影响使用。
