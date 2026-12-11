# 不同时间、天气的展示镜头（每段 8 秒）：
#   blender -b -P scenes.py -- out/preview.ply 输出目录 场景名 [test] [vert]
# 场景名：dawn 清晨 / noon 正午 / sunset 黄昏 / rain 阴雨 / night 夜晚
import bpy, sys, math, os
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ply, outdir, SCENE = args[0], args[1], args[2]
TEST = "test" in args
VERT = "vert" in args                   # 竖屏 1080x1920（Shorts）
LM = 1.25 if VERT else 1.0              # 竖屏时拉长焦距，让雕像撑满画面高度
FPS, N = 30, 240
os.makedirs(outdir, exist_ok=True)

# 每个场景：太阳(仰角, 方位, 强度, 颜色)、天空、雾、石头是否湿、机位
P = {
    "dawn":   dict(sun=(5, 95, 4.0, (1.0, 0.78, 0.62)), sky="nishita", sky_str=0.30,
                   mist=(300, 4500, (0.80, 0.78, 0.86), 0.9), wet=False),
    "noon":   dict(sun=(62, 175, 5.5, (1.0, 0.97, 0.92)), sky="nishita", sky_str=0.28,
                   mist=(1200, 12000, (0.80, 0.86, 0.95), 0.7), wet=False),
    "sunset": dict(sun=(4, 250, 7.0, (1.0, 0.58, 0.32)), sky="nishita", sky_str=0.30,
                   mist=(600, 7000, (0.95, 0.70, 0.55), 0.8), wet=False),
    "rain":   dict(sun=(35, 200, 0.5, (0.85, 0.9, 1.0)), sky=(0.36, 0.38, 0.42), sky_str=0.9,
                   mist=(150, 2600, (0.42, 0.44, 0.48), 0.95), wet=True),
    "night":  dict(sun=(40, 140, 0.25, (0.6, 0.7, 1.0)), sky=(0.006, 0.010, 0.026), sky_str=1.0,
                   mist=(500, 6000, (0.02, 0.03, 0.06), 0.9), wet=False),
}[SCENE]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.ply_import(filepath=os.path.abspath(ply))
obj = bpy.context.selected_objects[0]
mat = bpy.data.materials.new("vox"); mat.use_nodes = True
nt = mat.node_tree; bsdf = nt.nodes["Principled BSDF"]
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = obj.data.color_attributes[0].name
nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
# 金铜色（饱和度高）带金属光泽，灰白石头（饱和度低）不带；下雨时石头变湿、更亮滑
hsv = nt.nodes.new("ShaderNodeSeparateColor"); hsv.mode = "HSV"
nt.links.new(vc.outputs["Color"], hsv.inputs["Color"])
def ramp(a, b, out):
    m = nt.nodes.new("ShaderNodeMapRange")
    m.inputs["From Min"].default_value = 0.25; m.inputs["From Max"].default_value = 0.55
    m.inputs["To Min"].default_value = a; m.inputs["To Max"].default_value = b
    nt.links.new(hsv.outputs[1], m.inputs["Value"]); nt.links.new(m.outputs["Result"], bsdf.inputs[out])
ramp(0.0, 0.55, "Metallic")
ramp(0.15 if P["wet"] else 0.8, 0.3 if P["wet"] else 0.38, "Roughness")
obj.data.materials.append(mat)

bpy.ops.mesh.primitive_plane_add(size=400000, location=(242.5, -271, -0.05))
gnd = bpy.context.active_object
gm = bpy.data.materials.new("gnd"); gm.use_nodes = True
gb = gm.node_tree.nodes["Principled BSDF"]
gb.inputs["Base Color"].default_value = (0.03, 0.032, 0.035, 1) if P["wet"] else (0.06, 0.065, 0.06, 1)
gb.inputs["Roughness"].default_value = 0.08 if P["wet"] else 0.9
gnd.data.materials.append(gm)

sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
ee = sc.eevee
ee.taa_render_samples = 16 if TEST else 20
ee.use_shadows = True; ee.shadow_ray_count = 2; ee.shadow_step_count = 8
ee.use_raytracing = True; ee.ray_tracing_options.resolution_scale = "2"
ee.use_gtao = True; ee.gtao_distance = 6.0
ee.fast_gi_method = "GLOBAL_ILLUMINATION"
sc.render.resolution_x, sc.render.resolution_y = (1080, 1920) if VERT else (1920, 1080)
sc.render.fps = FPS
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"

w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
wn = w.node_tree.nodes
el, az, energy, scol = P["sun"]
if P["sky"] == "nishita":
    sky = wn.new("ShaderNodeTexSky"); sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(max(el, 1)); sky.sun_rotation = math.radians(az)
    sky.altitude = 100; sky.air_density = 1.0; sky.dust_density = 1.4 if SCENE != "noon" else 0.6
    w.node_tree.links.new(sky.outputs["Color"], wn["Background"].inputs["Color"])
