import olefile, struct, sys
p = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\enable.swp"
ole = olefile.OleFileIO(p)
def decompress(data):
    # MS-OVBA 2.4.1 decompression
    assert data[0] == 1
    pos = 1; out = bytearray()
    while pos < len(data):
        hdr = struct.unpack_from("<H", data, pos)[0]; pos += 2
        size = (hdr & 0x0FFF) + 3; flag = (hdr >> 15) & 1
        end = pos + size - 2
        chunk_start = len(out)
        if not flag:
            out += data[pos:pos+4096]; pos += 4096; continue
        while pos < end:
            fb = data[pos]; pos += 1
            for bit in range(8):
                if pos >= end: break
                if not (fb >> bit) & 1:
                    out.append(data[pos]); pos += 1
                else:
                    tok = struct.unpack_from("<H", data, pos)[0]; pos += 2
                    dec = len(out) - chunk_start
                    bc = 4
                    while (1 << bc) < dec and bc < 12: bc += 1
                    # bit count per spec: max(ceil(log2(dec)),4)
                    import math
                    bc = max(math.ceil(math.log2(dec)) if dec > 1 else 1, 4) if dec > 0 else 4
                    lmask = 0xFFFF >> bc; omask = ~lmask & 0xFFFF
                    length = (tok & lmask) + 3; offset = ((tok & omask) >> (16 - bc)) + 1
                    for _ in range(length): out.append(out[-offset])
    return bytes(out)
base = "apc/The VBA Project/_VBA_Project/"
for name in ["PROJECT", "PROJECTwm"]:
    d = ole.openstream(base + name).read()
    print(f"=== {name} ({len(d)} bytes) ===\n{d!r}\n")
for name in ["VBA/_VBA_PROJECT", "VBA/__SRP_0", "VBA/__SRP_1", "VBA/__SRP_2", "VBA/__SRP_3"]:
    d = ole.openstream(base + name).read()
    print(f"=== {name} ({len(d)} bytes) === {d[:40].hex()}")
dirs = decompress(ole.openstream(base + "VBA/dir").read())
print(f"=== dir (decompressed {len(dirs)} bytes) ===")
open("enable_dir.bin", "wb").write(dirs)
# parse records
pos = 0
while pos + 6 <= len(dirs):
    rid, sz = struct.unpack_from("<HI", dirs, pos); pos += 6
    payload = dirs[pos:pos+sz]
    if rid in (0x0003, 0x0014):   # CODEPAGE / LCID sizes
        pass
    print(f"  id=0x{rid:04X} size={sz} data={payload[:64]!r}{'...' if sz>64 else ''}")
    pos += sz
    if rid == 0x0010: break
for name in ["VBA/EnableOEM", "VBA/ThisLibrary"]:
    d = ole.openstream(base + name).read()
    print(f"=== {name} ({len(d)} bytes) head: {d[:16].hex()}")
    # find the compressed source offset from dir MODULEOFFSET (printed above); try decompress from candidate offsets
    for off in range(0, min(len(d), 3000)):
        if d[off] == 1:
            try:
                src = decompress(d[off:])
                if b"Sub " in src or b"Attribute" in src:
                    print(f"   source at offset {off}: {len(src)} bytes\n" + src.decode("latin1")[:1500]); break
            except Exception: pass
for name in ["Host Project Items", "VBA Project Data", "VBA Project Signature", "Host Project Item Names/Host Project Item List Data", "Host Project Item Names/Project_Data_CurVer", "Host Project Item Names/ThisLibrary/Project Item Data", "Host Project Item Names/ThisLibrary/Control List Data/Control List Data", "Host Project Item Names/ThisLibrary/Control List Data/Control_Data_CurVer", "Host Project Item Names/ThisLibrary/ReqControl List Data/ReqControl List Data"]:
    d = ole.openstream("apc/The VBA Project/" + name).read()
    print(f"=== SW wrapper: {name} ({len(d)} bytes) === {d[:80]!r}")
ole.close()
