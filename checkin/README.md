# WorkBuddy 自动签到

`signin.py` 来自 88lin/workbuddy-auto-signin（MIT，Copyright (c) 2026 88lin，
https://github.com/88lin/workbuddy-auto-signin ），锁定 commit
276e45f4c9a8019161da04a0ef235db2f5631bcc（2026-12-19），原样复制未改动，
SHA-256 c7de32b0459facb7f10668a5d2c4300a0c9ad9ccf50073760595ef47d0682187。
经用户 2026-12-22 明确同意 vendoring 进本包。

默认不启用：签到归 workbuddy2api 管理页全局自动签到（覆盖国内/国外/Trae）。
仅作备用：.env 里 WORKBUDDY_AUTO_SIGNIN=1 后重跑 ../install.sh，总管每天 00:05 + 每 4 小时跑它（只签国内版，两边别同时开）。
脚本只读本机 WorkBuddy 登录态、只打腾讯官方域名；不启用 Server酱通知
（不要设 WORKBUDDY_SERVERCHAN_SENDKEY）。

风险：签到接口为逆向所得、模拟客户端，可能违反腾讯条款，有封号风险；
客户端更新可能使脚本失效，需跟随上游仓库更新（更新时重新锁定 commit 并审计）。
