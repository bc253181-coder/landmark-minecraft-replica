# 复查：用已建好的测试世界，逐个 64x64 分块单独加载区块后抽查方块（在项目目录运行）
import os, re, subprocess, sys, threading, time, queue, json
import numpy as np

BDS = os.environ["BDS_DIR"]; N = int(sys.argv[1]) if len(sys.argv) > 1 else 30
LOG = open(os.path.join("out", "bds_verify.log"), "w", encoding="utf-8")
p = subprocess.Popen([os.path.join(BDS, "bedrock_server.exe")], cwd=BDS, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
q = queue.Queue()
def reader():
    for line in p.stdout: LOG.write(line); LOG.flush(); q.put(line.rstrip())
threading.Thread(target=reader, daemon=True).start()
def drain(t):
    out = []; end = time.time() + t
    while time.time() < end:
        try: out.append(q.get(timeout=max(0.01, end - time.time())))
        except queue.Empty: pass
    return out
def cmd(c, t=0.0): p.stdin.write(c + "\n"); p.stdin.flush(); return drain(t) if t else []

try:
    end = time.time() + 180
    while time.time() < end:
        try:
            if "Server started" in q.get(timeout=1): break
        except queue.Empty: pass
    d = np.load(r"out\grid.npz"); g = d["grid"]; names = [str(x) for x in d["names"]]
    OX, OY, OZ = -(g.shape[0] // 2), -61, -(g.shape[2] // 2)
    rng = np.random.default_rng(7)
    tot = {"found": 0, "wrong": 0, "unloaded": 0}; per = []; bad = []
    for tx in range((g.shape[0] + 63) // 64):
        for tz in range((g.shape[2] + 63) // 64):
            sub = g[tx*64:(tx+1)*64, :, tz*64:(tz+1)*64]
            solid = np.argwhere(sub > 0); air = np.argwhere(sub == 0)
            if len(solid) == 0: continue
            x0, z0 = OX + tx*64, OZ + tz*64
            cmd("tickingarea remove_all", 0.3)
            cmd(f"tickingarea add {x0} 0 {z0} {x0+63} 0 {z0+63} v", 4.0)
            picks = list(solid[rng.choice(len(solid), min(N, len(solid)), replace=False)])
            picks += list(air[rng.choice(len(air), min(N // 3, len(air)), replace=False)])
            for i, y, k in picks:
                v = g[tx*64 + i, y, tz*64 + k]
                nm = "air" if v == 0 else (names[v] if v < 100 else "polished_diorite_stairs")
                cmd(f"testforblock {x0+i} {OY+y} {z0+k} {nm}")
                time.sleep(0.03)
            out = drain(2.5)
            f = sum("Successfully found" in l for l in out)
            u = sum("outside of the world" in l for l in out)
            w = [l for l in out if re.search(r"The block at .* is ", l)]
            tot["found"] += f; tot["unloaded"] += u; tot["wrong"] += len(w); bad += w[:3]
            per.append((tx, tz, len(picks), f, len(w), u))
            print(f"tile {tx},{tz}: 抽查 {len(picks)} 找到 {f} 不符 {len(w)} 未加载 {u}", flush=True)
    cmd("tickingarea remove_all", 0.5)
    print("合计", tot); print("不符例子", *bad[:10], sep="\n  ")
    json.dump({"total": tot, "tiles": per, "bad": bad[:30]}, open(r"out\bds_verify_result.json", "w"), ensure_ascii=False, indent=1)
finally:
    try: cmd("stop", 8)
    except Exception: pass
    try: p.wait(20)
    except Exception: p.kill()
