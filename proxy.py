#!/usr/bin/env python3
# 零依赖聚合网关：只用 macOS 自带 Python 标准库。auto 按 channels.json 顺序故障转移，vision 走看图渠道。
import json, os, subprocess, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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
OPENERS = [urllib.request.build_opener(urllib.request.ProxyHandler({}))]
if PROXY:
    OPENERS.append(urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})))
def channels():
    data = json.load(open(os.path.join(HERE, "channels.json")))
    return [c for c in data if ENV.get(c["key_env"])]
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
        last = (502, b'{"error":"no channel available"}')
        for c in pool:
            body = dict(req); body["model"] = c["model"]
            body.update(c.get("extra", {}))
            for opener in OPENERS:  # 先直连，连接失败再走系统代理
                r = urllib.request.Request(c["base"].rstrip("/") + "/chat/completions",
                    data=json.dumps(body).encode(),
                    headers={"Content-Type": "application/json", "Authorization": "Bearer " + ENV[c["key_env"]]})
                try:
                    with opener.open(r, timeout=180) as resp:
                        self.send_response(resp.status)
                        self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                        self.end_headers()
                        while True:
                            chunk = resp.read(8192)
                            if not chunk: break
                            self.wfile.write(chunk); self.wfile.flush()
                        print("ok via", c["name"], flush=True); return
                except urllib.error.HTTPError as e:
                    last = (e.code, e.read()); print("fail", c["name"], e.code, flush=True); break
                except Exception as e:
                    last = (502, json.dumps({"error": str(e)}).encode()); print("fail", c["name"], e, flush=True)
        self.reply(last[0], last[1])
if __name__ == "__main__":
    print("free-aggregator on 127.0.0.1:4000, channels:", [c["name"] for c in channels()], flush=True)
    ThreadingHTTPServer(("127.0.0.1", 4000), H).serve_forever()
