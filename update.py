#!/usr/bin/env python3
# 每天：1) 拉远程渠道清单 manifest（有 MANIFEST_URL 时，失败用本地副本）
#       2) 对每个填了 Key 的平台查 /models，按 prefer 规则挑最新可用模型
#       3) OpenRouter/NIM 动态抓免费清单  4) 写 channels.json + 缺 Key 提醒
import json, os, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
def env():
    e = {}
    p = os.path.join(HERE, ".env")
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); e[k.strip()] = v.strip().strip('"')
    return e
ENV = env()
def sys_proxy():
    # .env 里 PROXY 优先；否则读 macOS 系统代理（终端/curl 默认不走系统代理）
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
def get(url, key=None, tries=2):
    # 先直连（国内平台快），失败再走系统代理（海外清单/OpenRouter/NIM/Groq）
    for proxy in [None, PROXY]:
        cmd = ["curl", "-sS", "--http1.1", "-m", "60"]
        if proxy: cmd += ["-x", proxy]
        if key: cmd += ["-H", "Authorization: Bearer " + key]
        cmd.append(url)
        for i in range(tries):
            try:
                out = subprocess.run(cmd, capture_output=True, timeout=70)
                return json.loads(out.stdout.decode())
            except Exception:
                if i + 1 < tries: time.sleep(3)
        if not PROXY: break
    return None
# 魔搭模型白名单：/v1/models 列出的不等于能调用（无日期别名和新快照
# 可能 400 has no provider，频繁调用会被判不合理使用并限制魔粒）。
# 只用真实请求验证过的 ID，绝不按列表自动挑新模型。
MODELSCOPE_WHITELIST = {
    "modelscope-pro": ["deepseek-ai/DeepSeek-V4-Pro-0813"],
    "modelscope-flash": ["deepseek-ai/DeepSeek-V4.1-Flash-1214",
                          "deepseek-ai/DeepSeek-V4.1-Flash-1017"],
}
def modelscope_restricted():
    # proxy 熔断落盘：账号级限制未到期时跳过领取，不反复试
    try:
        d = json.load(open(os.path.join(HERE, ".circuit.json")))
        return any(k.startswith("acct:") and "modelscope" in k and v > time.time()
                   for k, v in d.items())
    except Exception:
        return False
def modelscope_claim():
    # 魔搭每日魔粒：无官方签到接口，带 token 以网页登录态调 login/info 触发发放
    # （机制借鉴 MisonL/magpie-plugin-msmoli 审计结论）。模拟登录可能违反魔搭条款，
    # 有冻结/拉黑风险；.env 里 MODELSCOPE_AUTO_CLAIM=0 可关。失败不阻断更新。
    if ENV.get("MODELSCOPE_AUTO_CLAIM", "1") == "0":
        print("魔搭魔粒: 已关闭自动领取"); return
    if modelscope_restricted():
        print("魔搭魔粒: 账号限制熔断中，跳过领取与调用"); return
    token = ENV.get("MODELSCOPE_API_KEY")
    if not token:
        print("魔搭魔粒: 未填 MODELSCOPE_API_KEY，跳过"); return
    ua = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    def call(path):
        cmd = ["curl", "-sS", "--http1.1", "-m", "30", "--max-redirs", "0",
               "-H", "Cookie: m_session_id=" + token,
               "-H", "User-Agent: " + ua,
               "-H", "Referer: https://modelscope.cn/",
               "https://modelscope.cn" + path]
        out = subprocess.run(cmd, capture_output=True, timeout=40)
        return json.loads(out.stdout.decode())
    try:
        info = call("/api/v1/users/login/info")
        ok = bool(info.get("Data") or info.get("data"))
        bal, keys = None, []
        try:
            b = call("/openapi/v1/magicubes/balance")
            d = b.get("Data") or b.get("data") or {}
            if isinstance(d, dict):
                keys = list(d.keys())
                for f in ("available_balance", "total_balance", "balance"):
                    if d.get(f) is not None: bal = d[f]; break
        except Exception: pass
        print("魔搭魔粒:", "领取请求已发送" if ok else "登录态无效/未发放",
              ("余额 " + str(bal)) if bal is not None else
              ("余额未查到（响应字段: " + ",".join(keys) + "）" if keys else "余额未查到"))
    except Exception as e:
        print("魔搭魔粒: 领取失败（不影响渠道更新）", type(e).__name__)
modelscope_claim()
manifest = None
if ENV.get("MANIFEST_URL"):
    manifest = get(ENV["MANIFEST_URL"], tries=3)
    if not (isinstance(manifest, dict) and manifest.get("providers")): manifest = None
    print("远程清单:", "拉取成功" if manifest else "拉取失败，用本地副本")
if not manifest:
    manifest = json.load(open(os.path.join(HERE, "manifest.json")))
