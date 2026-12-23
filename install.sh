#!/bin/zsh
# 一次性：只注册一个 launchd 服务 com.freeagg.free-aggregator（入口可执行文件
# free-aggregator，登录项显示这个名字），它拉起网关 + workbuddy2api、每天 07:00
# 更新渠道。旧服务（gateway/update/checkin/workbuddy2api/supervisor）自动清理。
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
# 清理旧版四个服务：注销 + 删 plist，登录项只留总管一个
for label in com.freeagg.gateway com.freeagg.update com.freeagg.checkin com.freeagg.workbuddy2api com.freeagg.supervisor; do
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  rm -f ~/Library/LaunchAgents/$label.plist
done
echo "旧自启服务已清理（gateway/update/checkin/workbuddy2api/supervisor）"
# 幂等注册：bootout 后等旧服务卸干净再 bootstrap（紧接着 bootstrap 会报
# Bootstrap failed: 5）；重试仍失败就 kickstart 已加载的，再不行警告继续，不中断。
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
if ! grep -q '^WORKBUDDY2API_AUTOSTART=0' "$DIR/.env"; then
  UV_BIN="$(command -v uv 2>/dev/null || true)"
  [ -n "$UV_BIN" ] || { [ -x "$HOME/.local/bin/uv" ] && UV_BIN="$HOME/.local/bin/uv"; }
  [ -n "$UV_BIN" ] || { [ -x /opt/homebrew/bin/uv ] && UV_BIN=/opt/homebrew/bin/uv; }
  [ -n "$UV_BIN" ] || { [ -x /usr/local/bin/uv ] && UV_BIN=/usr/local/bin/uv; }
  [ -n "$UV_BIN" ] || echo "提示：没找到 uv，workbuddy2api 不会被总管拉起；装 uv（curl -LsSf https://astral.sh/uv/install.sh | sh）后重跑 ./install.sh"
fi
chmod +x "$DIR/free-aggregator"
cat > ~/Library/LaunchAgents/com.freeagg.free-aggregator.plist <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.freeagg.free-aggregator</string>
<key>ProgramArguments</key><array><string>$DIR/free-aggregator</string></array>
<key>WorkingDirectory</key><string>$DIR</string>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>EnvironmentVariables</key><dict>
<key>PATH</key><string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
</dict>
<key>StandardOutPath</key><string>$DIR/supervisor.log</string>
<key>StandardErrorPath</key><string>$DIR/supervisor.log</string>
</dict></plist>
PLIST
register_service com.freeagg.free-aggregator ~/Library/LaunchAgents/com.freeagg.free-aggregator.plist
echo "总管自启已注册（登录项显示 free-aggregator：开机自启网关+workbuddy2api，今天没更新过开机即补跑，07:00定时保留，日志 supervisor.log）"
if grep -q '^WORKBUDDY_AUTO_SIGNIN=1' "$DIR/.env" && [ -f "$DIR/checkin/signin.py" ]; then
  echo "WorkBuddy 签到由总管定时跑（每天 00:05 + 每 4 小时补签）"
else
  echo "WorkBuddy 签到未启用（WORKBUDDY_AUTO_SIGNIN 未开，签到归 workbuddy2api 全局自动签到）"
fi
# 等总管把渠道更新跑完、网关起来（首次 uv 拉依赖 + 渠道更新可能要几分钟，超时不阻断）
echo "等网关起来（总管先拉 workbuddy2api、跑渠道更新，再起网关）…"
for i in $(seq 1 90); do
  curl -s -m 2 http://127.0.0.1:4000/v1/models >/dev/null 2>&1 && break
  sleep 2
done
tail -25 "$DIR/supervisor.log" 2>/dev/null || true
if curl -s -m 2 http://127.0.0.1:4000/v1/models; then
  echo; echo "网关已启动"
else
  echo "（网关暂未响应，看 supervisor.log / gateway.log，稍后重跑 ./install.sh）"
fi
