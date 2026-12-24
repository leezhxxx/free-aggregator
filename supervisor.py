#!/usr/bin/env python3
# 总管：launchd 只注册这一个服务（com.freeagg.free-aggregator，入口可执行文件
# 名为 free-aggregator，登录项就显示这个名字，不再是 python3）。
# 它拉起网关 proxy.py + workbuddy2api，子进程崩了自动重启（退避）；
# 开机/唤醒补跑：状态文件 .update-state.json 记上次更新日期，今天没更新过
# （且已过 07:00，或昨天整天没更新）就立即跑 update.py 补上，不依赖 07:00
# 时刻是否开机；每天 07:00 定时保留。网关先用现有渠道起来，更新完再重启加载。
# .env 开关：WORKBUDDY2API_AUTOSTART=0 不拉 workbuddy2api；
# WORKBUDDY_AUTO_SIGNIN=1 且 checkin/signin.py 存在时跑国内签到：成功/已签到
# 当天不再跑（状态落盘 .checkin-state.json，重启不重复，连状态查询都省）；
# 失败才约 4 小时后重试。每次调度加随机抖动，不卡整点/固定间隔。
import json, os, random, shutil, signal, socket, subprocess, sys, time
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
PY = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable

def load_env():
    env = {}
    p = os.path.join(HERE, ".env")
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); env[k.strip()] = v.strip().strip('"')
    return env

ENV = load_env()

def child_env():
    # launchd 环境 PATH 很窄（无 /usr/sbin，scutil 找不到→读不到系统代理→
    # 远程清单直连失败），子进程统一补全 PATH 并显式给代理变量。
    env = dict(os.environ)
    env["PATH"] = os.path.expanduser("~/.local/bin") + ":/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    proxy = ENV.get("PROXY") or "http://127.0.0.1:1082"
    env["HTTPS_PROXY"] = env["HTTP_PROXY"] = proxy
    env["NO_PROXY"] = "127.0.0.1,localhost"
    env.setdefault("HOME", os.path.expanduser("~"))
    return env
children = {}   # name -> {"proc": Popen|None, "cmd": [...], "log": path, "env": dict|None,
                #          "next_start": ts, "backoff": sec, "port": int|None}
stopping = False

def log(*a):
    print(datetime.now().strftime("%m-%d %H:%M:%S"), *a, flush=True)

def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False

def find_uv():
    uv = shutil.which("uv")
    if uv: return uv
    for p in (os.path.expanduser("~/.local/bin/uv"), "/opt/homebrew/bin/uv", "/usr/local/bin/uv"):
        if os.access(p, os.X_OK): return p
    return None

def define_children():
    children["gateway"] = {
        "proc": None, "cmd": [PY, os.path.join(HERE, "proxy.py")],
        "log": os.path.join(HERE, "gateway.log"), "env": child_env(),
        "next_start": 0, "backoff": 5, "port": 4000, "started_at": 0}
    if ENV.get("WORKBUDDY2API_AUTOSTART", "1") == "0":
        log("workbuddy2api 自启已关闭（WORKBUDDY2API_AUTOSTART=0）")
        return
    uv = find_uv()
    if not uv:
        log("workbuddy2api 未拉起：没找到 uv，装好 uv 后重跑 ./install.sh")
        return
    env = child_env()
    # Intel Mac 必须钉 cryptography==44.0.3（51 无 Intel 预编译包，会现编译 Rust 失败退出码2）；
    # workbuddy2api 同样钉版防 uv 重解析漂移（其依赖 cryptography>=41，44.0.3 满足）。
    # 离线优先：uv run 默认每次去 PyPI 解析，开机时小火箭未起就 Connection refused 崩溃循环；
    # 包下载过后都在 uv 缓存里，--offline 直接用缓存、零网络。缓存缺失（首次）离线会快速
    # 失败，监控循环自动切在线版下载，下载完下次又走离线。
    base = [uv, "run", "--no-project", "--python", "3.12", "--with", "workbuddy2api==2.0.9",
            "--with", "cryptography==44.0.3", "python", "-m", "codebuddy_proxy",
            "--desensitize"]
    offline = base[:2] + ["--offline"] + base[2:]
    children["workbuddy2api"] = {
        "proc": None, "cmd": offline, "cmd_offline": offline, "cmd_online": base,
        "log": os.path.join(HERE, "workbuddy2api.log"), "env": env,
        "next_start": 0, "backoff": 5, "port": 8787, "started_at": 0}

