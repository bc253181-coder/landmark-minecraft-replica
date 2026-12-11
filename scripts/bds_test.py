# 用官方 Bedrock Dedicated Server 实测：导入存档 → 运行 7 个函数 → 抽查方块
# 用法：python bds_test.py 存档.mcworld [每块抽查数]   （在项目目录运行；BDS_DIR 指向 Bedrock Dedicated Server 目录）
import os, re, shutil, subprocess, sys, threading, time, queue, zipfile, json
import numpy as np

BDS = os.environ.get("BDS_DIR", os.path.abspath(os.path.join("tools", "bds")))
MCWORLD = sys.argv[1] if len(sys.argv) > 1 else os.path.join("out", "deliver", "statue.mcworld")
WORLD = "sejong_test"
N_PER_TILE = int(sys.argv[2]) if len(sys.argv) > 2 else 40
LOG = open(r"out\bds_test.log", "w", encoding="utf-8")

# 1) 把 .mcworld 解压成服务器的世界（和玩家双击导入是一样的文件）
wdir = os.path.join(BDS, "worlds", WORLD)
shutil.rmtree(wdir, ignore_errors=True)
os.makedirs(wdir)
zipfile.ZipFile(MCWORLD).extractall(wdir)
props = open(os.path.join(BDS, "server.properties"), encoding="utf-8").read()
def setp(k, v):
    global props
    props = re.sub(rf"^{k}=.*$", f"{k}={v}", props, flags=re.M) if re.search(rf"^{k}=", props, re.M) else props + f"\n{k}={v}\n"
setp("level-name", WORLD); setp("content-log-file-enabled", "true")
setp("content-log-console-output-enabled", "true"); setp("server-port", "19140"); setp("server-portv6", "19141")
setp("enable-lan-visibility", "false")
open(os.path.join(BDS, "server.properties"), "w", encoding="utf-8").write(props)

# 2) 启动服务器
p = subprocess.Popen([os.path.join(BDS, "bedrock_server.exe")], cwd=BDS, stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
q = queue.Queue()
def reader():
    for line in p.stdout:
        LOG.write(line); LOG.flush(); q.put(line.rstrip())
threading.Thread(target=reader, daemon=True).start()

def drain(t=0.5):
    out = []; end = time.time() + t
    while time.time() < end:
        try: out.append(q.get(timeout=max(0.01, end - time.time())))
        except queue.Empty: pass
    return out

def wait_for(pat, timeout):
    end = time.time() + timeout; seen = []
    while time.time() < end:
        try: l = q.get(timeout=1)
        except queue.Empty: continue
        seen.append(l)
        if re.search(pat, l): return seen
    raise TimeoutError(pat)

def cmd(c, t=1.0):
    p.stdin.write(c + "\n"); p.stdin.flush(); return drain(t)

try:
    boot = wait_for(r"Server started", 180)
    print("服务器已启动")
    packs = [l for l in boot if re.search(r"pack|Pack|error|Error|warn", l)]
    print("启动时与行为包/错误相关的输出：", *packs[-15:], sep="\n  ")

    meta = json.load(open(r"out\deliver\_stage\meta.json")) if os.path.exists(r"out\deliver\_stage\meta.json") else None
    d = np.load(r"out\grid.npz")
    g = d["grid"]; names = [str(x) for x in d["names"]]
    OX, OY, OZ = -(g.shape[0] // 2), -61, -(g.shape[2] // 2)
    rng = np.random.default_rng(1)

    results = {"ok": 0, "bad": 0, "bad_examples": []}
    def check_rows(tz_rows):
        # 在这些分块行里抽查：一半实心、一半空气
        for tz in tz_rows:
            for tx in range(0, (g.shape[0] + 63) // 64):
                sub = g[tx*64:(tx+1)*64, :, tz*64:(tz+1)*64]
                if sub.size == 0: continue
                solid = np.argwhere(sub > 0); air = np.argwhere(sub == 0)
                picks = []
                if len(solid): picks += list(solid[rng.choice(len(solid), min(N_PER_TILE, len(solid)), replace=False)])
                if len(air): picks += list(air[rng.choice(len(air), min(N_PER_TILE // 4, len(air)), replace=False)])
                for i, y, k in picks:
                    gx, gz = tx*64 + i, tz*64 + k
                    nm = names[g[gx, y, gz]] if g[gx, y, gz] < 100 else "polished_diorite_stairs"
                    wx, wy, wz = OX + gx, OY + y, OZ + gz
                    out = cmd(f"testforblock {wx} {wy} {wz} {nm}", 0.05)
                    pending.append(((wx, wy, wz), nm))
    pending = []

    def collect(t=5):
        lines = drain(t)
        for l in lines:
            if "Successfully found" in l: results["ok"] += 1
            elif re.search(r"The block at .* is ", l):
                results["bad"] += 1
                if len(results["bad_examples"]) < 15: results["bad_examples"].append(l)

    steps = [("a1_prepare", "a2_build", None), ("b1_prepare", "b2_build", None), ("c1_prepare", "c2_build", None)]
    fdir = os.path.join(wdir, "behavior_packs")
    # 每阶段覆盖的分块行，从 build 函数里读出
    bp = [x for x in os.listdir(fdir)][0]
    for pre, bld, _ in steps:
        t0 = time.time()
        out = cmd(f"function sejong/{pre}", 3)
        print(f"[{pre}]", *[l for l in out if l.strip()][:8], sep="\n  ")
        time.sleep(12)
        drain(0.5)
        out = cmd(f"function sejong/{bld}", 20)
        errs = [l for l in out if re.search(r"rror|fail|Fail|无法|cannot|Cannot|Unknown|not", l)]
        print(f"[{bld}] 输出 {len(out)} 行，疑似错误 {len(errs)} 行", *errs[:8], sep="\n  ")
        rows = sorted({int(l.split()[4]) for l in open(os.path.join(fdir, bp, "functions", "sejong", bld + ".mcfunction")) if l.startswith("structure load")})
        tz_rows = sorted({(z - OZ) // 64 for z in rows})
        before = results["ok"] + results["bad"]
        check_rows(tz_rows)
        collect(15)
        print(f"  抽查 {len(pending)} 处，回报 {results['ok'] + results['bad'] - before} 条；累计 正确 {results['ok']} 不符 {results['bad']}", f"用时 {time.time()-t0:.0f}s")
        pending.clear()
    out = cmd("function sejong/z_cleanup", 3)
    print("[z_cleanup]", *out[:6], sep="\n  ")
    print("不符例子：", *results["bad_examples"], sep="\n  ")
    json.dump(results, open(r"out\bds_test_result.json", "w"), ensure_ascii=False, indent=1)
finally:
    try: cmd("stop", 8)
    except Exception: pass
    try: p.wait(20)
    except Exception: p.kill()
