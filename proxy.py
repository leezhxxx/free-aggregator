#!/usr/bin/env python3
# 零依赖聚合网关：只用 macOS 自带 Python 标准库。auto 按 channels.json 顺序故障转移，vision 走看图渠道。
# 转移规则：上游任何错误（401/403/429/5xx/连接失败/首字节超时）都继续下一条渠道，
# 全部失败才返回 502 汇总（不把某条的 401 原样抛回，免得客户端误报「鉴权失败」）。
import json, os, re, subprocess, threading, time, urllib.request, urllib.error
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
HERE = os.path.dirname(os.path.abspath(__file__))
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
# 首字节超时：连接+响应头+第一块数据，超时即转移；首字节到了之后放宽为空闲超时，
# 流式长输出只要持续有数据就不误杀。可在 .env 里调 GATEWAY_FIRST_BYTE_TIMEOUT。
FIRST_BYTE = float(ENV.get("GATEWAY_FIRST_BYTE_TIMEOUT") or os.environ.get("GATEWAY_FIRST_BYTE_TIMEOUT") or 60)
STREAM_IDLE = float(ENV.get("GATEWAY_STREAM_IDLE_TIMEOUT") or os.environ.get("GATEWAY_STREAM_IDLE_TIMEOUT") or 180)
def sys_proxy():
    if ENV.get("PROXY"): return ENV["PROXY"]
    try:
        out = subprocess.run(["/usr/sbin/scutil", "--proxy"], capture_output=True, timeout=5).stdout.decode()
        d = {}
        for line in out.splitlines():
            if ":" in line:
                k, v = line.split(":", 1); d[k.strip()] = v.strip()
        if d.get("HTTPSEnable") == "1" and d.get("HTTPSProxy") and d.get("HTTPSPort"):
            return "http://%s:%s" % (d["HTTPSProxy"], d["HTTPSPort"])
    except Exception: pass
    return None
PROXY = sys_proxy()
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
VIA_PROXY = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})) if PROXY else None
# 国内/本机渠道直连优先，海外渠道代理优先（直连多半被重置，先试只会白等）；
# 记住每条渠道上次走通的路线，下次直接用它。
DOMESTIC = (".cn", ".aliyuncs.com", ".tencentmaas.com")
ROUTE_OK = {}
def openers_for(c):
    host = urlparse(c["base"]).hostname or ""
    if not VIA_PROXY or host in ("127.0.0.1", "localhost"):
        order = [DIRECT]
    elif host.endswith(DOMESTIC):
        order = [DIRECT, VIA_PROXY]
    else:
        order = [VIA_PROXY, DIRECT]
    ok = ROUTE_OK.get(c["name"])
    if ok in order:
        order = [ok] + [o for o in order if o is not ok]
    return order
def channels():
    data = json.load(open(os.path.join(HERE, "channels.json")))
    return [c for c in data if ENV.get(c["key_env"])]
# 熔断：渠道 4xx 后一段时间内直接跳过，不再每请求反复打同一账号
# （魔搭曾因频繁调用无推理服务模型被限制魔粒至数日后）。状态落盘，
# 网关重启/install 重跑也不会立刻重探。账号级错误（限制/401/403）按
# base+key_env 熔断，同账号多条渠道一起跳过；模型级错误（无 provider）
# 只熔断该渠道。错误文本里带限制截止日期时熔断到该日期之后。
CIRCUIT_FILE = os.path.join(HERE, ".circuit.json")
CIRCUIT_LOCK = threading.Lock()
def circuit_load():
    try: return json.load(open(CIRCUIT_FILE))
    except Exception: return {}
def circuit_save(d):
    try:
        tmp = CIRCUIT_FILE + ".tmp"
        json.dump(d, open(tmp, "w")); os.replace(tmp, CIRCUIT_FILE)
    except Exception: pass
def acct_key(c): return "acct:" + c["base"] + "|" + c["key_env"]
def chan_key(c): return "chan:" + c["name"] + "|" + c["model"]
def circuit_until(c):
    d = circuit_load(); now = time.time()
    return max(d.get(acct_key(c), 0), d.get(chan_key(c), 0)) if max(d.get(acct_key(c), 0), d.get(chan_key(c), 0)) > now else 0