def start_child(name):
    c = children[name]
    if c["proc"] is not None and c["proc"].poll() is None:
        return
    if c["port"] and port_open(c["port"]):
        # 端口已有别的进程在服务（手动起的实例），不重复拉，避免抢端口崩溃循环；
        # 它消失后监控循环会发现端口空了再拉起自己的。
        log(name, "端口", c["port"], "已有进程在服务，不重复拉起")
        c["next_start"] = time.time() + 30
        return
    try:
        f = open(c["log"], "a")
        c["proc"] = subprocess.Popen(c["cmd"], cwd=HERE, stdout=f, stderr=f, env=c["env"])
        c["started_at"] = time.time()
        log(name, "已拉起 pid", c["proc"].pid)
    except Exception as e:
        log(name, "拉起失败", type(e).__name__, e)
        c["proc"] = None
        c["next_start"] = time.time() + c["backoff"]
        c["backoff"] = min(c["backoff"] * 2, 300)

def log_child_tail(name, lines=10):
    # 子进程崩了把其日志尾巴抄进 supervisor.log，一处看清报错（如 uv 退出码 2 的解析失败）
    try:
        tail = open(children[name]["log"], errors="replace").readlines()[-lines:]
        for line in tail:
            log(name, "日志|", line.rstrip()[:300])
    except Exception:
        pass

def stop_child(name):
    c = children[name]
    p = c["proc"]
    if p is not None and p.poll() is None:
        p.terminate()
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            try: p.wait(timeout=5)
            except Exception: pass
    c["proc"] = None
    c["backoff"] = 5
    c["next_start"] = 0

STATE = os.path.join(HERE, ".update-state.json")

def last_update_date():
    try:
        return datetime.strptime(json.load(open(STATE))["last_update_date"], "%Y-%m-%d").date()
    except Exception:
        return None

def update_due(now=None):
    # 今天没更新过且（已过 07:00 或昨天整天没更新）→ 该补跑。
    # 凌晨开机且昨天更新过则等 07:00，拿到 Actions 当天刷新的清单。
    now = now or datetime.now()
    last = last_update_date()
    if last is not None and last >= now.date():
        return False
    return now.hour >= 7 or last is None or last < now.date() - timedelta(days=1)

def run_update(reason=""):
    log("跑 update.py（领魔粒+更新渠道）", reason)
    try:
        r = subprocess.run([PY, os.path.join(HERE, "update.py")], cwd=HERE, timeout=900, env=child_env())
        if r.returncode == 0:
            json.dump({"last_update_date": datetime.now().strftime("%Y-%m-%d"),
                       "last_update_at": datetime.now().isoformat(timespec="seconds")},
                      open(STATE, "w"))
        else:
            log("update.py 退出码", r.returncode, "，不记更新日期，稍后重试")
    except Exception as e:
        log("update.py 失败（不影响现有渠道）", type(e).__name__, e)

CHECKIN_STATE = os.path.join(HERE, ".checkin-state.json")

def checkin_state():
    try:
        return json.load(open(CHECKIN_STATE))
    except Exception:
        return {}

def save_checkin_state(st):
    try:
        json.dump(st, open(CHECKIN_STATE, "w"))
    except Exception:
        pass

def checkin_enabled():
    return (ENV.get("WORKBUDDY_AUTO_SIGNIN", "0") == "1"
            and os.path.exists(os.path.join(HERE, "checkin", "signin.py")))

def next_checkin_at(now=None):
    """下次签到时刻（epoch）。今天已成功→明天 00:05 后随机；失败未到重试
    时刻→按落盘时刻等（重启不提前重打）；其余→尽快（小抖动避开开机瞬间）。"""
    now = now or datetime.now()
    st = checkin_state()
    if st.get("last_success_date") == now.strftime("%Y-%m-%d"):
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=5, second=0)
        return tomorrow.timestamp() + random.uniform(0, 1800)
    nxt = st.get("next_attempt_at") or 0
    if nxt > time.time():
        return nxt
    # 凌晨 00:05 前不跑（新一天签到还没开），等到 00:05 后随机时刻
    if (now.hour, now.minute) < (0, 5):
        return now.replace(hour=0, minute=5, second=0).timestamp() + random.uniform(0, 1800)
    return time.time() + random.uniform(10, 120)

