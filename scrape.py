#!/usr/bin/env python3
# GitHub Actions 每天运行：抓公开免费清单，更新 manifest.json 的动态部分并打时间戳。
# 只处理有公开接口的来源；新平台的增删仍需人工判断后改 manifest。
import json, subprocess, datetime
def get(url):
    for _ in range(3):
        try:
            out = subprocess.run(["curl","-sS","-m","60",url], capture_output=True, timeout=70)
            return json.loads(out.stdout.decode())
        except Exception: pass
    return None
m = json.load(open("manifest.json"))
data = get("https://openrouter.ai/api/v1/models")
if data:
    free = [x for x in data["data"] if x["id"].endswith(":free")
            and (x.get("context_length") or 0) >= 131072
            and "tools" in (x.get("supported_parameters") or [])]
    free.sort(key=lambda x: -(x.get("context_length") or 0))
    m["openrouter_free_top"] = [x["id"] for x in free[:3]]
nim = get("https://integrate.api.nvidia.com/v1/models")
if nim:
    ids = {x["id"] for x in nim["data"]}
    m["nim_available"] = [i for i in ["nvidia/nemotron-3-ultra-550b-a55b","nvidia/nemotron-3.5-super-vl-120b-a12b"] if i in ids]
m["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
json.dump(m, open("manifest.json","w"), ensure_ascii=False, indent=1)
print("manifest updated", m["updated_at"])
