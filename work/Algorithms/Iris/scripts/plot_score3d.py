"""3D vault score space for Report 3 (Figure: fusion_score3d.png). Run from work/: python Algorithms/Iris/scripts/plot_score3d.py"""
import json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
z = np.load("Measurements/fusion/fusion_data.npz"); c = json.load(open("Measurements/fusion/fusion.json"))
n, ch = c["norm"], c["chosen"]
si = lambda d: (n["iris_median"] - d) / (1.4826 * n["iris_mad"])
sp = lambda d: (n["palm_median"] - d) / (1.4826 * n["palm_mad"])
rng = np.random.default_rng(0); k = 2500
g = rng.choice(len(z["gen_l"]), k, replace=False); gp = rng.choice(len(z["palm_gen"]), k)
i = rng.choice(len(z["imp_l"]), k, replace=False); ip = rng.choice(len(z["palm_imp"]), k)
G = np.c_[si(z["gen_l"][g]), si(z["gen_r"][g]), sp(z["palm_gen"][gp])]
I = np.c_[si(z["imp_l"][i]), si(z["imp_r"][i]), sp(z["palm_imp"][ip])]
fig = plt.figure(figsize=(5.6, 5.0)); ax = fig.add_subplot(projection="3d")
ax.scatter(*I.T, s=2, c="#c0392b", alpha=0.35, label="impostor attempts", depthshade=False)
ax.scatter(*G.T, s=2, c="#0b6e5f", alpha=0.35, label="genuine attempts", depthshade=False)
x = np.linspace(-3, 20, 80); X, Y = np.meshgrid(x, x); Zp = (ch["tau"] - X - Y) / ch["w"]
Zp = np.where((Zp >= -3) & (Zp <= 22) & (X >= ch["f_i"]) & (Y >= ch["f_i"]), Zp, np.nan)
ax.plot_surface(X, Y, Zp, color="#1e2761", alpha=0.45, linewidth=0)
ax.set_xlim(-3, 20); ax.set_ylim(-3, 20); ax.set_zlim(-3, 22)
ax.set_xlabel("$s_L$ (left iris)"); ax.set_ylabel("$s_R$ (right iris)"); ax.set_zlabel("$s_P$ (palm)")
ax.view_init(elev=24, azim=-130)
ax.legend(loc="upper right", markerscale=5, fontsize=9, frameon=False)
ax.set_xticks([0, 5, 10, 15, 20]); ax.set_yticks([0, 5, 10, 15, 20]); ax.set_zticks([0, 5, 10, 15, 20])
plt.tight_layout(); plt.savefig("../Reports/Report_03/imgs/fusion_score3d.png", dpi=200)