def run_checkin():
    """跑一次签到，返回下次调度时刻。成功/已签到记日期当天停跑；
    失败约 4 小时后重试。判成功看输出 JSON 的 result（成长中心失败时
    退出码非零但签到本身已成功，不能只看退出码）。"""
    script = os.path.join(HERE, "checkin", "signin.py")
    log("跑 WorkBuddy 签到 signin.py")
    result = None
    try:
        r = subprocess.run([PY, script, "auto"], cwd=os.path.join(HERE, "checkin"),
                           capture_output=True, text=True, timeout=600,
                           env=dict(child_env(), PYTHONIOENCODING="utf-8"))
        out = (r.stdout or "") + (r.stderr or "")
        with open(os.path.join(HERE, "checkin", "signin.out.log"), "a") as f:
            f.write(out if out.endswith("\n") or not out else out + "\n")
        for line in reversed(out.strip().splitlines()):
            try:
                result = json.loads(line).get("result")
                break
            except Exception:
                continue
    except Exception as e:
        log("签到失败", type(e).__name__, e)
    st = checkin_state()
    st["last_result"] = result or "NO_OUTPUT"
    st["last_attempt_at"] = datetime.now().isoformat(timespec="seconds")
    if result in ("CLAIMED", "ALREADY"):
        st["last_success_date"] = datetime.now().strftime("%Y-%m-%d")
        st.pop("next_attempt_at", None)
        save_checkin_state(st)
        log("签到", result, "，今天不再跑")
        return next_checkin_at()
    st["next_attempt_at"] = time.time() + 4 * 3600 + random.uniform(0, 1800)
    save_checkin_state(st)
    log("签到未成功（", st["last_result"], "），约 4 小时后重试")
    return st["next_attempt_at"]

def shutdown(*_):
    global stopping
    stopping = True

def main():
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    define_children()
    log("总管启动（开机自启），上次更新日期", last_update_date() or "无记录")
    # 网关先用现有渠道起来（开机即能用，不等网络更新）；workbuddy2api 同时拉
    if "workbuddy2api" in children:
        start_child("workbuddy2api")
    start_child("gateway")
    if "workbuddy2api" in children:
        for _ in range(30):
            if port_open(8787) or stopping: break
            time.sleep(2)
        log("workbuddy2api", "已在 127.0.0.1:8787 响应" if port_open(8787)
            else "还没起来，渠道更新先跳过它，起来后下次补跑/07:00 进链")
    if update_due():
        run_update("（开机补跑：今天还没更新过）")
        stop_child("gateway"); start_child("gateway")
    else:
        log("今天已更新过或未到 07:00，跳过启动更新")
    checkin_at = next_checkin_at() if checkin_enabled() else None
    if checkin_at:
        log("下次签到", datetime.fromtimestamp(checkin_at).strftime("%m-%d %H:%M"))
    while not stopping:
        now = datetime.now()
        # 每天 07:00 更新；睡眠/关机错过则唤醒/开机后由 update_due 补跑
        # （循环每 2 秒查一次，唤醒即触发）。更新后重启网关加载新渠道。
        if update_due(now):
            run_update("（07:00 定时/唤醒补跑）")
            stop_child("gateway"); start_child("gateway")
        # 签到（开关开时）：成功当天停跑，失败约 4 小时后重试，带随机抖动
        if checkin_at and time.time() >= checkin_at:
            checkin_at = run_checkin()
        for name, c in children.items():
            p = c["proc"]
            if p is not None and p.poll() is not None:
                alive = time.time() - c.get("started_at", 0)
                if alive >= 120:
                    c["backoff"] = 5
                log(name, "退出码", p.returncode, "存活", int(alive), "秒，", c["backoff"], "秒后重启")
                log_child_tail(name)
                # 离线版快速失败=缓存缺失，切在线版下载；在线版快速失败多半代理未起，
                # 切回离线版用缓存。存活满 120 秒的正常崩溃不切换、保持离线优先。
                if alive < 60 and c.get("cmd_online"):
                    if c["cmd"] is c["cmd_offline"]:
                        c["cmd"] = c["cmd_online"]; c["backoff"] = 5
                        log(name, "离线缓存缺失，切在线版下载（仅首次需要网络）")
                    else:
                        c["cmd"] = c["cmd_offline"]
                        log(name, "在线版起不来（代理未起？），切回离线缓存版")
                c["proc"] = None
                c["next_start"] = time.time() + c["backoff"]
                c["backoff"] = min(c["backoff"] * 3, 300)
            if c["proc"] is None and time.time() >= c["next_start"]:
                start_child(name)
        time.sleep(2)
    log("总管退出，停子进程")
    for name in list(children):
        stop_child(name)

if __name__ == "__main__":
    main()
