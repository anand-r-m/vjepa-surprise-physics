"""P16: independent check of the exploratory latent ideal predictor (notes/PHYSCUT_LATENT_IDEAL.md), and two IntPhys keys.

Written without reading scripts/physcut_latent_ideal.py or results/analysis/physcut_latent_ideal.json.
Value: stored masks, per-scene model effects of verify/p13, index resampling (seed 0).
Second check: masks rebuilt here from the clip pixels, model effects from the raw S files, multinomial weights (seed 1).

    .venv/bin/python verify/p16_latent_ideal.py OUT.json [--append]
OUT.json holds the numbers and is written first; --append then adds the entries to results/VERIFIED.json."""
import argparse, collections, copy, datetime, glob, hashlib, json, os
from multiprocessing import Pool
import cv2
import numpy as np

NB, V, D = 10_000, 'results/VERIFIED.json', 'data/physcut/main'
PROPS, POOL, MODELS = ('solidity', 'support', 'permanence'), ('solidity', 'support'), ('M1', 'M1H', 'M2')
CS = (2, 4, 6, 8, 10)
CLIPS = ('A1_cam1', 'A2_cam1', 'B1_cam1', 'B2_cam1', 'A1_shift', 'B2_shift')
REL, CIW, NSEED = 1e-6, 0.05, 40       # same rules as p14: points relative, interval ends 5% of the width, else range over 40 seeds
ci = lambda b: [float(x) for x in np.percentile(b, [2.5, 97.5])]


