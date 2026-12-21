#!/bin/zsh
# 一次性：注册开机自启 + 每天 07:00 抓取更新。零依赖，不装任何东西。
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
[ -f "$DIR/.env" ] || { echo "先把 .env.example 改名为 .env 并填 Key"; exit 1; }
python3 "$DIR/update.py"
mkdir -p ~/Library/LaunchAgents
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
launchctl bootout gui/$(id -u)/com.freeagg.gateway 2>/dev/null || true
launchctl bootout gui/$(id -u)/com.freeagg.update 2>/dev/null || true
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.freeagg.gateway.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.freeagg.update.plist
sleep 2
curl -s http://127.0.0.1:4000/v1/models; echo; echo "网关已启动"
