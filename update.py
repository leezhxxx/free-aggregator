#!/usr/bin/env python3
# 每天：1) 拉远程渠道清单 manifest（有 MANIFEST_URL 时，失败用本地副本）
#       2) 对每个填了 Key 的平台查 /models，按 prefer 规则挑最新可用模型
#       3) OpenRouter/NIM 动态抓免费清单  4) 写 channels.json + 缺 Key 提醒
import json, os, subprocess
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
def get(url, key=None):
    cmd = ["curl", "-sS", "-m", "60"]
    if key: cmd += ["-H", "Authorization: Bearer " + key]
    cmd.append(url)
    for _ in range(3):
        try:
            out = subprocess.run(cmd, capture_output=True, timeout=70)
            return json.loads(out.stdout.decode())
        except Exception: pass
    return None
manifest = None
if ENV.get("MANIFEST_URL"):
    manifest = get(ENV["MANIFEST_URL"])
    print("远程清单:", "拉取成功" if manifest else "拉取失败，用本地副本")
if not manifest:
    manifest = json.load(open(os.path.join(HERE, "manifest.json")))
channels, missing = [], []
for p in sorted(manifest["providers"], key=lambda x: x["priority"]):
    key = ENV.get(p["key_env"])
    if not key:
        missing.append(p["name"] + "（填 " + p["key_env"] + " 后自动启用）"); continue
    if p.get("dynamic") == "openrouter-free":
        data = get(p["base"] + "/models")
        if data:
            free = [m for m in data["data"] if m["id"].endswith(":free")
                    and (m.get("context_length") or 0) >= 131072
                    and "tools" in (m.get("supported_parameters") or [])]
            free.sort(key=lambda m: -(m.get("context_length") or 0))
            for m in free[:3]:
                channels.append({"name": p["name"], "model": m["id"], "base": p["base"], "key_env": p["key_env"]})
            print("openrouter:", [m["id"] for m in free[:3]])
        continue
    if p.get("dynamic") == "nim-list":
        data = get(p["base"] + "/models")
        if data:
            ids = {m["id"] for m in data["data"]}
            for mid in ["nvidia/nemotron-3-ultra-550b-a55b", "nvidia/nemotron-3.5-super-vl-120b-a12b"]:
                if mid in ids:
                    channels.append({"name": p["name"], "model": mid, "base": p["base"], "key_env": p["key_env"], "vision": "vl" in mid})
        continue
    model = p["model"]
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
