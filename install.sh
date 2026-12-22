#!/bin/zsh
# 一次性：注册开机自启 + 每天 07:00 抓取更新。零依赖，不装任何东西。
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
case "$DIR" in
  "$HOME/Downloads/"*|"$HOME/Desktop/"*|"$HOME/Documents/"*)
    echo "警告：文件夹在 Downloads/桌面/文稿，macOS 隐私保护会让后台服务读不到脚本。"
    echo "先挪到主目录再装： mv \"$DIR\" ~/free-aggregator && cd ~/free-aggregator && ./install.sh"
    exit 1 ;;
esac
[ -f "$DIR/.env" ] || { echo "先把 .env.example 改名为 .env 并填 Key"; exit 1; }
mkdir -p ~/Library/LaunchAgents
# 幂等注册 launchd 服务：bootout 后等旧服务卸干净再 bootstrap（紧接着 bootstrap 会报
# Bootstrap failed: 5 Input/output error）；重试几次仍失败就 kickstart 已加载的服务，
# 再不行打印警告继续——单个服务注册失败绝不中断 install，渠道更新必须跑完。
register_service() {
  local label="$1" plist="$2" i
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  sleep 1
  for i in 1 2 3; do
    if launchctl bootstrap "gui/$(id -u)" "$plist" 2>/dev/null; then
      return 0
    fi
    sleep 2
  done
  if launchctl kickstart -k "gui/$(id -u)/$label" 2>/dev/null; then
    echo "警告：$label 重新注册失败，已重启现有服务继续"
    return 0
  fi
  echo "警告：$label 注册失败（plist 已写入 ~/Library/LaunchAgents，重启 Mac 后会自动加载），继续安装"
  return 0
}
# workbuddy2api 开机自启（.env 开关 WORKBUDDY2API_AUTOSTART 默认开，=0 关闭）
# Intel Mac 必须钉 cryptography==44.0.3（51 无 Intel 预编译包，会现编译 Rust 失败）
if grep -q '^WORKBUDDY2API_AUTOSTART=0' "$DIR/.env"; then
  launchctl bootout gui/$(id -u)/com.freeagg.workbuddy2api 2>/dev/null || true
  echo "workbuddy2api 自启已关闭（WORKBUDDY2API_AUTOSTART=0）"
else
  UV_BIN="$(command -v uv 2>/dev/null || true)"
  [ -n "$UV_BIN" ] || { [ -x "$HOME/.local/bin/uv" ] && UV_BIN="$HOME/.local/bin/uv"; }
  [ -n "$UV_BIN" ] || { [ -x /opt/homebrew/bin/uv ] && UV_BIN=/opt/homebrew/bin/uv; }
  [ -n "$UV_BIN" ] || { [ -x /usr/local/bin/uv ] && UV_BIN=/usr/local/bin/uv; }
  if [ -z "$UV_BIN" ]; then
    echo "workbuddy2api 自启未注册：没找到 uv，先装 uv（curl -LsSf https://astral.sh/uv/install.sh | sh）再重跑 ./install.sh"
  else
    cat > ~/Library/LaunchAgents/com.freeagg.workbuddy2api.plist <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.freeagg.workbuddy2api</string>