def scene_masks(job):
    """(P_A, P_B, H) masks from the pixels, and the frame hashes of the six clips."""
    stem, t = job
    c, hs = {}, []
    for k in CLIPS:
        f = np.load(f'{D}/{stem}_{k}.npz')['frames']; hs.append(hashlib.sha256(f.tobytes() + str(f.shape).encode()).hexdigest()); f = f[0:95:2]
        c[k] = np.stack([cv2.resize(x, (224, 224), interpolation=cv2.INTER_LINEAR) for x in f]).astype(np.int16)
    ne = lambda a, b: np.array([bool((x != y).any()) for x, y in zip(c[a], c[b])])
    pre = np.arange(48) * 2 < t
    out = np.zeros((3, 17, 5), bool)
    for i, (ctx, res) in enumerate(((ne('A1_cam1', 'B1_cam1'), ne('A1_cam1', 'A2_cam1')), (ne('B2_cam1', 'A2_cam1'), ne('B2_cam1', 'B1_cam1')))):
        assert not ctx[~pre].any() and not res[pre].any(), stem
        for w in range(17):
            for j, C in enumerate(CS):
                s = slice(2 * w, 2 * w + C)
                out[i, w, j] = ctx[s].any() and not res[s].any()
                out[2, w, j] = pre[2 * w + C - 1]
    return stem, (out, hs)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--append', action='store_true'); a = ap.parse_args()
    man = json.load(open(f'{D}/manifest.json')); SC = {p: sorted((s for s in man['scenes'] if s['property'] == p), key=lambda s: s['seed']) for p in PROPS}
    n = {p: len(SC[p]) for p in PROPS}; J = json.load(open('verify/p13_physcut_main.json')); PS, PRI = J['per_scene_primary'], J['results']['primary']
    Z = {m: dict(np.load(glob.glob(f'results/raw/physcut_latent_ideal_*/results/LATENT_IDEAL_{m}/latent_ideal.npz')[0])) for m in MODELS}
    with Pool(6) as pl: M = dict(pl.imap_unordered(scene_masks, [(f"{p}_{s['seed']}", s['t_star']) for p in PROPS for s in SC[p]], chunksize=4))
    HS = {k: v[1] for k, v in M.items()}; M = {k: v[0] for k, v in M.items()}
    info = collections.OrderedDict(); bad = 0; at = {}
    for m, z in Z.items():
        assert list(z['pairs']) == ['A1_cam1|A2_cam1', 'B2_cam1|B1_cam1', 'A1_shift|A1_cam1', 'B2_shift|B2_cam1'] and tuple(z['context_lengths']) == CS
        assert np.isfinite(z['d']).all() and (z['d'] >= 0).all()
        at[m] = {f'{p}_{s}': i for i, (p, s) in enumerate(zip(z['property'], z['seed']))}
        assert set(at[m]) == set(M) and len(z['d']) == 250
        for p in PROPS:
            for s in SC[p]:
                i = at[m][f"{p}_{s['seed']}"]
                assert z['t_star'][i] == s['t_star'] and tuple(z['clips']) == CLIPS and list(z['frame_hash'][i]) == HS[f"{p}_{s['seed']}"]
                bad += int((np.stack([z['mask_P_A'][i], z['mask_P_B'][i], z['mask_H'][i]]) != M[f"{p}_{s['seed']}"]).sum())
    info['masks'] = f'250 scenes x 3 masks x 85 cells rebuilt from pixels, {bad} cells differ from the stored masks'; print(info['masks']); assert bad == 0

    # raw model scores -> per-scene effects, all windows and restricted to the ideal's cells
    X = {m: {} for m in MODELS}
    for m in MODELS:
        for f in glob.glob(f'results/raw/physcut_main_*/results/MAIN_{m}_physcut_s1_h?/surprise.npz'):
            z = np.load(f); X[m].update(zip(map(str, z['video_ids']), z['S'].astype(np.float64)))
    A, B, G = {}, {}, {}
    for m in MODELS:
        d = Z[m]['d'].astype(np.float64)
        for p in PROPS:
            ix = np.array([at[m][f"{p}_{s['seed']}"] for s in SC[p]]); z = Z[m]
            Pi = (np.where(z['mask_P_A'][ix], d[ix, 0], 0).sum((1, 2)) + np.where(z['mask_P_B'][ix], d[ix, 1], 0).sum((1, 2))) / 170
            Hi = (np.where(z['mask_H'][ix], d[ix, 2] + d[ix, 3], 0)).sum((1, 2)) / 170
            A[m, p] = dict(P=Pi, H=Hi, mP=np.array(PS[m]['P_cam1'][p]), mH=np.array(PS[m]['H'][p]))
            rows = []
            for s in SC[p]:
                k = f"{p}_{s['seed']}"; q, (ma, mb, mh) = d[at[m][k]], M[k]; g = lambda c: X[m][f'{k}_{c}']
                dA, dB = g('A2_cam1') - g('A1_cam1'), g('B1_cam1') - g('B2_cam1'); hA, hB = g('A1_shift') - g('A1_cam1'), g('B2_shift') - g('B2_cam1')
                rows.append((np.mean([q[0][ma].sum(), q[1][mb].sum()]) / 85, np.mean([q[2][mh].sum(), q[3][mh].sum()]) / 85,
                             (dA.mean() + dB.mean()) / 2, (hA.mean() + hB.mean()) / 2,
                             (dA[ma].sum() + dB[mb].sum()) / 170, (hA[mh].sum() + hB[mh].sum()) / 170,
                             ((q[0][ma] ** 2).sum() + (q[1][mb] ** 2).sum()) / 170, ((q[2][mh] ** 2).sum() + (q[3][mh] ** 2).sum()) / 170,
                             (g('A1_cam1').mean() + g('B2_cam1').mean()) / 2))
            B[m, p] = dict(zip(('P', 'H', 'mP', 'mH'), np.array(rows).T[:4])); G[m, p] = np.array(rows).T[4:]
    r = np.random.default_rng(0); IDX = {p: r.integers(0, n[p], size=(NB, n[p])) for p in PROPS}
    mult = lambda seed: (lambda g: {p: g.multinomial(n[p], np.full(n[p], 1 / n[p]), size=NB) / n[p] for p in PROPS})(np.random.default_rng(seed))
    W = {s: mult(s) for s in range(1, NSEED + 1)}
    Q = {'P': ('P', None), 'H': ('H', None), 'R': ('P', 'H'), 'shareP': ('mP', 'P'), 'shareH': ('mH', 'H'), 'Rmodel': ('mP', 'mH')}

    def est(T, m, q, p, bm):
        if p == 'pooled': u = [est(T, m, q, k, bm) for k in POOL]; return (u[0][0] + u[1][0]) / 2, (u[0][1] + u[1][1]) / 2
        num, den = Q[q]; x = T[m, p]
        return (x[num].mean(), bm(x[num], p)) if den is None else (x[num].mean() / x[den].mean(), bm(x[num], p) / bm(x[den], p))
    WHAT = dict(P='P_ideal: sum of d(possible, impossible) over the (w, C) whose context has shown the A/B difference and not yet the outcome, divided by 85.',
                H='H_ideal: sum of d(shift, cam1) over the (w, C) whose context ends before the join, divided by 85.',
                R='R_ideal = mean P_ideal / mean H_ideal.', shareP='Mean P(cam1) of the model / mean P_ideal. Descriptive.',
                shareH='Mean H of the model / mean H_ideal. Not in the definition note; added by the verifier on request. Descriptive.')
    BASE = "EXPLORATORY, planned in the frozen plan, run after the main results were known. Latent ideal predictor (notes/PHYSCUT_LATENT_IDEAL.md), d = mean absolute difference of the model's target features. "
    recs, res = [], {}
    src = lambda m: [f'LATENT_IDEAL_{m}', 'verify/p13_physcut_main.json', f'MAIN_{m}_physcut_s1_h1', f'MAIN_{m}_physcut_s1_h2']
    for m in MODELS:
        for p in PROPS + ('pooled',):
            for q in Q:
                e, b = est(A, m, q, p, lambda x, k: x[IDX[k]].mean(1)); e2, b2 = est(B, m, q, p, lambda x, k: W[1][k] @ x)
                c, c2 = ci(b), ci(b2); ok = abs(e - e2) <= REL * abs(e); wd = c[1] - c[0]; five = max(abs(c[0] - c2[0]), abs(c[1] - c2[1])) <= CIW * wd; extra = ''
                if ok and not five:
                    al = np.array([ci(est(B, m, q, p, lambda x, k: W[s][k] @ x)[1]) for s in W]); five = bool(((al.min(0) <= c) & (c <= al.max(0))).all())
                    extra = f' Interval ends differ from the second draws by more than 5% of the width; over 40 other seeds the lower end is {al[:, 0].min():.4g} to {al[:, 0].max():.4g}, the upper end {al[:, 1].min():.4g} to {al[:, 1].max():.4g}.'
                res[f'{q}_{p}_{m}'] = dict(est=float(e), ci=c, est2=float(e2), ci2=c2, ok=bool(ok and five))
                if q == 'Rmodel':
                    if p in PRI[m]['R']: assert abs(e - PRI[m]['R'][p]['est']) <= 1e-9 and PRI[m]['R'][p]['measure'] == 'R'
                    continue
                t = 'Mean of the solidity and support values.' if p == 'pooled' else f'{n[p]} scenes.'
                recs.append(dict(key=f'physcut_main_latideal_{q}_{p}_{m}', value=float(e), ci=c, unit='score units' if q in 'PH' else 'ratio', sources=src(m),
                                 tolerance=f'relative {REL}; interval ends within 5% of the interval width (other bootstrap draws)' + ('; exceeded here, so each end must lie within its range over 40 other bootstrap seeds' if extra else ''),
                                 status='verified' if ok and five else 'mismatch', exploratory=True, note=BASE + WHAT[q] + ' ' + t + ' 95% percentile interval, 10,000 resamples of scenes within property, seed 0.' + extra))
        rd = {}
        for p in ('pooled',) + POOL:
            i, r_ = res[f'R_{p}_{m}'], PRI[m]['R'][p]; ov = lambda x, y: not (x[0] > y[1] or y[0] > x[1])
            i2 = ov(i['ci2'], res[f'Rmodel_{p}_{m}']['ci2']); o1 = ov(i['ci'], r_['ci']); rd[p] = (o1, i2, i['est'], i['ci'], r_['est'], r_['ci'])
        txt = lambda x: 'overlap' if x[0] else ('R_ideal above, no overlap' if x[2] > x[4] else 'R_ideal below, no overlap')
        res[f'reading_{m}'] = {p: txt(x) for p, x in rd.items()}
        recs.append(dict(key=f'physcut_main_latideal_reading_{m}', value=res[f'reading_{m}'], ci=None, unit='category', sources=src(m), tolerance='exact; same answer with other bootstrap draws',
                         status='verified' if all(x[0] == x[1] for x in rd.values()) else 'mismatch', exploratory=True,
                         note=BASE + 'Do the 95% intervals of R_ideal and of the R of the model overlap? ' + ' '.join(f'{p}: {x[2]:.4g} [{x[3][0]:.4g}, {x[3][1]:.4g}] against {x[4]:.4g} [{x[5][0]:.4g}, {x[5][1]:.4g}].' for p, x in rd.items())))
    for m in MODELS:       # diagnostics, not entries
        for p in PROPS:
            mp, mh, sp, sh, S = G[m, p].mean(1); q = B[m, p]
            info[f'diag_{m}_{p}'] = dict(model_P_in_ideal_cells=mp, shareP_in_cells=mp / q['P'].mean(), shareH_in_cells=mh / q['H'].mean(), R_model_in_cells=mp / mh, R_ideal_squared_d=sp / sh,
                                         base_error=S, d_P_cell=float(q['P'].sum() * 170 / sum(M[f"{p}_{s['seed']}"][:2].sum() for s in SC[p])), d_H_cell=float(q['H'].sum() * 85 / sum(M[f"{p}_{s['seed']}"][2].sum() for s in SC[p])))

    # ---- IntPhys: V-JEPA 2 minus copy-last of the 224 px runs, both on the repaired videos
    def table(run, key):
        z = np.load(glob.glob(f'results/raw/*/results/{run}/surprise.npz')[0]); s = z[key].astype(np.float64).min(2).mean(1); t = collections.defaultdict(lambda: [[], []])
        for x, pid, l in zip(s, z['pair_id'], z['label']): t[str(pid)[:5]][int(l)].append(x)
        assert len(t) == 90 and all(len(u) == len(v) == 2 for u, v in t.values())
        return {k: np.mean(v[1]) - np.mean(v[0]) for k, v in t.items()}
    a2, bl = table('EXPL_M2_ipdev_seamfix_s1', 'S'), table('EXPL_M1_ipdev_seamfix_s1', 'B2'); ks = sorted(a2); assert ks == sorted(bl)
    blk = np.array([k.split('/')[0] for k in ks]); assert sorted(collections.Counter(blk).values()) == [30, 30, 30]
    for tie in ('strict', 'tiehalf'):
        f = lambda x: float(x > 0) if tie == 'strict' or abs(x) > 1e-4 else .5
        y = np.array([100 * (f(a2[k]) - f(bl[k])) for k in ks]); cs = []
        for seed, meth in ((20261015, 'i'), (2, 'm')):
            g = np.random.default_rng(seed); tot = np.zeros(NB)
            for b in sorted(set(blk)):
                v = y[blk == b]; tot += v[g.integers(0, 30, (NB, 30))].sum(1) if meth == 'i' else g.multinomial(30, np.full(30, 1 / 30), size=NB) @ v
            cs.append(ci(tot / 90))
        p15 = {'strict': (0.0, [-12.22, 12.22]), 'tiehalf': (10.56, [2.78, 17.78])}[tie]
        ok = abs(y.mean() - p15[0]) < .1 and all(abs(u - v) <= 1.5 for o in (cs[1], p15[1]) for u, v in zip(cs[0], o))
        res[f'intphys_{tie}'] = dict(est=float(y.mean()), ci=cs[0], ci2=cs[1], ok=bool(ok))
        recs.append(dict(key=f'seam_diff.M2.model_minus_copylast224_seamfix.quad.{tie}', value=round(float(y.mean()), 2) + 0., ci=[round(x, 2) for x in cs[0]], unit='pp',
                         sources=['EXPL_M2_ipdev_seamfix_s1', 'EXPL_M1_ipdev_seamfix_s1'], tolerance='0.1 pp (CI ends 1.5 pp)', status='verified' if ok else 'mismatch', exploratory=True,
                         note=f'EXPLORATORY (post-hoc, not preregistered; notes/SEAM_EXPLORATORY.md). V-JEPA 2 minus copy-last-frame, both on the repaired videos, sets, {tie}. Copy-last is the 224 px version (B2 of the M1 runs), the row printed in Table 1; seam_diff.M2.model_minus_copylast_seamfix.* uses 256 px. CI: 10,000 resamples of 90 sets, block-stratified, seed 20261015. Same point in verify/p15_paper_audit.py.'))
    json.dump(dict(info=info, results=res), open(a.out, 'w'), indent=1)
    full = []
    for e in recs:
        e['compared_with'] = 'verify/p16_latent_ideal.py (second computation in the same script: ' + ('masks from pixels, raw S files, ' if 'latideal' in e['key'] else '') + 'other bootstrap draws)'; full.append(e)
        if e['ci']: full.append(dict(e, key=e['key'] + '_ci', value=e['ci'], ci=None, note=f"95% interval of {e['key']}. " + e['note']))
    print(len(full), 'entries;', [e['key'] for e in full if e['status'] != 'verified'])
    if a.append:
        J = json.load(open(V)); old = copy.deepcopy(J['entries']); assert not {e['key'] for e in old} & {e['key'] for e in full}
        J['entries'] += full; J['generator'] += ' + verify/p16_latent_ideal.py (P16: latent ideal predictor, two IntPhys differences)'; J['generated'] = datetime.date.today().isoformat()
        json.dump(J, open(V + '.tmp', 'w'), indent=1, allow_nan=False); N = json.load(open(V + '.tmp')); assert N['entries'][:len(old)] == old
        os.replace(V + '.tmp', V); print('appended', len(old), '->', len(N['entries']))


if __name__ == '__main__': main()
