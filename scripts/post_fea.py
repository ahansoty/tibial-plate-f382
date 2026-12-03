"""post_fea.py - convert SOLIDWORKS bitmap exports to PNG and sanity-check the FEA CSVs."""
import csv, glob, os, sys
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")

def convert_bitmaps():
    for b in sorted(glob.glob(os.path.join(OUT, "*.bmp"))):
        p = b[:-4] + ".png"
        im = Image.open(b)
        im.save(p)
        print(f"  {os.path.basename(p):40s} {im.size[0]}x{im.size[1]}")

def show_csv(name):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        print(f"  !! {name} missing"); return []
    rows = list(csv.DictReader(open(p)))
    print(f"  {name}: {len(rows)} rows")
    for r in rows:
        print("    " + ", ".join(f"{k}={v}" for k, v in r.items() if v != ""))
    return rows

if __name__ == "__main__":
    print("bitmaps -> png")
    convert_bitmaps()
    print("csv files")
    conv = show_csv("mesh_convergence.csv")
    res = show_csv("fea_results.csv")
    required = ["fea_bending_stress.png", "fea_bending_deflection.png", "fea_bending_fos.png", "fea_torsion_stress.png"]
    missing = [f for f in required if not os.path.exists(os.path.join(OUT, f))]
    print("required images missing:", missing or "none")
    sys.exit(1 if missing or len(conv) < 3 or len(res) < 2 else 0)
