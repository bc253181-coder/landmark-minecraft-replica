# 把 out/grid.npz 导出为：基岩版行为包（.mcpack，含 .mcstructure 分块和建造函数）、
# 基岩版存档 .mcworld、Java 版 .schem
import json, os, shutil, struct, uuid, zipfile
import numpy as np
import nbt_le as N

TILE = 64                      # 基岩版结构方块单块上限 64×384×64
WORLD_Y = -61                  # 广场那一层放在超平坦草方块那一层（y=-61）
BV = 18153472                  # 方块状态版本号（1.21.0）
OUT = "out/deliver"
NS = "sejong"
# 东0 西1 南2 北3 → Java facing
JAVA_FACING = {0: "east", 1: "west", 2: "south", 3: "north"}

d = np.load("out/grid.npz")
g, names = d["grid"], [str(n) for n in d["names"]]
sp, sd = d["stairs_pos"], d["stairs_dir"]
GX, GY, GZ = g.shape
# 楼梯按朝向编码成新的"方块编号"：base + 朝向
STAIR = names.index("polished_diorite_stairs")
code = g.astype(np.int16)
code[tuple(sp.T)] = 100 + sd
OX, OZ = -(GX // 2), -(GZ // 2)          # 让纪念碑中心在世界 (0,0) 附近

def state_of(c):
    if c >= 100:
        return "minecraft:polished_diorite_stairs", {"weirdo_direction": int(c - 100), "upside_down_bit": N.Byte(0)}
    return "minecraft:" + names[c], {}

def mcstructure(sub):
    sx, sy, sz = sub.shape
    flat = sub.transpose(0, 1, 2).reshape(-1)          # x 外层, y, z 最快
    vals = [v for v in np.unique(flat) if v != 0]
    lut = np.full(int(flat.max()) + 1 if flat.size else 1, -1, np.int32)
    pal = []
    for i, v in enumerate(vals):
        lut[v] = i
        n, st = state_of(int(v))
        pal.append({"name": n, "states": st, "version": BV})
    idx = lut[flat]                                    # 空气 → -1（结构空位，不覆盖）
    # 手工拼 NBT（大数组直接写字节，快）
    b = bytearray(b"\x0a\x00\x00")
    def tag(t, name): b.extend(struct.pack("<b", t)); e = name.encode(); b.extend(struct.pack("<H", len(e)) + e)
    tag(3, "format_version"); b.extend(struct.pack("<i", 1))
    tag(9, "size"); b.extend(struct.pack("<bi", 3, 3) + struct.pack("<3i", sx, sy, sz))
    tag(10, "structure")
    tag(9, "block_indices"); b.extend(struct.pack("<bi", 9, 2))
    b.extend(N.int_list_bytes(idx)); b.extend(N.int_list_bytes(np.full(idx.size, -1, np.int32)))
    tag(9, "entities"); b.extend(struct.pack("<bi", 10, 0))
    tag(10, "palette"); tag(10, "default")
    pb = bytearray(); N._payload(pb, N.CompoundList(pal))
    tag(9, "block_palette"); b.extend(pb)
    tag(10, "block_position_data"); b.extend(b"\x00")
    b.extend(b"\x00\x00\x00")                          # 结束 default, palette, structure
    tag(9, "structure_world_origin"); b.extend(struct.pack("<bi", 3, 3) + struct.pack("<3i", 0, 0, 0))
    b.extend(b"\x00")
    return bytes(b)

def build_bp(root):
    bp = os.path.join(root, "sejong_bp")
    if os.path.exists(bp): shutil.rmtree(bp)
    os.makedirs(os.path.join(bp, "structures", NS)); os.makedirs(os.path.join(bp, "functions", NS))
    hdr, mod = str(uuid.uuid5(uuid.NAMESPACE_URL, "sejong-bp-header")), str(uuid.uuid5(uuid.NAMESPACE_URL, "sejong-bp-data"))
    json.dump({"format_version": 2,
               "header": {"name": "世宗大王像（同人复刻）", "description": "光化门广场世宗大王像的个人同人复刻，非官方",
                          "uuid": hdr, "version": [1, 0, 0], "min_engine_version": [1, 21, 0]},
               "modules": [{"type": "data", "uuid": mod, "version": [1, 0, 0]}]},
              open(os.path.join(bp, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    fdir = os.path.join(bp, "functions", NS)
    # 分阶段：每阶段覆盖 PHASE_ROWS 行分块，ticking area 不超过 10 个、每个不超过 100 区块
    PHASE_ROWS = 4
    tz_list = list(range(0, GZ, TILE))
    phases = [tz_list[i:i + PHASE_ROWS] for i in range(0, len(tz_list), PHASE_ROWS)]
    cx0, cx1 = OX >> 4, (OX + GX - 1) >> 4
    nx = cx1 - cx0 + 1; rows = max(1, 100 // nx)
    n, steps = 0, []
    for pi, tzs in enumerate(phases):
        L = chr(ord("a") + pi)
        loads = []
        for tx in range(0, GX, TILE):
            for tz in tzs:
                sub = code[tx:tx + TILE, :, tz:tz + TILE]
                ys = np.nonzero(sub.any(axis=(0, 2)))[0]
                if ys.size == 0: continue
                sub = sub[:, :ys.max() + 1, :]
                name = f"t_{tx // TILE}_{tz // TILE}"
                open(os.path.join(bp, "structures", NS, name + ".mcstructure"), "wb").write(mcstructure(sub))
                loads.append(f"structure load {NS}:{name} {OX + tx} {WORLD_Y} {OZ + tz}")
                n += 1
        z_lo, z_hi = OZ + tzs[0], OZ + min(GZ, tzs[-1] + TILE) - 1
        cz0, cz1 = z_lo >> 4, z_hi >> 4
        areas = []
        for i, z in enumerate(range(cz0, cz1 + 1, rows)):
            z2 = min(cz1, z + rows - 1)
            areas.append(f"tickingarea add {cx0 * 16} {WORLD_Y} {z * 16} {cx1 * 16 + 15} {WORLD_Y} {z2 * 16 + 15} sejong_{L}{i}")
        assert len(areas) <= 10, f"phase {L}: {len(areas)} ticking areas > 10"
        nxt = chr(ord("a") + pi + 1) + "1_prepare" if pi + 1 < len(phases) else "z_cleanup"
        open(os.path.join(fdir, f"{L}1_prepare.mcfunction"), "w", encoding="utf-8").write("\n".join(
            ["tickingarea remove_all"] + areas +
            [f"say Part {L}: loading chunks... wait 10 s, then run /function {NS}/{L}2_build"]) + "\n")
        open(os.path.join(fdir, f"{L}2_build.mcfunction"), "w", encoding="utf-8").write("\n".join(
            loads + [f"say Part {L}: done. next: /function {NS}/{nxt}"]) + "\n")
        steps += [f"{L}1_prepare", f"{L}2_build"]
    open(os.path.join(fdir, "z_cleanup.mcfunction"), "w", encoding="utf-8").write("\n".join([
        "tickingarea remove_all", "time set noon", "gamerule dodaylightcycle false",
        "weather clear", "gamerule doweathercycle false",
        f"tp @s 0 {WORLD_Y + 60} {OZ + GZ + 120} facing 0 {WORLD_Y + 160} 0",
        "say finished"]) + "\n")
    return bp, hdr, n, steps

def level_dat(path):
    flat = json.dumps({"biome_id": 1, "block_layers": [
        {"block_name": "minecraft:bedrock", "count": 1}, {"block_name": "minecraft:dirt", "count": 2},
        {"block_name": "minecraft:grass_block", "count": 1}], "encoding_version": 6,
        "structure_options": None, "world_version": "version.post_1_18"})
    root = {"LevelName": "世宗大王像 同人复刻", "Generator": 2, "FlatWorldLayers": flat,
            "GameType": 1, "Difficulty": 0, "commandsEnabled": N.Byte(1), "hasBeenLoadedInCreative": N.Byte(1),
            "StorageVersion": 10, "NetworkVersion": 712, "SpawnX": 0, "SpawnY": WORLD_Y + 2, "SpawnZ": OZ + GZ + 30,
            "RandomSeed": N.Long(20091009), "Time": N.Long(6000),
            "lastOpenedWithVersion": N.IntList([1, 21, 0, 0, 0]),
            "MinimumCompatibleClientVersion": N.IntList([1, 21, 0, 0, 0]),
            "dodaylightcycle": N.Byte(0), "doweathercycle": N.Byte(0), "domobspawning": N.Byte(0),
            "spawnMobs": N.Byte(0), "showcoordinates": N.Byte(1)}
    body = N.dumps(root)
    open(path, "wb").write(struct.pack("<ii", 10, len(body)) + body)

def zipdir(src, dst):
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for r, _, fs in os.walk(src):
            for f in fs:
                p = os.path.join(r, f); z.write(p, os.path.relpath(p, src))

def java_schem(dst):
    """Sponge Schematic v2（gzip 大端 NBT），手写，免依赖"""
    import gzip
    def s(x): e = x.encode(); return struct.pack(">H", len(e)) + e
    vals = np.unique(code)
    pal = {}
    for v in vals:
        if v == 0: key = "minecraft:air"
        elif v >= 100: key = f"minecraft:polished_diorite_stairs[facing={JAVA_FACING[int(v) - 100]},half=bottom,shape=straight,waterlogged=false]"
        else: key = "minecraft:" + names[v]
        pal[int(v)] = len(pal)
    lut = np.zeros(int(vals.max()) + 1, np.int32)
    for v, i in pal.items(): lut[v] = i
    # Sponge 顺序：index = (y * Length + z) * Width + x
    arr = lut[code.transpose(1, 2, 0).reshape(-1)]
    assert len(pal) < 128                               # 单字节 varint
    data = arr.astype(np.uint8).tobytes()
    b = bytearray(b"\x0a" + s("Schematic"))
    b += b"\x03" + s("Version") + struct.pack(">i", 2)
    b += b"\x03" + s("DataVersion") + struct.pack(">i", 3953)   # Java 1.21
    b += b"\x02" + s("Width") + struct.pack(">h", GX)
    b += b"\x02" + s("Height") + struct.pack(">h", GY)
    b += b"\x02" + s("Length") + struct.pack(">h", GZ)
    b += b"\x03" + s("PaletteMax") + struct.pack(">i", len(pal))
    b += b"\x0a" + s("Palette")
    for v, i in pal.items():
        if v == 0: key = "minecraft:air"
        elif v >= 100: key = f"minecraft:polished_diorite_stairs[facing={JAVA_FACING[v - 100]},half=bottom,shape=straight,waterlogged=false]"
        else: key = "minecraft:" + names[v]
        b += b"\x03" + s(key) + struct.pack(">i", i)
    b += b"\x00"
    b += b"\x07" + s("BlockData") + struct.pack(">i", len(data)) + data
    b += b"\x0b" + s("Offset") + struct.pack(">i", 3) + struct.pack(">3i", 0, 0, 0)
    b += b"\x00"
    open(dst, "wb").write(gzip.compress(bytes(b), 6))

def main():
    os.makedirs(OUT, exist_ok=True)
    stage = os.path.join(OUT, "_stage"); os.makedirs(stage, exist_ok=True)
    bp, hdr, n, na = build_bp(stage)
    zipdir(bp, os.path.join(OUT, "sejong_statue_bp.mcpack"))
    w = os.path.join(stage, "world")
    if os.path.exists(w): shutil.rmtree(w)
    os.makedirs(os.path.join(w, "behavior_packs"))
    shutil.copytree(bp, os.path.join(w, "behavior_packs", "sejong_bp"))
    json.dump([{"pack_id": hdr, "version": [1, 0, 0]}], open(os.path.join(w, "world_behavior_packs.json"), "w"))
    level_dat(os.path.join(w, "level.dat"))
    open(os.path.join(w, "levelname.txt"), "w", encoding="utf-8").write("世宗大王像 同人复刻")
    zipdir(w, os.path.join(OUT, "sejong_statue.mcworld"))
    java_schem(os.path.join(OUT, "sejong_statue_java.schem"))
    print(json.dumps({"tiles": n, "steps": na, "origin": [OX, WORLD_Y, OZ], "size": [GX, GY, GZ]}))

if __name__ == "__main__":
    main()
