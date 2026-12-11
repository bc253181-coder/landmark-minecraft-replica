# 用 Hunyuan3D-2 从正面照片生成雕像网格（只生成形状，不生成贴图）
# 用法: python gen_mesh.py 输入图片 输出.glb [模型] [种子] [octree分辨率]
import os, sys, time
TOOLS = os.environ.get("LMR_TOOLS", os.path.abspath("tools"))  # 模型缓存目录，默认 ./tools
os.environ.setdefault("HF_HOME", os.path.join(TOOLS, "hf-cache"))
os.environ.setdefault("HY3DGEN_MODELS", os.path.join(TOOLS, "hy3dgen-models"))
os.environ.setdefault("U2NET_HOME", os.path.join(TOOLS, "hf-cache", "u2net"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Hunyuan3D-2"))

import torch
from PIL import Image
from hy3dgen.rembg import BackgroundRemover
from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline, FloaterRemover, DegenerateFaceRemover

MODELS = {
    "full": ("tencent/Hunyuan3D-2", "hunyuan3d-dit-v2-0"),
    "mini": ("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini"),
}

src, dst = sys.argv[1], sys.argv[2]
model = sys.argv[3] if len(sys.argv) > 3 else "full"
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1234
octree = int(sys.argv[5]) if len(sys.argv) > 5 else 384

img = Image.open(src)
if img.mode != "RGBA":
    img = BackgroundRemover()(img.convert("RGB"))
    img.save(os.path.splitext(dst)[0] + "_nobg.png")

repo, sub = MODELS[model]
pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(repo, subfolder=sub, variant="fp16")
t = time.time()
mesh = pipe(image=img, num_inference_steps=50, octree_resolution=octree,
            num_chunks=8000, guidance_scale=5.0,
            generator=torch.manual_seed(seed), output_type="trimesh")[0]
mesh = FloaterRemover()(mesh)
mesh = DegenerateFaceRemover()(mesh)
mesh.export(dst)
print(f"done {time.time()-t:.0f}s faces={len(mesh.faces)} vram_peak={torch.cuda.max_memory_allocated()/2**30:.1f}GB")
