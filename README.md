# 免费额度聚合网关 v5（签到 + 客户端额度整合版）

零依赖主体：proxy.py 转发+故障转移，update.py 每天 07:00 抓清单。
WorkBuddy 只填一条：接口 http://127.0.0.1:4000/v1，模型 auto（看图 vision），Key 任意填。
后台按到手积分/额度实际过期日排序、短的先用长的后用（2026-12-22 核实）：魔搭Pro→魔搭Flash（每日登录200+绑阿里云50短期魔粒，发放后24小时过期，系统先扣最临近过期的）→OpenRouter免费三条（50次/日，00:00 UTC重置）→Groq（每日上限，滚动重置）→AMD中国站（点数每日北京时间00:00重置）→workbuddy2api（WorkBuddy签到积分仅当月有效、次月1日清零，欢迎积分14天，Free月积分当月有效；Trae国内版签到积分31个自然日、每月登录500分当月有效；渠道内模型偏好 deepseek-v4.1-flash-1214 不变）→SCNet（新客1000万Token到账后30天）→百炼（新人额度每模型约100万Token，90天）→TokenHub（新人免费额度领取后1年，官方文档口径）→智谱（GLM-4.7-Flash长期免费）→NIM两条（已取消积分制、只有速率限制，无到期日）→硅基流动（免费小模型长期免费）。
没填 Key 的渠道自动跳过。自启只注册一个总管服务 com.freeagg.free-aggregator（入口文件 free-aggregator，登录项显示 free-aggregator）：拉起网关+workbuddy2api、崩了自动重启、每天 07:00 更新渠道；旧版四个服务重跑 install.sh 自动清理。
**文件夹必须放主目录**（~/free-aggregator），Downloads/桌面/文稿受 macOS 隐私保护，后台服务读不到。

安装：.env.example 改名 .env 填 Key → 终端运行 ./install.sh → WorkBuddy 测试连接。重跑幂等。

## v5 整合
1. **魔搭自动领魔粒**：每天更新时用 .env 的魔搭 token 以网页登录态触发每日 200+50 魔粒，
   并查余额确认；失败不阻断。开关 MODELSCOPE_AUTO_CLAIM（默认开，=0 关）。
2. **WorkBuddy 自动签到**：默认由 workbuddy2api 管理页的全局自动签到负责（覆盖国内/国外/Trae）；
   checkin/signin.py 只在 .env 里 WORKBUDDY_AUTO_SIGNIN=1 时由总管定时跑（每天 00:05 + 每 4 小时补签），
   两边别同时开。见 checkin/README.md。
3. **workbuddy2api 渠道**：把 WorkBuddy/Qoder 等客户端额度转成本地 127.0.0.1:8787 接口，
   按积分过期日排在每日失效组之后进聚合链（模型偏好 deepseek-v4.1-flash-1214 → deepseek-v4.1-flash → deepseek-v4.1-flash-sg）。安装见 docs/workbuddy2api-setup.md。源码不打包进来，自行 uv 安装。

## 风险（整合前已确认认账）
- 魔搭领取、WorkBuddy 签到、workbuddy2api 都是逆向接口/模拟客户端，**可能违反各家条款，
  有封号/冻结风险**（魔搭是实名绑阿里云账号）；客户端一更新就可能失效，维护会断裂。
- Key 与登录态只存本机；审计未发现把凭据发往非官方地址的代码路径（2026-12-22 审计）。
- 不想冒某一家风险：关对应开关即可，其余渠道不受影响。