channels, missing = [], []
for p in sorted(manifest["providers"], key=lambda x: x["priority"]):
    key = ENV.get(p["key_env"])
    if not key:
        missing.append(p["name"] + "（填 " + p["key_env"] + " 后自动启用）"); continue
    if p.get("dynamic") == "local-proxy":
        # workbuddy2api 等本机代理渠道：探测端口，通了才进链，不通静默跳过
        try:
            out = subprocess.run(["curl", "-sS", "-m", "3", "-H", "Authorization: Bearer " + key,
                                  p["base"] + "/models"], capture_output=True, timeout=5)
            data = json.loads(out.stdout.decode())
        except Exception:
            data = None
        # 兼容两种 /models 结构：OpenAI 式 {"data":[...]} 与
        # workbuddy2api 式 {"models":[...],"catalog":{...}}（无顶层 data）
        items = []
        if isinstance(data, dict):
            for k in ("data", "models"):
                if isinstance(data.get(k), list): items += data[k]
        ids = []
        for m in items:
            mid = m if isinstance(m, str) else (m.get("id") or m.get("name") or m.get("model") or "") if isinstance(m, dict) else ""
            if mid and mid not in ids: ids.append(mid)
        if not ids:
            print(p["name"], ": 本机代理未启动或无模型，跳过（见 docs/workbuddy2api-setup.md）")
            continue
        # 挑模型：指定 model 精确命中 → prefer 逐个精确 id 命中（大小写不敏感）
        # → prefer 子串命中 → ids[0]。精确优先防子串陷阱：prefer
        # "deepseek-v4.1-flash" 子串会先命中 -1214/-sg 变体，精确匹配才轮得到它本身。
        lower = {i.lower(): i for i in ids}
        model = lower.get((p.get("model") or "").lower())
        if not model:
            for pat in p.get("prefer", []):
                if pat.lower() in lower: model = lower[pat.lower()]; break
        if not model:
            for pat in p.get("prefer", []):
                hits = [i for i in ids if pat.lower() in i.lower()]
                if hits: model = hits[0]; break
        if not model: model = ids[0]
        channels.append({"name": p["name"], "model": model, "base": p["base"], "key_env": p["key_env"]})
        print(p["name"], "->", model)
        continue
    if p.get("dynamic") == "openrouter-free":
        data = get(p["base"] + "/models")
        free = []
        if data and isinstance(data.get("data"), list):
            free = [m for m in data["data"] if m["id"].endswith(":free")
                    and (m.get("context_length") or 0) >= 131072
                    and "tools" in (m.get("supported_parameters") or [])]
            free.sort(key=lambda m: -(m.get("context_length") or 0))
        ids = [m["id"] for m in free[:3]]
        if not ids:
            # 在线抓取失败：用清单里 Actions 每日刷新的 openrouter_free_top 兜底，别掉渠道
            ids = [i for i in manifest.get("openrouter_free_top", []) if isinstance(i, str)][:3]
            if ids: print("openrouter: 在线抓取失败，用清单兜底", ids)
        for mid in ids:
            channels.append({"name": p["name"], "model": mid, "base": p["base"], "key_env": p["key_env"]})
        if ids and free: print("openrouter:", ids)
        continue
    if p.get("dynamic") == "nim-list":
        data = get(p["base"] + "/models")
        want = ["nvidia/nemotron-3-ultra-550b-a55b", "nvidia/nemotron-3.5-super-vl-120b-a12b"]
        if data and isinstance(data.get("data"), list):
            ids = {m["id"] for m in data["data"]}
            picked = [mid for mid in want if mid in ids]
        else:
            # 在线抓取失败：用清单 nim_available 兜底
            avail = [i for i in manifest.get("nim_available", []) if isinstance(i, str)]
            picked = [mid for mid in want if mid in avail] or avail[:2]
            if picked: print("nim: 在线抓取失败，用清单兜底", picked)
        for mid in picked:
            channels.append({"name": p["name"], "model": mid, "base": p["base"], "key_env": p["key_env"], "vision": "vl" in mid})
        continue
    model = p["model"]
    if p["name"] in MODELSCOPE_WHITELIST:
        wl = MODELSCOPE_WHITELIST[p["name"]]
        model = model if model in wl else wl[0]
        c = {"name": p["name"], "model": model, "base": p["base"], "key_env": p["key_env"]}
        if p.get("vision"): c["vision"] = True
        if p.get("extra"): c["extra"] = p["extra"]
        channels.append(c); print(p["name"], "->", model, "(白名单)")
        continue
    data = get(p["base"] + "/models", key)
    if data and isinstance(data.get("data"), list):
        ids = [m.get("id", "") for m in data["data"]]
        for pat in p.get("prefer", []):
            hits = sorted([i for i in ids if pat in i and "has no provider" not in i], reverse=True)
            # 魔搭无日期别名不可调用，只接受带日期后缀的
            hits = [h for h in hits if not (p["name"].startswith("modelscope") and h.rstrip("0123456789-") == h)]
            if hits: model = hits[0]; break
    c = {"name": p["name"], "model": model, "base": p["base"], "key_env": p["key_env"]}
    if p.get("vision"): c["vision"] = True
    if p.get("extra"): c["extra"] = p["extra"]
    channels.append(c); print(p["name"], "->", model)
json.dump(channels, open(os.path.join(HERE, "channels.json"), "w"), ensure_ascii=False, indent=1)
open(os.path.join(HERE, "missing-keys.txt"), "w").write("\n".join(missing) or "全部已填")
print("可用渠道", len(channels), "条；未填 Key:", len(missing), "家")