def circuit_trip(c, code, body_text=""):
    now = time.time(); text = (body_text or "").lower()
    account_level = code in (401, 403) or any(s in text for s in
        ("限制", "restricted", "suspended", "魔粒", "quota", "insufficient"))
    until = None
    m = re.search(r"(20\d\d-\d\d-\d\d)[ t](\d\d:\d\d)", body_text or "")
    if m:
        try: until = datetime.strptime(m.group(1) + " " + m.group(2), "%Y-%m-%d %H:%M").timestamp() + 300
        except Exception: until = None
    if not until:
        if "has no provider" in text or "no provider" in text: until = now + 24 * 3600
        elif account_level: until = now + 6 * 3600
        elif code == 429: until = now + 600
        elif 400 <= code < 500: until = now + 1800
        else: return
    key = acct_key(c) if account_level else chan_key(c)
    with CIRCUIT_LOCK:
        d = circuit_load(); d[key] = max(d.get(key, 0), until); circuit_save(d)
    print("circuit open %s until %s" % (key, time.strftime("%m-%d %H:%M", time.localtime(until))), flush=True)
def circuit_clear(c):
    with CIRCUIT_LOCK:
        d = circuit_load()
        if d.pop(chan_key(c), None) is not None: circuit_save(d)
def set_sock_timeout(resp, t):
    for obj in (getattr(resp, "fp", None), getattr(getattr(resp, "fp", None), "raw", None)):
        sock = getattr(obj, "_sock", None) or getattr(obj, "sock", None)
        if sock is not None:
            try: sock.settimeout(t); return
            except Exception: pass
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def reply(self, code, body, ctype="application/json"):
        if isinstance(body, str): body = body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path.rstrip("/").endswith("/models"):
            ms = [{"id": "auto", "object": "model"}, {"id": "vision", "object": "model"}]
            self.reply(200, json.dumps({"object": "list", "data": ms}))
        else: self.reply(200, '{"status":"ok"}')
    def do_POST(self):
        try: req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        except Exception: return self.reply(400, '{"error":"bad json"}')
        want = req.get("model", "auto")
        pool = channels()
        if want == "vision": pool = [c for c in pool if c.get("vision")] or pool
        fails = []
        for c in pool:
            until = circuit_until(c)
            if until:
                fails.append("%s:circuit" % c["name"])
                print("skip %s circuit until %s" % (c["name"], time.strftime("%m-%d %H:%M", time.localtime(until))), flush=True)
                continue
            body = dict(req); body["model"] = c["model"]
            body.update(c.get("extra", {}))
            for opener in openers_for(c)[:1]:  # 单渠道单次尝试，不换路线重复调用同一账号
                t0 = time.time()
                r = urllib.request.Request(c["base"].rstrip("/") + "/chat/completions",
                    data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer " + ENV[c["key_env"]]})
                try:
                    with opener.open(r, timeout=FIRST_BYTE) as resp:
                        set_sock_timeout(resp, FIRST_BYTE)
                        first = resp.read1(8192)  # 首字节到了才给客户端发响应头，之前出错还能转移
                        if not first:
                            raise IOError("empty response")
                        ROUTE_OK[c["name"]] = opener
                        circuit_clear(c)
                        print("ok via %s first_byte %.1fs" % (c["name"], time.time() - t0), flush=True)
                        self.send_response(resp.status)
                        self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                        self.end_headers()
                        set_sock_timeout(resp, STREAM_IDLE)
                        try:
                            self.wfile.write(first); self.wfile.flush()
                            while True:
                                chunk = resp.read1(8192)
                                if not chunk: break
                                self.wfile.write(chunk); self.wfile.flush()
                        except Exception as e:  # 已开始输出，无法转移，只能断开
                            print("stream cut %s %s" % (c["name"], e), flush=True)
                        return
                except urllib.error.HTTPError as e:
                    try: err_body = e.read().decode("utf-8", "ignore")[:2000]
                    except Exception: err_body = ""
                    fails.append("%s:%s" % (c["name"], e.code))
                    print("fail %s %s %.1fs" % (c["name"], e.code, time.time() - t0), flush=True)
                    if 400 <= e.code < 500: circuit_trip(c, e.code, err_body)
                except Exception as e:
                    fails.append("%s:%s" % (c["name"], type(e).__name__))
                    print("fail %s %s %.1fs" % (c["name"], e, time.time() - t0), flush=True)
                    with CIRCUIT_LOCK:  # 网络/超时也短熔断，避免连续请求反复轰炸
                        d = circuit_load(); d[chan_key(c)] = max(d.get(chan_key(c), 0), time.time() + 120); circuit_save(d)
        msg = "all channels failed: " + (", ".join(fails) or "no channel available")
        print(msg, flush=True)
        self.reply(502, json.dumps({"error": {"message": msg, "type": "gateway_error"}}))
if __name__ == "__main__":
    print("free-aggregator on 127.0.0.1:4000, channels:", [c["name"] for c in channels()], flush=True)
    ThreadingHTTPServer(("127.0.0.1", 4000), H).serve_forever()
