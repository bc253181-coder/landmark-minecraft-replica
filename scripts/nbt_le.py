# 最小的小端 NBT 写入器（基岩版 .mcstructure / level.dat 用）
import struct

class Byte(int): pass
class Short(int): pass
class Long(int): pass
class Float(float): pass
class IntList(list): pass      # TAG_List of TAG_Int
class CompoundList(list): pass  # TAG_List of TAG_Compound
class StrList(list): pass
class EmptyList(list): pass

def _s(b, s):
    e = s.encode("utf-8"); b += struct.pack("<H", len(e)) + e

def _tag_id(v):
    if isinstance(v, Byte): return 1
    if isinstance(v, Short): return 2
    if isinstance(v, Long): return 4
    if isinstance(v, Float): return 5
    if isinstance(v, bool): return 1
    if isinstance(v, int): return 3
    if isinstance(v, str): return 8
    if isinstance(v, (IntList, CompoundList, StrList, EmptyList, list)): return 9
    if isinstance(v, dict): return 10
    raise TypeError(type(v))

def _payload(b, v):
    t = _tag_id(v)
    if t == 1: b += struct.pack("<b", int(v))
    elif t == 2: b += struct.pack("<h", int(v))
    elif t == 3: b += struct.pack("<i", int(v))
    elif t == 4: b += struct.pack("<q", int(v))
    elif t == 5: b += struct.pack("<f", float(v))
    elif t == 8: _s(b, v)
    elif t == 9:
        if isinstance(v, IntList):
            b += struct.pack("<bi", 3, len(v)); b += struct.pack("<%di" % len(v), *v)
        elif isinstance(v, CompoundList):
            b += struct.pack("<bi", 10, len(v))
            for x in v: _payload(b, x)
        elif isinstance(v, StrList):
            b += struct.pack("<bi", 8, len(v))
            for x in v: _s(b, x)
        elif isinstance(v, EmptyList) or len(v) == 0:
            b += struct.pack("<bi", 0, 0)
        else:  # 嵌套 list：元素为 IntList
            b += struct.pack("<bi", 9, len(v))
            for x in v: _payload(b, x)
    elif t == 10:
        for k, x in v.items():
            b += struct.pack("<b", _tag_id(x)); _s(b, k); _payload(b, x)
        b += b"\x00"

def dumps(root: dict, name: str = "") -> bytes:
    b = bytearray(b"\x0a"); _s(b, name); _payload(b, root); return bytes(b)

def int_list_bytes(arr):
    """快速写大的 TAG_List<Int>（numpy int32 数组）"""
    import numpy as np
    a = np.asarray(arr, dtype="<i4")
    return struct.pack("<bi", 3, a.size) + a.tobytes()
