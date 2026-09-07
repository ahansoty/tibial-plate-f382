"""Re-plot the Simulink healing-model results (simulink_results.csv) as two
single-axis panels: plate stress vs. time and plate load share vs. time."""
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = r"C:\Users\ahans\tibial-plate-f382\output"
rows = list(csv.DictReader(open(os.path.join(OUT, "simulink_results.csv"))))
t = [float(r["time_weeks"]) for r in rows]
sigma = [float(r["plate_stress_MPa"]) for r in rows]
share = [100 * float(r["plate_load_share"]) for r in rows]
kbone = [float(r["k_bone_N_per_m"]) / 1e6 for r in rows]

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e1"
BLUE, AQUA = "#2a78d6", "#1baf7a"

fig, axes = plt.subplots(2, 1, figsize=(8.5, 7.2), sharex=True, facecolor=SURFACE)
fig.subplots_adjust(hspace=0.32, left=0.11, right=0.97, top=0.9, bottom=0.09)

for ax in axes:
    ax.set_facecolor(SURFACE)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.grid(True, color=GRID, linewidth=1, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, labelsize=10)
    ax.set_xlim(0, 12)
    ax.set_xticks(range(0, 13, 2))

ax = axes[0]
ax.plot(t, sigma, color=BLUE, linewidth=2, solid_capstyle="round", solid_joinstyle="round")
for tt, val in ((t[0], sigma[0]), (t[-1], sigma[-1])):
    ax.plot(tt, val, "o", color=BLUE, markersize=8, markeredgecolor=SURFACE, markeredgewidth=2, clip_on=False)
ax.annotate(f"{sigma[0]:.0f} MPa", (t[0], sigma[0]), xytext=(8, 6), textcoords="offset points", color=INK, fontsize=10)
ax.annotate(f"{sigma[-1]:.0f} MPa", (t[-1], sigma[-1]), xytext=(-8, 10), textcoords="offset points", ha="right", color=INK, fontsize=10)
ax.set_ylim(0, 250)
ax.set_ylabel("Plate stress (MPa)", color=INK)
ax.set_title("Plate stress during healing  (400 N axial load, Ti-6Al-4V LCP, lumped model)", color=INK, fontsize=11, loc="left")

ax = axes[1]
ax.plot(t, share, color=AQUA, linewidth=2, solid_capstyle="round", solid_joinstyle="round")
for tt, val in ((t[0], share[0]), (t[-1], share[-1])):
    ax.plot(tt, val, "o", color=AQUA, markersize=8, markeredgecolor=SURFACE, markeredgewidth=2, clip_on=False)
ax.annotate(f"{share[0]:.0f} %", (t[0], share[0]), xytext=(8, -14), textcoords="offset points", color=INK, fontsize=10)
ax.annotate(f"{share[-1]:.0f} %", (t[-1], share[-1]), xytext=(-8, 10), textcoords="offset points", ha="right", color=INK, fontsize=10)
ax.set_ylim(0, 110)
ax.set_ylabel("Load carried by plate (%)", color=INK)
ax.set_xlabel("Time after fixation (weeks)", color=INK)
ax.set_title("Share of the axial load carried by the plate  (callus stiffens along a logistic curve to 30 % of intact tibia)", color=INK, fontsize=11, loc="left")

fig.savefig(os.path.join(OUT, "simulink_stress_vs_time.png"), dpi=160, facecolor=SURFACE)
print("wrote simulink_stress_vs_time.png")

# callus stiffness curve (supporting figure)
fig2, ax = plt.subplots(figsize=(8.5, 3.6), facecolor=SURFACE)
fig2.subplots_adjust(left=0.11, right=0.97, top=0.86, bottom=0.17)
ax.set_facecolor(SURFACE)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(GRID)
ax.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
ax.tick_params(colors=INK2, labelsize=10)
ax.plot(t, kbone, color=BLUE, linewidth=2)
ax.plot(t[-1], kbone[-1], "o", color=BLUE, markersize=8, markeredgecolor=SURFACE, markeredgewidth=2, clip_on=False)
ax.annotate(f"{kbone[-1]:.2f} MN/m", (t[-1], kbone[-1]), xytext=(-8, -16), textcoords="offset points", ha="right", color=INK, fontsize=10)
ax.axhline(1.2, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
ax.annotate("plate stiffness 1.20 MN/m", (0.2, 1.2), xytext=(0, 6), textcoords="offset points", color=INK2, fontsize=9)
ax.set_xlim(0, 12); ax.set_xticks(range(0, 13, 2)); ax.set_ylim(0, 1.4)
ax.set_xlabel("Time after fixation (weeks)", color=INK)
ax.set_ylabel("Callus stiffness (MN/m)", color=INK)
ax.set_title("Callus stiffness k_bone(t) = 0.3 x 3.5e6 / (1 + exp(-0.8 (t - 6)))", color=INK, fontsize=11, loc="left")
fig2.savefig(os.path.join(OUT, "simulink_bone_stiffness.png"), dpi=160, facecolor=SURFACE)
print("wrote simulink_bone_stiffness.png")