else:
    wn["Background"].inputs["Color"].default_value = (*P["sky"], 1)
wn["Background"].inputs["Strength"].default_value = P["sky_str"]

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = energy; sun.data.color = scol
sun.data.angle = math.radians(1.2 if SCENE != "rain" else 25)
d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)),
            math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)

C = Vector((242.5, -199.5, 0))          # 雕像中心（地面）；雕像约在 z 150~363，面朝 -y
if SCENE == "night":
    # 夜景：像真像一样从前下方打暖色投光，基座再加冷白洗墙灯
    def spot(loc, tgt, power, col, size_deg=28):
        L = bpy.data.lights.new("s", "SPOT"); L.energy = power; L.color = col
        L.spot_size = math.radians(size_deg); L.spot_blend = 0.6; L.shadow_soft_size = 3
        o = bpy.data.objects.new("s", L); o.location = loc
        o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
    warm = (1.0, 0.74, 0.46)
    for dx in (-140, 140):                                            # 两侧主投光，覆盖整个雕像
        spot(C + Vector((dx, -340, 110)), C + Vector((0, 0, 255)), 1.0e7, warm, 42)
    spot(C + Vector((0, -300, 190)), C + Vector((0, 0, 335)), 5e6, warm, 16)        # 脸部补光
    for dx in (-170, 0, 170):                                         # 基座洗墙灯，柔一点
        spot(C + Vector((dx, -420, 3)), C + Vector((dx * 0.7, -150, 70)), 4e6, (0.85, 0.9, 1.0), 65)
    ee.use_shadows = True

sc.use_nodes = True
ct = sc.node_tree; rl = ct.nodes["Render Layers"]; comp = ct.nodes["Composite"]
sc.view_layers[0].use_pass_mist = True
ms, md, mcol, mamt = P["mist"]
w.mist_settings.start = ms; w.mist_settings.depth = md; w.mist_settings.falloff = "QUADRATIC"
mix = ct.nodes.new("CompositorNodeMixRGB"); mix.inputs[2].default_value = (*mcol, 1)
mc = ct.nodes.new("CompositorNodeMath"); mc.operation = "MULTIPLY"; mc.inputs[1].default_value = mamt
ct.links.new(rl.outputs["Mist"], mc.inputs[0]); ct.links.new(mc.outputs[0], mix.inputs["Fac"])
ct.links.new(rl.outputs["Image"], mix.inputs[1])
gl = ct.nodes.new("CompositorNodeGlare"); gl.glare_type = "FOG_GLOW"; gl.quality = "HIGH"
gl.mix = -0.6 if SCENE == "night" else -0.85; gl.threshold = 0.6 if SCENE == "night" else 0.9; gl.size = 8
lens = ct.nodes.new("CompositorNodeLensdist"); lens.inputs["Dispersion"].default_value = 0.004; lens.inputs["Distortion"].default_value = -0.01
ct.links.new(mix.outputs[0], gl.inputs["Image"]); ct.links.new(gl.outputs["Image"], lens.inputs["Image"])
ct.links.new(lens.outputs["Image"], comp.inputs["Image"])

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 400000; cam.data.sensor_width = 36

def ease(t): return t * t * (3 - 2 * t)
def orbit(a0, a1, r0, r1, h0, h1, t0, t1, l0, l1):
    def f(u):
        u = ease(u); a = math.radians(a0 + (a1 - a0) * u); r = r0 + (r1 - r0) * u
        return (C + Vector((r * math.cos(a), r * math.sin(a), h0 + (h1 - h0) * u)),
                C + Vector((0, 0, t0 + (t1 - t0) * u)), l0 + (l1 - l0) * u)
    return f
PATH = {   # 角度：-90° 是正前方
    "dawn":   orbit(-160, -70, 720, 620, 420, 300, 240, 250, 35, 42),   # 左后方高空 → 右前方，晨雾里露出正面
    "noon":   orbit(-95, -85, 950, 430, 40, 270, 200, 270, 32, 45),     # 正面贴地起飞，升到上半身高度
    "sunset": orbit(-10, -110, 620, 560, 250, 230, 250, 250, 40, 45),   # 从右侧绕到正面，夕阳侧光
    "rain":   orbit(-105, -80, 760, 420, 150, 230, 230, 290, 38, 50),   # 雨里慢慢推近
    "night":  orbit(-35, -145, 700, 600, 320, 260, 240, 250, 38, 42),   # 夜景灯光下环绕
}[SCENE]

frames = (1, 120, 240) if TEST else range(1, N + 1)
for fidx in frames:
    loc, tgt, L = PATH((fidx - 1) / (N - 1))
    sc.frame_set(fidx)
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = L * LM
    sc.render.filepath = os.path.abspath(os.path.join(outdir, f"f{fidx:04d}.png"))
    bpy.ops.render.render(write_still=True)
    print("frame", SCENE, fidx, flush=True)
