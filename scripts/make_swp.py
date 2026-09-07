"""make_swp.py - build a binary SOLIDWORKS VBA macro (.swp) from a text macro (.swb).

A .swp is an OLE compound file holding a standard MS-OVBA project under
  apc/The VBA Project/_VBA_Project/{PROJECT, PROJECTwm, VBA/{dir, _VBA_PROJECT, <modules>}}
plus a few SOLIDWORKS host streams under apc/The VBA Project/ that are copied
verbatim from a shipped SOLIDWORKS macro (they only describe the host document
module 'ThisLibrary').  The VBA project streams are generated here:
  * dir            - project/module directory (MS-OVBA 2.3.4.2), compressed
  * _VBA_PROJECT   - minimal performance-cache header (VBA recompiles from source)
  * PROJECT        - project properties text
  * PROJECTwm      - module name map
  * ThisLibrary    - host document module (attributes only), compressed source
  * <module>       - the macro source, compressed (MODULEOFFSET = 0)
The compound file itself is written with Windows structured storage (pywin32).

usage: python make_swp.py <in.swb> <out.swp> [ModuleName]
"""
import os, struct, sys, uuid
import olefile, pythoncom
from win32com import storagecon

TEMPLATE = r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS\Simulation\enable.swp"
STGM = storagecon.STGM_CREATE | storagecon.STGM_READWRITE | storagecon.STGM_SHARE_EXCLUSIVE


# ---------------------------------------------------------------- MS-OVBA compression
def compress(data: bytes) -> bytes:
    """MS-OVBA 2.4.1 container: full 4096-byte chunks stored raw (flag 0),
    a final short chunk stored as literal-only compressed tokens (flag 1)."""
    out = bytearray(b"\x01")
    pos = 0
    while pos < len(data):
        chunk = data[pos:pos + 4096]
        pos += len(chunk)
        if len(chunk) == 4096:
            out += struct.pack("<H", (4098 - 3) | 0x3000)          # flag 0, size 4098
            out += chunk
        else:
            body = bytearray()
            for i in range(0, len(chunk), 8):
                body += b"\x00" + chunk[i:i + 8]                    # 8 literals per flag byte
            size = 2 + len(body)
            assert size <= 4098, "last chunk too large for literal encoding"
            out += struct.pack("<H", (size - 3) | 0x3000 | 0x8000)   # flag 1
            out += body
    return bytes(out)


