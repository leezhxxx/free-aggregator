# WorkBuddy 自动签到（待放入 signin.py）

计划引入 88lin/workbuddy-auto-signin 的 signin.py（MIT，Copyright (c) 2026 88lin，
https://github.com/88lin/workbuddy-auto-signin ，锁定 commit 276e45f4c9a8019161da04a0ef235db2f5631bcc，
2026-12-19）。放入本目录后重跑 ../install.sh 即自动注册 launchd
（每天 00:05 + 每 4 小时轮询补签，.env 里 WORKBUDDY_AUTO_SIGNIN=0 可关）。
不启用 Server酱通知（不要设 WORKBUDDY_SERVERCHAN_SENDKEY）。

本文件存在时签到未启用；install.sh 检测到 signin.py 才注册定时任务。
风险：签到接口为逆向所得、模拟客户端，可能违反腾讯条款，有封号风险；
客户端更新可能使脚本失效，需跟随上游仓库更新。
