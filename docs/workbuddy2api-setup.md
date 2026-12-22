# workbuddy2api 本机安装（把 WorkBuddy/Qoder 等客户端额度转成本地 API 渠道）

项目：hawklithm/workbuddy2api（MIT，https://github.com/hawklithm/workbuddy2api ）
审计结论（2026-12-22）：外发域名全部为各家官方后端，未发现作者服务器/遥测；
但代码量大、多处自述未验收（Qoder 国内版调用、DuMate/CodeArts 签到领取等），
逆向接口模拟客户端，违反各家条款，有封号风险，维护随时断裂。

## 现状注意
- 需要 Python ≥3.10 + FastAPI/uvicorn/httpx/cryptography 等依赖，macOS 自带 3.9.6 不够，用 uv 建独立环境。
- PyPI 当前是 2.0.8；主干 2.0.9 依赖的 buddy-agent-auth / buddy-agent-checkin 组件尚未发布，
  源码启动要自己 build 两个 wheel。先用 PyPI 2.0.8 小样验证，别一上来追主干。

## 安装与启动（Intel Mac）
1. 装 uv（已装跳过）：`curl -LsSf https://astral.sh/uv/install.sh | sh`
2. 启动（uv 自动拉 Python 3.12 与依赖）：
   `uv run --python 3.12 --with workbuddy2api python -m codebuddy_proxy`
   默认监听 127.0.0.1:8787。保持终端开着，或自行做 launchd 常驻（文件夹别放 Downloads/桌面/文稿）。
3. 浏览器打开管理页 http://127.0.0.1:8787/admin ，按页面引导关联账号
   （浏览器登录/设备授权/关联桌面档案）。凭据只存本机（~/.workbuddy2api/）。
4. 在管理页开启各供应商的自动签到（默认关，逐个手动开）。
5. 验证：
   `curl http://127.0.0.1:8787/v1/models`
   有模型列表即通。再发一条真实对话确认能回、工具调用正常。

## 接入 free-aggregator
- .env 里 WORKBUDDY2API_KEY 任意填（示例已预填）。
- 每天 07:00 更新时 update.py 自动探测 127.0.0.1:8787，通了才把 workbuddy2api
  作为最低优先级渠道（排官方 API 之后）进自动切换链；没启动自动跳过，不影响主力。
- 想立即生效：启动 workbuddy2api 后在 free-aggregator 目录重跑 ./install.sh。