<key>ProgramArguments</key><array><string>$UV_BIN</string><string>run</string><string>--python</string><string>3.12</string><string>--with</string><string>workbuddy2api</string><string>--with</string><string>cryptography==44.0.3</string><string>python</string><string>-m</string><string>codebuddy_proxy</string></array>
<key>WorkingDirectory</key><string>$DIR</string>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>EnvironmentVariables</key><dict>
<key>HTTPS_PROXY</key><string>http://127.0.0.1:1082</string>
<key>HTTP_PROXY</key><string>http://127.0.0.1:1082</string>
<key>PATH</key><string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
</dict>
<key>StandardOutPath</key><string>$DIR/workbuddy2api.log</string>
<key>StandardErrorPath</key><string>$DIR/workbuddy2api.log</string>
</dict></plist>
PLIST
    register_service com.freeagg.workbuddy2api ~/Library/LaunchAgents/com.freeagg.workbuddy2api.plist
    echo "workbuddy2api 自启已注册（开机自启 + 崩溃重启，日志 workbuddy2api.log）"
    # 等它起来再跑渠道更新，这样本次 install 就能把渠道进链（首次 uv 拉依赖可能超过等待，超时不阻断）
    for i in $(seq 1 30); do
      curl -s -m 2 http://127.0.0.1:8787/v1/models >/dev/null 2>&1 && break
      sleep 2
    done
    if curl -s -m 2 http://127.0.0.1:8787/v1/models >/dev/null 2>&1; then
      echo "workbuddy2api 已在 127.0.0.1:8787 响应"
    else
      echo "workbuddy2api 还没起来（首次拉依赖较慢或看 workbuddy2api.log），起来后重跑 ./install.sh 渠道即进链"
    fi
  fi
fi
python3 "$DIR/update.py" || echo "警告：渠道更新失败，继续注册服务（稍后重跑 ./install.sh）"
cat > ~/Library/LaunchAgents/com.freeagg.gateway.plist <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.freeagg.gateway</string>
<key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$DIR/proxy.py</string></array>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>StandardOutPath</key><string>$DIR/gateway.log</string>
<key>StandardErrorPath</key><string>$DIR/gateway.log</string>
</dict></plist>
PLIST
cat > ~/Library/LaunchAgents/com.freeagg.update.plist <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.freeagg.update</string>
<key>ProgramArguments</key><array><string>/bin/zsh</string><string>-c</string>
<string>python3 $DIR/update.py && launchctl kickstart -k gui/\$(id -u)/com.freeagg.gateway</string></array>
<key>StartCalendarInterval</key><dict><key>Hour</key><integer>7</integer><key>Minute</key><integer>0</integer></dict>
<key>StandardOutPath</key><string>$DIR/update.log</string>
<key>StandardErrorPath</key><string>$DIR/update.log</string>
</dict></plist>
PLIST
register_service com.freeagg.gateway ~/Library/LaunchAgents/com.freeagg.gateway.plist
register_service com.freeagg.update ~/Library/LaunchAgents/com.freeagg.update.plist
# WorkBuddy 自动签到（checkin/signin.py 存在且 .env 开关未关时注册；每天 00:05 + 每 4 小时轮询补签）
if [ -f "$DIR/checkin/signin.py" ] && ! grep -q '^WORKBUDDY_AUTO_SIGNIN=0' "$DIR/.env"; then
  cat > ~/Library/LaunchAgents/com.freeagg.checkin.plist <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.freeagg.checkin</string>
<key>ProgramArguments</key><array><string>/usr/bin/python3</string><string>$DIR/checkin/signin.py</string><string>auto</string></array>
<key>WorkingDirectory</key><string>$DIR/checkin</string>
<key>StartCalendarInterval</key><dict><key>Hour</key><integer>0</integer><key>Minute</key><integer>5</integer></dict>
<key>StartInterval</key><integer>14400</integer>
<key>RunAtLoad</key><true/>
<key>EnvironmentVariables</key><dict><key>PYTHONIOENCODING</key><string>utf-8</string></dict>
<key>StandardOutPath</key><string>$DIR/checkin/signin.out.log</string>
<key>StandardErrorPath</key><string>$DIR/checkin/signin.err.log</string>
</dict></plist>
PLIST
  register_service com.freeagg.checkin ~/Library/LaunchAgents/com.freeagg.checkin.plist
  echo "WorkBuddy 自动签到已注册（每天 00:05 + 每 4 小时补签）"
else
  launchctl bootout "gui/$(id -u)/com.freeagg.checkin" 2>/dev/null || true
  echo "WorkBuddy 自动签到未注册（checkin/signin.py 不存在或开关已关）"
fi
sleep 2
curl -s http://127.0.0.1:4000/v1/models || echo "（网关暂未响应，看 gateway.log）"; echo; echo "网关已启动"
