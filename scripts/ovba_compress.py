"""MS-OVBA 2.4.1 compression (LZ77-style tokens, 4096-byte chunks)."""
import struct, math

def _bitcount(decompressed_current_pos_in_chunk):
    # number of bits for the offset field: max(ceil(log2(pos)), 4)
    pos = decompressed_current_pos_in_chunk
    bc = 4
    while (1 << bc) < pos:
        bc += 1
    return max(bc, 4)

def compress_chunk(chunk):
    """Return the compressed token stream (without header) for one chunk (<= 4096 bytes)."""
    out = bytearray()
    pos = 0
    n = len(chunk)
    while pos < n:
        flag = 0
        tokens = bytearray()
        for bit in range(8):
            if pos >= n:
                break
            # longest match search
            bc = _bitcount(pos)
            length_mask = 0xFFFF >> bc
            max_len = length_mask + 3
            max_off = 1 << bc
            best_len, best_off = 0, 0
            start = max(0, pos - max_off)
            for cand in range(pos - 1, start - 1, -1):
                l = 0
                while pos + l < n and l < max_len and chunk[cand + l] == chunk[pos + l]:
                    l += 1
                if l > best_len:
                    best_len, best_off = l, pos - cand
                    if l == max_len:
                        break
            if best_len >= 3:
                token = ((best_off - 1) << (16 - bc)) | (best_len - 3)
                tokens += struct.pack("<H", token)
                flag |= (1 << bit)
                pos += best_len
            else:
                tokens.append(chunk[pos])
                pos += 1
        out.append(flag)
        out += tokens
    return bytes(out)

def compress(data):
    out = bytearray(b"\x01")
    pos = 0
    while pos < len(data):
        chunk = data[pos:pos + 4096]
        pos += len(chunk)
        body = compress_chunk(chunk)
        size = 2 + len(body)
        if size > 4098:
            # incompressible: store raw (allowed by the spec; 4096 bytes only)
            assert len(chunk) == 4096
            out += struct.pack("<H", (4098 - 3) | 0x3000)
            out += chunk
        else:
            out += struct.pack("<H", (size - 3) | 0x3000 | 0x8000)
            out += body
    return bytes(out)

if __name__ == "__main__":
    import sys
    sys.path.insert(0, ".")
    from dump_swp import decompress
    for f in [r"..\output\plate_macro.swb", r"..\output\assembly_macro.swb", r"..\output\fea_macro.swb", "swb_test.swb"]:
        d = open(f, "rb").read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        c = compress(d)
        back = decompress(c)
        print(f, len(d), "->", len(c), "round-trip ok:", back == d, "raw chunks:", sum(1 for i in range(1, len(c)) if c[i-1:i+1] == b"\xff\x3f"))
