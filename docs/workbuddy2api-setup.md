# workbuddy2api 本机安装（把 WorkBuddy/Qoder 等客户端额度转成本地 API 渠道）

项目：hawklithm/workbuddy2api（MIT，https://github.com/hawklithm/workbuddy2api ）
审计结论（2026-12-22）：外发域名全部为各家官方后端，未发现作者服务器/遥测；
但代码量大、多处自述未验收（Qoder 国内版调用、DuMate/CodeArts 签到领取等），
逆向接口模拟客户端，违反各家条款，有封号风险，维护随时断裂。

## 现状注意
- 需要 Python ≥3.10 + FastAPI/uvicorn/httpx/cryptography 等依赖，macOS 自带 3.9.6 不够，用 uv 建独立环境。
- PyPI 已有 2.0.9。Intel Mac 必须钉 cryptography==44.0.3：51 版无 Intel 预编译包，
  uv 会现编译 Rust 并大概率失败。总管 supervisor.py 拉起时已带这个钉版。

## 安装与启动（Intel Mac）
1. 装 uv（已装跳过）：`curl -LsSf https://astral.sh/uv/install.sh | sh`
2. 启动：不用手动开终端。free-aggregator 的 ./install.sh 只注册一个总管服务
   com.freeagg.free-aggregator，由它拉起 workbuddy2api（崩溃自动重启，日志 workbuddy2api.log，
   环境变量已带代理 127.0.0.1:1082），等价命令：
   `uv run --no-project --python 3.12 --with workbuddy2api==2.0.9 --with "cryptography==44.0.3" python -m codebuddy_proxy`
   默认监听 127.0.0.1:8787。关自启：.env 里 WORKBUDDY2API_AUTOSTART=0 后重跑 ./install.sh。
   没装 uv 时总管跳过拉起它（supervisor.log 有提示），装好 uv 重跑 ./install.sh 即可。
3. 浏览器打开管理页 http://127.0.0.1:8787/admin ，按页面引导关联账号
   （浏览器登录/设备授权/关联桌面档案）。凭据只存本机（~/.workbuddy2api/）。
4. **开启管理页里的全局自动签到**（覆盖 WorkBuddy 国内/国外/Trae），.env 里
   WORKBUDDY_AUTO_SIGNIN 保持 0。checkin/signin.py 只签国内版且与全局签到重复，
   两边都开会同一天重复签到、多一倍异常请求。
5. 验证：
   `curl http://127.0.0.1:8787/v1/models`
   有模型列表即通。再发一条真实对话确认能回、工具调用正常。

## 接入 free-aggregator
- .env 里 WORKBUDDY2API_KEY 任意填（示例已预填）。
- 每天 07:00 更新时 update.py 自动探测 127.0.0.1:8787，通了才把 workbuddy2api
  按积分过期日排在每日失效组之后进自动切换链，模型偏好 deepseek-v4.1-flash（1M 上下文）→
  deepseek-v4.1-flash-1214（116K）→ deepseek-v4.1-flash-sg（精确 id 优先）；没启动自动跳过，走其余渠道。
- 想立即生效：重跑 ./install.sh（总管重启后先拉 workbuddy2api、等 8787 响应，再跑渠道更新，
  本次就能把渠道进链；首次拉依赖超时的话等它起来再重跑一次）。
