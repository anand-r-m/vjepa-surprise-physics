"""EXPLORATORY analysis of the render-noise seam runs (notes/SEAM_EXPLORATORY.md). Strict pair / quadruplet accuracy with a
90-quadruplet bootstrap. Usage: python scripts/seam_exploratory.py  (skips runs that are not there yet)."""
import glob
import json
import numpy as np

IDX = np.random.default_rng(0).integers(0, 90, (10000, 90))
CLEAN = dict(M1="P4_M1_ipdev_clean_s1", M1H="P2H_M1H_ipdev_clean_s1", M2="P4_M2_ipdev_clean-mi0_s1")
ORIG_BLUR = dict(M1="P4_M1_ipdev_blur-mid_s1", M2="P4_M2_ipdev_blur-mid_s1")


def load(run, key):
    p = [x for x in glob.glob(f"results/raw/*/results/{run}/surprise.npz") if "failed" not in x and "partial" not in x]
    if len(p) != 1:
        return None
    z = np.load(p[0])
    if key not in z.files:
        return None
    v = z[key].astype(float).min(-1).mean(1)
    return {(a, int(l)): x for a, l, x in zip(z["pair_id"], z["label"], v)}, {(a, int(l)): h for a, l, h in zip(z["pair_id"], z["label"], z["video_hash"])}


def margins(imp, pos):
    pairs = sorted(a for a, l in imp if l == 1)
    assert len(pairs) == 180
    m = np.array([imp[a, 1] - pos[a, 0] for a in pairs]).reshape(90, 2)       # rows = quadruplets
    assert all(pairs[2 * i].rsplit("/", 1)[0] == pairs[2 * i + 1].rsplit("/", 1)[0] for i in range(90))
    return m


def row(m):
    ci = lambda x: [round(100 * float(y), 1) for y in (x.mean(), *np.percentile(x[IDX].mean(1), [2.5, 97.5]))]
    return dict(pair=ci((m > 0).mean(1)), quad=ci((m.sum(1) > 0).astype(float)), near_ties=int((np.abs(m) <= 1e-4).sum()))


out = {}
for M in ("M1", "M1H", "M2"):
    for key, name in (("S", M), ("B2", f"copy-last ({M} input)")):
        c, f = load(CLEAN[M], key), load(f"EXPL_{M}_ipdev_seamfix_s1", key)
        if c:
            out[f"{name} | original"] = row(margins(c[0], c[0]))
        if M in ORIG_BLUR and (b := load(ORIG_BLUR[M], key)):
            out[f"{name} | original + blur"] = row(margins(b[0], b[0]))
        if f:
            out[f"{name} | seam removed"] = row(margins(f[0], f[0]))
            if c:                                                            # possible clips are untouched: same pixels, same score across sessions
                k = [x for x in f[0] if x[1] == 0]
                print(f"{name}: possible-clip hashes equal {np.mean([f[1][x] == c[1][x] for x in k]):.3f}, max |score change| {max(abs(f[0][x] - c[0][x]) for x in k):.2e}")
        if f and (o := load(f"EXPL_{M}_ipdev_seamonly_s1", key)):
            out[f"{name} | seam only"] = row(margins(o[0], f[0]))
        if fb := load(f"EXPL_{M}_ipdev_seamfix-blurmid_s1", key):
            out[f"{name} | seam removed + blur"] = row(margins(fb[0], fb[0]))
for k, v in out.items():
    print(f"{k:45s} pair {v['pair']}  quad {v['quad']}  near-ties {v['near_ties']}")
json.dump(out, open("results/analysis/seam_exploratory.json", "w"), indent=1)