def pad_source_for_compression(src: bytes) -> bytes:
    """Ensure the last 4096-byte chunk is short enough for literal-only encoding."""
    rem = len(src) % 4096
    if rem == 0:
        return src
    if 2 + rem + (rem + 7) // 8 <= 4098:
        return src
    pad = 4096 - rem
    return src + b"\r\n" * (pad // 2) + b" " * (pad % 2)


# ---------------------------------------------------------------- dir stream records
def rec(rid, payload=b""):
    return struct.pack("<HI", rid, len(payload)) + payload


def build_dir(project_name: str, modules):
    """modules: list of (name, is_document_module)."""
    d = bytearray()
    d += rec(0x0001, struct.pack("<I", 3))                  # PROJECTSYSKIND: Win64
    d += rec(0x0002, struct.pack("<I", 0x409))              # PROJECTLCID
    d += rec(0x0014, struct.pack("<I", 0x409))              # PROJECTLCIDINVOKE
    d += rec(0x0003, struct.pack("<H", 1252))               # PROJECTCODEPAGE
    d += rec(0x0004, project_name.encode("cp1252"))         # PROJECTNAME
    d += rec(0x0005) + rec(0x0040)                          # PROJECTDOCSTRING (+unicode)
    d += rec(0x0006) + rec(0x003D)                          # PROJECTHELPFILEPATH (+unicode)
    d += rec(0x0007, struct.pack("<I", 0))                  # PROJECTHELPCONTEXT
    d += rec(0x0008, struct.pack("<I", 0))                  # PROJECTLIBFLAGS
    d += struct.pack("<HIIH", 0x0009, 4, 0x568E6FA7, 0x18)  # PROJECTVERSION (Reserved=4, major, minor)
    d += rec(0x000C) + rec(0x003C)                          # PROJECTCONSTANTS (+unicode)
    # reference: stdole (OLE Automation), as in every SOLIDWORKS macro
    name = b"stdole"
    d += rec(0x0016, name) + rec(0x003E, "stdole".encode("utf-16-le"))
    libid = b"*\\G{00020430-0000-0000-C000-000000000046}#2.0#0#C:\\Windows\\System32\\stdole2.tlb#OLE Automation"
    d += rec(0x000D, struct.pack("<I", len(libid)) + libid + struct.pack("<IH", 0, 0))
    # modules
    d += rec(0x000F, struct.pack("<H", len(modules)))       # PROJECTMODULES
    d += rec(0x0013, struct.pack("<H", 0xFFFF))             # PROJECTCOOKIE
    for mname, is_doc in modules:
        mb = mname.encode("cp1252"); mu = mname.encode("utf-16-le")
        d += rec(0x0019, mb) + rec(0x0047, mu)              # MODULENAME (+unicode)
        d += rec(0x001A, mb) + rec(0x0032, mu)              # MODULESTREAMNAME (+unicode)
        d += rec(0x001C) + rec(0x0048)                      # MODULEDOCSTRING (+unicode)
        d += rec(0x0031, struct.pack("<I", 0))              # MODULEOFFSET = 0 (no performance cache)
        d += rec(0x001E, struct.pack("<I", 0))              # MODULEHELPCONTEXT
        d += rec(0x002C, struct.pack("<H", 0xFFFF))         # MODULECOOKIE
        d += rec(0x0022 if is_doc else 0x0021)              # MODULETYPE document / procedural
        d += rec(0x002B)                                    # MODULETERMINATOR
    d += rec(0x0010)                                        # PROJECTTERMINATOR
    return bytes(d)


def build_projectwm(modules):
    out = bytearray()
    for mname, _ in modules:
        out += mname.encode("cp1252") + b"\x00" + mname.encode("utf-16-le") + b"\x00\x00"
    out += b"\x00\x00"
    return bytes(out)


def build_project_text(project_name, module_name):
    guid = "{" + str(uuid.uuid4()).upper() + "}"
    return ("ID=\"%s\"\r\nDocument=ThisLibrary/&H00000000\r\nModule=%s\r\nName=\"%s\"\r\n"
            "HelpContextID=\"0\"\r\nVersionCompatible32=\"393222000\"\r\n\r\n"
            "[Host Extender Info]\r\n&H00000001={3832D640-CF90-11CF-8E43-00A0C911005A};VBE;&H00000000\r\n\r\n"
            "[Workspace]\r\nThisLibrary=0, 0, 0, 0, C\r\n%s=22, 26, 956, 590, Z\r\n"
            % (guid, module_name, project_name, module_name)).encode("cp1252")


THISLIBRARY_SRC = (b"Attribute VB_Name = \"ThisLibrary\"\r\n"
                   b"Attribute VB_Base = \"0{801A2004-A66C-11D3-A8BD-0000861EBBD6}\"\r\n"
                   b"Attribute VB_GlobalNameSpace = False\r\n"
                   b"Attribute VB_Creatable = False\r\n"
                   b"Attribute VB_PredeclaredId = True\r\n"
                   b"Attribute VB_Exposed = True\r\n"
                   b"Attribute VB_TemplateDerived = False\r\n"
                   b"Attribute VB_Customizable = True\r\n")


# ---------------------------------------------------------------- structured storage helpers
def write_stream(stg, name, data):
    stm = stg.CreateStream(name, STGM, 0, 0)
    stm.Write(data)


def copy_tree(src_ole, src_path, dst_stg):
    """Copy every stream/storage below src_path (an OLE path list) into dst_stg."""
    for entry in src_ole.listdir(streams=True, storages=True):
        if entry[:len(src_path)] != src_path or len(entry) != len(src_path) + 1:
            continue
        name = entry[-1]
        if src_ole.get_type(entry) == olefile.STGTY_STORAGE:
            sub = dst_stg.CreateStorage(name, STGM, 0, 0)
            copy_tree(src_ole, entry, sub)
        else:
            write_stream(dst_stg, name, src_ole.openstream(entry).read())


def make_swp(swb_path, swp_path, module_name=None):
    src_text = open(swb_path, "r", encoding="utf-8", errors="replace").read()
    if module_name is None:
        module_name = os.path.splitext(os.path.basename(swb_path))[0] + "1"
    project_name = os.path.splitext(os.path.basename(swb_path))[0]
    body = src_text.replace("\r\n", "\n").replace("\n", "\r\n")
    source = ("Attribute VB_Name = \"%s\"\r\n" % module_name).encode("cp1252") + body.encode("cp1252", errors="replace")
    source = pad_source_for_compression(source)
    modules = [("ThisLibrary", True), (module_name, False)]

    tpl = olefile.OleFileIO(TEMPLATE)
    if os.path.exists(swp_path):
        os.remove(swp_path)
    root = pythoncom.StgCreateDocfile(swp_path, STGM, 0)
    apc = root.CreateStorage("apc", STGM, 0, 0)
    prj = apc.CreateStorage("The VBA Project", STGM, 0, 0)
    # SOLIDWORKS host streams, copied verbatim
    hpin = prj.CreateStorage("Host Project Item Names", STGM, 0, 0)
    copy_tree(tpl, ["apc", "The VBA Project", "Host Project Item Names"], hpin)
    for s in ("Host Project Items", "VBA Project Data", "VBA Project Signature"):
        write_stream(prj, s, tpl.openstream(["apc", "The VBA Project", s]).read())
    # VBA project
    vbaproj = prj.CreateStorage("_VBA_Project", STGM, 0, 0)
    write_stream(vbaproj, "PROJECT", build_project_text(project_name, module_name))
    write_stream(vbaproj, "PROJECTwm", build_projectwm(modules))
    vba = vbaproj.CreateStorage("VBA", STGM, 0, 0)
    write_stream(vba, "dir", compress(build_dir(project_name, modules)))
    write_stream(vba, "_VBA_PROJECT", b"\xcc\x61\xff\xff\x00\x00\x00")
    write_stream(vba, "ThisLibrary", compress(THISLIBRARY_SRC))
    write_stream(vba, module_name, compress(source))
    vba.Commit(0); vbaproj.Commit(0); prj.Commit(0); apc.Commit(0); root.Commit(0)
    tpl.close()
    return module_name


if __name__ == "__main__":
    swb, swp = sys.argv[1], sys.argv[2]
    mod = sys.argv[3] if len(sys.argv) > 3 else None
    m = make_swp(swb, swp, mod)
    print(f"wrote {swp} (module {m}, {os.path.getsize(swp)} bytes)")
