"""make_swp2.py - .swp builder templated on a .swp written by this SOLIDWORKS version."""
import os, struct, sys, tempfile, uuid, glob, re
import olefile, pythoncom
from win32com import storagecon
from make_swp import pad_source_for_compression, rec, build_projectwm, write_stream, copy_tree, STGM
from ovba_compress import compress
from dump_swp import decompress

def newest_sw_template():
    cands = glob.glob(os.path.join(tempfile.gettempdir(), "swx*", "Setup.swp"))
    return max(cands, key=os.path.getmtime)

def build_dir(project_name, modules, version, thislib_offset):
    d = bytearray()
    d += rec(0x0001, struct.pack("<I", 3)); d += rec(0x0002, struct.pack("<I", 0x409)); d += rec(0x0014, struct.pack("<I", 0x409))
    d += rec(0x0003, struct.pack("<H", 1252)); d += rec(0x0004, project_name.encode("cp1252"))
    d += rec(0x0005) + rec(0x0040) + rec(0x0006) + rec(0x003D)
    d += rec(0x0007, struct.pack("<I", 0)); d += rec(0x0008, struct.pack("<I", 0))
    d += struct.pack("<HIIH", 0x0009, 4, version[0], version[1])
    d += rec(0x000C) + rec(0x003C)
    libid = rb"*\G{00020430-0000-0000-C000-000000000046}#2.0#0#C:\Windows\System32\stdole2.tlb#OLE Automation"
    d += rec(0x0016, b"stdole") + rec(0x003E, "stdole".encode("utf-16-le"))
    d += rec(0x000D, struct.pack("<I", len(libid)) + libid + struct.pack("<IH", 0, 0))
    d += rec(0x000F, struct.pack("<H", len(modules))); d += rec(0x0013, struct.pack("<H", 0xFFFF))
    for mname, is_doc, offset in modules:
        mb = mname.encode("cp1252"); mu = mname.encode("utf-16-le")
        d += rec(0x0019, mb) + rec(0x0047, mu) + rec(0x001A, mb) + rec(0x0032, mu) + rec(0x001C) + rec(0x0048)
        d += rec(0x0031, struct.pack("<I", offset)) + rec(0x001E, struct.pack("<I", 0)) + rec(0x002C, struct.pack("<H", 0xFFFF))
        d += rec(0x0022 if is_doc else 0x0021) + rec(0x002B)
    d += rec(0x0010)
    return bytes(d)

def make(swb_path, swp_path, module_name, variant):
    tpl_path = newest_sw_template()
    tpl = olefile.OleFileIO(tpl_path)
    base = ["apc", "The VBA Project", "_VBA_Project"]
    prj_txt = tpl.openstream(base + ["PROJECT"]).read().decode("latin1")
    prot = "".join(l + "\r\n" for l in prj_txt.split("\r\n") if l.startswith(("CMG=", "DPB=", "GC=")))
    vbaproj_stream = tpl.openstream(base + ["VBA", "_VBA_PROJECT"]).read()
    thislib_stream = tpl.openstream(base + ["VBA", "ThisLibrary"]).read()
    d = decompress(tpl.openstream(base + ["VBA", "dir"]).read())
    # template's PROJECTVERSION and ThisLibrary MODULEOFFSET
    i = d.index(struct.pack("<HI", 0x0009, 4)); major, minor = struct.unpack_from("<IH", d, i + 6)
    j = d.index(struct.pack("<HI", 0x0031, 4)); tl_off = struct.unpack_from("<I", d, j + 6)[0]
    project_name = os.path.splitext(os.path.basename(swb_path))[0]
    body = open(swb_path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n").replace("\n", "\r\n")
    source = pad_source_for_compression(("Attribute VB_Name = \"%s\"\r\n" % module_name).encode("cp1252") + body.encode("cp1252", "replace"))
    guid = "{" + str(uuid.uuid4()).upper() + "}"
    proj_text = ("ID=\"%s\"\r\nDocument=ThisLibrary/&H00000000\r\nModule=%s\r\nName=\"%s\"\r\nHelpContextID=\"0\"\r\nVersionCompatible32=\"393222000\"\r\n%s\r\n"
                 "[Host Extender Info]\r\n&H00000001={3832D640-CF90-11CF-8E43-00A0C911005A};VBE;&H00000000\r\n" % (guid, module_name, project_name, prot if variant["prot"] else ""))
    if variant["workspace"]:
        proj_text += "\r\n[Workspace]\r\nThisLibrary=0, 0, 0, 0, C\r\n%s=22, 26, 956, 590, Z\r\n" % module_name
    if os.path.exists(swp_path): os.remove(swp_path)
    root = pythoncom.StgCreateDocfile(swp_path, STGM, 0)
    apc = root.CreateStorage("apc", STGM, 0, 0); prj = apc.CreateStorage("The VBA Project", STGM, 0, 0)
    hpin = prj.CreateStorage("Host Project Item Names", STGM, 0, 0); copy_tree(tpl, ["apc", "The VBA Project", "Host Project Item Names"], hpin)
    for s in ("Host Project Items", "VBA Project Data", "VBA Project Signature"):
        write_stream(prj, s, tpl.openstream(["apc", "The VBA Project", s]).read())
    vbaproj = prj.CreateStorage("_VBA_Project", STGM, 0, 0)
    write_stream(vbaproj, "PROJECT", proj_text.encode("cp1252"))
    modules = [("ThisLibrary", True, tl_off if variant["thislib_verbatim"] else 0), (module_name, False, 0)]
    write_stream(vbaproj, "PROJECTwm", build_projectwm([(m[0], m[1]) for m in modules]))
    vba = vbaproj.CreateStorage("VBA", STGM, 0, 0)
    write_stream(vba, "dir", compress(build_dir(project_name, modules, (major, minor), tl_off)))
    if variant["vbaproj"] == "verbatim": write_stream(vba, "_VBA_PROJECT", vbaproj_stream)
    elif variant["vbaproj"] == "header7": write_stream(vba, "_VBA_PROJECT", vbaproj_stream[:7])
    else: write_stream(vba, "_VBA_PROJECT", b"\xcc\x61\xff\xff\x00\x00\x00")
    if variant["thislib_verbatim"]:
        write_stream(vba, "ThisLibrary", thislib_stream)
    else:
        src = decompress(thislib_stream[tl_off:])
        write_stream(vba, "ThisLibrary", compress(src))
    write_stream(vba, module_name, compress(source))
    for st in (vba, vbaproj, prj, apc, root): st.Commit(0)
    tpl.close()

if __name__ == "__main__":
    swb, swp, mod = sys.argv[1], sys.argv[2], sys.argv[3]
    variant = dict(prot=True, workspace=False, vbaproj="verbatim", thislib_verbatim=True)
    for k in sys.argv[4:]:
        key, val = k.split("=")
        variant[key] = (val if key == "vbaproj" else val == "1")
    make(swb, swp, mod, variant); print("wrote", swp, variant)
