"""P15: (1) fresh recomputation of the exploratory IntPhys numbers printed in the ICACCP paper, (2) entries for the
controls that were run but not reported, (3) check of every table cell. verify/p12_seam_recompute.py is not used.

    .venv/bin/python verify/p15_paper_audit.py [--append]
With --append: changes only status and note of seam_* entries that agree, and adds new entries to results/VERIFIED.json."""
import argparse, collections, copy, datetime, glob, importlib.util, json, os, re
from multiprocessing import Pool
import numpy as np

NB, V = 10_000, 'results/VERIFIED.json'
DEV = 'kaggle/datasets/intphys-dev-npz'
RAW = {('M1', 'original'): 'P4_M1_ipdev_clean_s1', ('M1H', 'original'): 'P2H_M1H_ipdev_clean_s1', ('M2', 'original'): 'P4_M2_ipdev_clean-mi0_s1',
       ('M1', 'original_blurmid'): 'P4_M1_ipdev_blur-mid_s1', ('M2', 'original_blurmid'): 'P4_M2_ipdev_blur-mid_s1',
       **{(m, c): f'EXPL_{m}_ipdev_{t}_s1' for m in ('M1', 'M1H', 'M2') for c, t in (('seamfix', 'seamfix'), ('seamonly', 'seamonly'), ('seamfix_blurmid', 'seamfix-blurmid'))}}
PROPS, POOL = ('solidity', 'support', 'permanence'), ('solidity', 'support')
ci = lambda b: [float(x) for x in np.percentile(b, [2.5, 97.5])]


# ------------------------------------------------------------------ 1. IntPhys
def clip_scores(m, cond):
    """{video id: (clip score, pair, label)}; score = mean over windows of the smallest value over C."""
    run, key = RAW['M1' if m == 'B2_M1runs' else m, cond], 'B2' if m == 'B2_M1runs' else 'S'
    hit = glob.glob(f'results/raw/*/results/{run}/surprise.npz'); assert len(hit) == 1, (run, hit)
    z = np.load(hit[0]); s = np.sort(z[key].astype(np.float64), axis=2)[:, :, 0].sum(1) / 17
    assert z[key].shape[1:] == (17, 5) and np.isfinite(s).all()
    return {str(v): (x, str(p), int(l)) for v, x, p, l in zip(z['video_ids'], s, z['pair_id'], z['label'])}


def margins(m, cond):
    """(90 x 2) impossible minus possible per pair, rows = sets in sorted order."""
    imp = clip_scores(m, cond); pos = clip_scores(m, 'seamfix') if cond == 'seamonly' else imp
    d = collections.defaultdict(float)
    for x, p, l in imp.values():
        if l == 1: d[p] += x
    for x, p, l in pos.values():
        if l == 0: d[p] -= x
    assert len(d) == 180
    sets = sorted({p[:5] for p in d}); assert len(sets) == 90
    return np.array([[d[s + '/p0'], d[s + '/p1']] for s in sets]), sets


def points(m, cond, unit, tie):
    d, sets = margins(m, cond)
    if unit == 'quad': d = d.mean(1, keepdims=True)
    y = (d > 0) * 1. if not tie else np.where(np.abs(d) <= 1e-4, .5, d > 0)
    return 100 * y.mean(1), int((np.abs(d) <= 1e-4).sum())


BLOCK = np.repeat(np.arange(3), 30)                          # sets are sorted, 30 per block
_r = np.random.default_rng(7); WT = np.concatenate([_r.multinomial(30, np.full(30, 1 / 30), size=NB) for _ in range(3)], 1) / 90.


def one_video(sid):
    """Which possible clip each impossible frame equals; gap between the first join and the first visible difference."""
    f = {k: np.load(f'{DEV}/{sid.replace("/", "_")}_{k}.npz') for k in '1234'}
    ok = {k: bool(f[k]['is_possible']) for k in f}; fr = {k: f[k]['frames'] for k in f}
    P = [k for k in f if ok[k]]; out = []
    for k in f:
        if ok[k]: continue
        same = np.array([[np.array_equal(fr[k][t], fr[p][t]) for t in range(100)] for p in P])
        assert same.any(0).all(), (sid, k)
        only = np.where(same.sum(0) == 1, same.argmax(0), -1); seq = [x for x in only if x >= 0]
        n = sum(a != b for a, b in zip(seq, seq[1:])); own = P[seq[0]]
        d = np.array([np.abs(fr[k][t].astype(int) - fr[own][t].astype(int)).max() for t in range(100)])
        first, vis = int(np.flatnonzero(d > 0)[0]), np.flatnonzero(d > 3)
        n_big = [int((np.abs(fr[k][t].astype(int) - fr[own][t].astype(int)).max(-1) > 3).sum()) for t in range(100)]
        big = np.flatnonzero(np.array(n_big) >= 25)
        out.append((sid, n, first, int(vis[0]) if len(vis) else -1, int(big[0]) if len(big) else -1))
    return len(P), out


# ------------------------------------------------------------------ 2. PhysCut controls
def physcut():
    man = json.load(open('data/physcut/main/manifest.json')); JJ = json.load(open('verify/p13_physcut_main.json')); J = JJ['results']['primary']; PS = JJ['per_scene_primary']; HY = JJ['hypotheses']
    SC = {p: sorted((s for s in man['scenes'] if s['property'] == p), key=lambda s: s['seed']) for p in PROPS}
    r = np.random.default_rng(0); W = {p: r.multinomial(len(SC[p]), np.full(len(SC[p]), 1 / len(SC[p])), size=NB) / len(SC[p]) for p in PROPS}

    def load(m, key):
        o = {}
        for f in glob.glob(f'results/raw/physcut_main_*/results/MAIN_{m}_physcut_s1_h?/{"latent_copy" if key == "L" else "surprise"}.npz'):
            z = np.load(f); o.update(zip(map(str, z['video_ids']), z['S' if key == 'L' else key].astype(np.float64)))
        return o

    def arr(x, p, c, v): return np.array([x[f"{p}_{s['seed']}_{c}_{v}"].mean() for s in SC[p]])

    def P(x, p, v): return (arr(x, p, 'A2', v) + arr(x, p, 'B1', v) - arr(x, p, 'A1', v) - arr(x, p, 'B2', v)) / 2
    H = lambda x, p: (arr(x, p, 'A1', 'shift') + arr(x, p, 'B2', 'shift') - arr(x, p, 'A1', 'cam1') - arr(x, p, 'B2', 'cam1')) / 2
    K = lambda x, p: (arr(x, p, 'A1', 'cut') + arr(x, p, 'B2', 'cut')) / 2 - sum(arr(x, p, c, v) for c in ('A1', 'B2') for v in ('cam1', 'cam2')) / 4
    mean = lambda x, p, w=W: (float(x.mean()), w[p] @ x)

    def ratio(a, b, p, w=W): (u, ub), (v, vb) = mean(a, p, w), mean(b, p, w); return u / v, ub / vb

    def snr(x, p):
        n = len(x); m = W[p] @ x; return float(x.mean() / x.std(ddof=1)), m / np.sqrt((W[p] @ x ** 2 - m ** 2) * n / (n - 1))
    avg = lambda a: (sum(q[0] for q in a) / 2, sum(q[1] for q in a) / 2)
    pool = lambda f, p: avg([f(k) for k in POOL]) if p == 'pooled' else f(p)
    out = []
    for name, m, key in (('frame_diff', 'M1', 'B1'), ('encoder_change_M1', 'M1', 'B3'), ('encoder_change_M2', 'M2', 'B3')):
        x = load(m, key); src = ['verify/p13_physcut_main.json'] + [f'MAIN_{m}_physcut_s1_h{h}' for h in (1, 2)]
        what = {'frame_diff': 'Frame difference (B1, M1 run, 224 px).'}.get(name, f'Encoder change (B3, frame-to-frame change of the pooled features of {m}).')
        p0 = {p: (P(x, p, 'cam1') + P(x, p, 'cam2')) / 2 for p in PROPS}; p1 = {p: P(x, p, 'cam1') for p in PROPS}; h = {p: H(x, p) for p in PROPS}
        hci = {p: ci(mean(h[p], p)[1]) for p in PROPS}
        for p in PROPS + ('pooled',):
            q = J[name]; e, b = pool(lambda k: mean(p0[k], k), p)
            out.append((f'P0_{p}_{name}', q['P0'][p]['est'], q['P0'][p]['ci'], e, ci(b), 'score units', src, what + ' P0, primary score. Raw unscaled value.', 1e-15))
            y = {k: 100 * np.where(np.abs(p0[k]) <= 1e-6, .5, p0[k] > 0) for k in PROPS}; e, b = pool(lambda k: mean(y[k], k), p)
            out.append((f'acc_{p}_{name}', 100 * q['P0'][p]['acc4'], ci(b), e, None, '%', src, what + ' Share of scenes with P0 > 0, |P| <= 1e-6 counts 0.5. Descriptive. Interval from p15 only.', 1e-9))
            sd = any(hci[k][0] <= 0 for k in (POOL if p == 'pooled' else (p,)))
            assert sd == (q['R'][p]['measure'] != 'R'), (name, p)
            e, b = pool((lambda k: snr(p1[k], k)) if sd else (lambda k: ratio(p1[k], h[k], k)), p)
            hh = q['H'][p]; t = f' Mean H {hh["est"]:.3g} [{hh["ci"][0]:.3g}, {hh["ci"][1]:.3g}].'
            out.append((f'{"PSD" if sd else "R"}_{p}_{name}', q['R'][p]['est'], q['R'][p]['ci'], e, ci(b), 'SD units' if sd else 'ratio', src,
                        what + (' P(cam1)/SD, used instead of R because the interval of mean H is not above 0 (frozen fallback).' if sd else ' R = mean P(cam1) / mean H.') + t, 1e-10))
    # K over all 17 windows; second value through the per-clip scores of p13
    sp = importlib.util.spec_from_file_location('p13', 'verify/p13_physcut.py'); p13 = importlib.util.module_from_spec(sp); sp.loader.exec_module(p13)
    r2 = np.random.default_rng(1); W2 = {p: r2.multinomial(100, np.full(100, .01), size=NB) / 100 for p in POOL}
    for m in ('M1', 'M1H', 'M2'):
        x = load(m, 'S'); so = p13.Source({k: i for i, k in enumerate(x)}, np.array(list(x.values())))
        a, b = {p: K(x, p) for p in POOL}, {p: (P(x, p, 'cam1') + P(x, p, 'cam2')) / 2 for p in POOL}
        a2, b2 = {}, {}
        for p in POOL:
            c = [p13.clip_values(so, s, 'primary') for s in SC[p]]
            a2[p] = np.array([np.mean([d[o, 'cut'] - (d[o, 'cam1'] + d[o, 'cam2']) / 2 for o in ('A1', 'B2')]) for d in c])
            b2[p] = np.array([sum((d['A2', v] + d['B1', v] - d['A1', v] - d['B2', v]) / 4 for v in ('cam1', 'cam2')) for d in c])
        (k, kb), (z, zb) = (avg([mean(d[p], p) for p in POOL]) for d in (a, b)); (k2, kb2), (z2, zb2) = (avg([mean(d[p], p, W2) for p in POOL]) for d in (a2, b2))
        src = [f'MAIN_{m}_physcut_s1_h{h}' for h in (1, 2)]; n = 'EXPLORATORY, not in the plan. Cut effect on possible clips averaged over all 17 windows, not only those with the join. Solidity and support, equal weight. Second check through the per-clip scores of verify/p13_physcut.py.'
        out.append((f'K17_{m}', k, ci(kb), k2, ci(kb2), 'score units', src, n + ' Raw unscaled value.', 1e-15))
        out.append((f'K17_ratio_to_P0_{m}', k / z, ci(kb / zb), k2 / z2, ci(kb2 / zb2), 'ratio', src, n + ' Divided by pooled P0, which uses the same 17 windows.', 1e-10))
    # ---- numbers asked for after an internal review
    X = {**{m: load(m, 'S') for m in ('M1', 'M1H', 'M2')}, **{'latent_' + m: load(m, 'L') for m in ('M1', 'M1H', 'M2')}, 'copy_last': load('M1', 'B2')}
    z = np.load('data/physcut/main/cpu_controls.npz')
    for n, k in (('nearest_patch', 'NN'), ('const_velocity', 'CV')): X[n] = dict(zip(map(str, z['video_ids']), z[k].astype(np.float64)))
    W3 = {p: np.random.default_rng(2 + i).multinomial(len(SC[p]), np.full(len(SC[p]), 1 / len(SC[p])), size=NB) / len(SC[p]) for i, p in enumerate(PROPS)}
    vec = lambda n, k, p: np.array(PS[n][k][p])                       # per-scene values stored by p13
    runs = lambda m: [f'MAIN_{m}_physcut_s1_h{h}' for h in (1, 2)]; P13 = ['verify/p13_physcut_main.json']; CPU = ['data/physcut/main/cpu_controls.npz']
    POST = 'EXPLORATORY, asked for by a reviewer after the results were known. '; ALL = PROPS + ('pooled',)
    pt = lambda p: ' Mean of solidity and support.' if p == 'pooled' else ''
    for m in ('M1', 'M1H', 'M2'):
        l = 'latent_' + m; lsrc = [q + '/latent_copy.npz' for q in runs(m)]
        for p in ALL:
            e, b = pool(lambda k: mean(vec(m, 'P_cam1', k) - vec(l, 'P_cam1', k), k), p); e2, b2 = pool(lambda k: mean(P(X[m], k, 'cam1') - P(X[l], k, 'cam1'), k, W3), p)
            out.append((f'Pcam1_minus_copy_{p}_{m}', e, ci(b), e2, ci(b2), 'score units', P13 + runs(m) + lsrc, POST + f'P(cam1) of {m} minus P(cam1) of its latent copy, scene by scene, same resampled scenes. Not divided by H. Raw unscaled value.' + pt(p), 1e-15))
            for k0, k1, fn in (('Pcam1', 'P_cam1', lambda k: P(X[l], k, 'cam1')), ('H', 'H', lambda k: H(X[l], k))):
                e2, b2 = pool(lambda k: mean(fn(k), k), p); q = J[l][k1][p]
                out.append((f'{k0}_{p}_{l}', q['est'], q['ci'], e2, ci(b2), 'score units', P13 + lsrc, f'{k0} of the latent copy of {m}, primary score. Raw unscaled value.' + pt(p), 1e-15))
        for c, cn in (('latent_copy', l), ('nearest_patch', 'nearest_patch'), ('const_velocity', 'const_velocity')):
            f = lambda g, w: (lambda a, b: (a[0] - b[0], a[1] - b[1]))(ratio(*g(m), 'permanence', w), ratio(*g(cn), 'permanence', w))
            e, b = f(lambda n: (vec(n, 'P_cam1', 'permanence'), vec(n, 'H', 'permanence')), W); e2, b2 = f(lambda n: (P(X[n], 'permanence', 'cam1'), H(X[n], 'permanence')), W3)
            out.append((f'Rdiff_permanence_{c}_{m}', e, ci(b), e2, ci(b2), 'ratio (difference in R)', P13 + runs(m) + (lsrc if cn == l else CPU), POST + f'R of {m} minus R of {c} in object persistence, same resampled scenes. The credit rule does not cover this property.', 1e-10))
    small = lambda x: {k: v.min(1) for k, v in x.items()}             # smallest value over C, so that arr() averages over windows only
    JM = JJ['results']['minC']; sec = 'Secondary score (a) of the plan: minimum over C, then mean over windows. '
    for m in ('M1', 'M1H', 'M2', 'copy_last'):
        x = small(X[m]); sr = P13 + runs('M1' if m == 'copy_last' else m); p1 = {k: P(x, k, 'cam1') for k in PROPS}; h = {k: H(x, k) for k in PROPS}; assert all(ci(mean(h[k], k)[1])[0] > 0 for k in PROPS)
        for p in ALL:
            y = {k: 100 * np.where(np.abs(q) <= 1e-6, .5, q > 0) for k, q in ((k, (P(x, k, 'cam1') + P(x, k, 'cam2')) / 2) for k in PROPS)}; e, b = pool(lambda k: mean(y[k], k), p)
            out.append((f'acc_minC_{p}_{m}', 100 * JM[m]['P0'][p]['acc4'], ci(b), e, None, '%', sr, sec + 'Share of scenes with P0 > 0, |P| <= 1e-6 counts 0.5. Interval from p15 only.' + pt(p), 1e-9))
            e, b = pool(lambda k: ratio(p1[k], h[k], k), p); q = JM[m]['R'][p]; assert q['measure'] == 'R'
            out.append((f'R_minC_{p}_{m}', q['est'], q['ci'], e, ci(b), 'ratio', sr, sec + 'R = mean P(cam1) / mean H, both under this score.' + pt(p) + (' The zero guarantee for copying does not hold under a minimum over C.' if m == 'copy_last' else ''), 1e-10))
    for m in ('M1', 'M1H', 'M2'):
        so = p13.Source({k: i for i, k in enumerate(X[m])}, np.array(list(X[m].values()))); a, b, kj = {}, {}, {}
        for p in POOL:
            jw = [[w for w in range(17) if 4 * w < s['t_star'] <= 4 * w + 30] for s in SC[p]]
            g = lambda c, v: np.array([X[m][f"{p}_{s['seed']}_{c}_{v}"][j].mean() for s, j in zip(SC[p], jw)])
            a[p] = sum(g('A2', v) + g('B1', v) - g('A1', v) - g('B2', v) for v in ('cam1', 'cam2')) / 4
            kj[p] = (g('A1', 'cut') + g('B2', 'cut')) / 2 - sum(g(c, v) for c in ('A1', 'B2') for v in ('cam1', 'cam2')) / 4
            d = [p13.clip_values(so, s, 'windows', p13.join_windows(s['t_star'])) for s in SC[p]]
            b[p] = np.array([sum((q['A2', v] + q['B1', v] - q['A1', v] - q['B2', v]) / 4 for v in ('cam1', 'cam2')) for q in d])
        (e, eb), (e2, eb2) = avg([mean(b[p], p) for p in POOL]), avg([mean(a[p], p, W3) for p in POOL]); k, kb = avg([mean(kj[p], p) for p in POOL])
        assert abs(k - J[m]['K']['pooled']['est']) < 1e-12
        out.append((f'P0_joinwin_pooled_{m}', e, ci(eb), e2, ci(eb2), 'score units', runs(m), POST + f'P0 averaged only over the windows that contain the join, the same windows as K. K / this value = {k / e:.4g} {[float(f"{v:.4g}") for v in ci(kb / eb)]}. Raw unscaled value.', 1e-15))
        # credit rule on the two pixel controls alone, and the pilot
        ps = {}
        for c in ('const_velocity', 'nearest_patch'):
            for p in POOL: ps[c, p] = ci(ratio(P(X[m], p, 'cam1'), H(X[m], p), p)[1] - ratio(P(X[c], p, 'cam1'), H(X[c], p), p)[1])[0] > 0
        stored = {(c, p): HY[m]['credit'][c][p]['passes'] for c, p in ps}
        out.append((f'credit_pass_pixelonly_{m}', all(stored.values()), None, all(ps.values()), None, 'bool', P13 + runs(m) + CPU, POST + 'Would the credit rule hold with constant velocity and nearest patch as the only controls? True needs all four comparisons. Fails in: ' + (', '.join(f'{c} ({p})' for (c, p), v in stored.items() if not v) or 'none') + '.', 0))
    pm = json.load(open('data/physcut/pilot/manifest.json'))['scenes']; pj = json.load(open('verify/p13_physcut_pilot.json'))['hypotheses']; zc = np.load('data/physcut/pilot/cpu_controls.npz')
    for m in ('M1', 'M1H', 'M2'):
        d = glob.glob(f'results/raw/physcut_pilot_m*/results/PILOT_{m}_physcut_s1')[0]; ld = lambda f, k: (lambda q: dict(zip(map(str, q['video_ids']), q[k].astype(np.float64).mean((1, 2)))))(np.load(f))
        Q = {m: ld(d + '/surprise.npz', 'S'), 'latent_copy': ld(d + '/latent_copy.npz', 'S'), **{n: dict(zip(map(str, zc['video_ids']), zc[k].astype(np.float64).mean((1, 2)))) for n, k in (('nearest_patch', 'NN'), ('const_velocity', 'CV'))}}
        w = np.random.default_rng(0).multinomial(10, np.full(10, .1), size=NB) / 10; ok = {}
        for p in POOL:
            sd = sorted(s['seed'] for s in pm if s['property'] == p); g = lambda n, c, v: np.array([Q[n][f'{p}_{i}_{c}_{v}'] for i in sd]); assert len(sd) == 10
            pp = {n: (g(n, 'A2', 'cam1') + g(n, 'B1', 'cam1') - g(n, 'A1', 'cam1') - g(n, 'B2', 'cam1')) / 2 for n in Q}; hh = {n: (g(n, 'A1', 'shift') + g(n, 'B2', 'shift') - g(n, 'A1', 'cam1') - g(n, 'B2', 'cam1')) / 2 for n in Q}

            def meas(n, sdm):
                if not sdm: return (w @ pp[n]) / (w @ hh[n])
                mu = w @ pp[n]
                with np.errstate(all='ignore'): return mu / np.sqrt((w @ pp[n] ** 2 - mu ** 2) * 10 / 9)
            for c in ('const_velocity', 'nearest_patch', 'latent_copy'):
                sdm = any(ci(w @ hh[n])[0] <= 0 for n in (m, c)); assert sdm == (pj[m]['credit'][c][p]['measure'] != 'R'), (m, c, p); ok[c, p] = ci(meas(m, sdm) - meas(c, sdm))[0] > 0
        st = {(c, p): pj[m]['credit'][c][p]['passes'] for c, p in ok}
        if st != ok: print('pilot comparisons differ', m, {k: (st[k], ok[k]) for k in ok if ok[k] != st[k]})
        out.append((f'!physcut_pilot_credit_met_{m}', pj[m]['credit_passes'], None, all(ok.values()), None, 'bool', ['verify/p13_physcut_pilot.json', os.path.basename(d), 'data/physcut/pilot/cpu_controls.npz'], f'Credit rule in the pilot (10 scenes per property). {sum(st.values())} of 6 comparisons passed; recomputed from the raw pilot files.', 0))
    # how firm are the two narrow credit comparisons (model minus latent copy, support)?
    for m in ('M1', 'M1H'):
        x, l = load(m, 'S'), load(m, 'L'); e = []
        for sd in range(200, 240):
            w = {'support': np.random.default_rng(sd).multinomial(100, np.full(100, .01), size=NB) / 100}
            e.append(ci(ratio(P(x, 'support', 'cam1'), H(x, 'support'), 'support', w)[1] - ratio(P(l, 'support', 'cam1'), H(l, 'support'), 'support', w)[1])[1])
        print(f'upper end, support, {m} minus latent copy, 40 seeds: {min(e):.3g} to {max(e):.3g}, share below 0: {np.mean(np.array(e) < 0):.2f}')
    return out


# ------------------------------------------------------------------ 3. table cells
def tables(E):
    num = lambda s: [float(x) for x in re.findall(r'-?\d+\.?\d*', s.replace('$-$', '-'))]
    dec = lambda s: [len(x.split('.')[1]) if '.' in x else 0 for x in re.findall(r'-?\d+\.?\d*', s.replace('$-$', '-'))]
    bad, n = [], 0

    def chk(cell, vals, where):
        nonlocal n
        cell = re.sub(r'\\textbf\{(.*?)\}', r'\1', cell).replace(r'\\', '').replace('[2pt]', ''); a, d = num(cell), dec(cell)
        if len(a) != len(vals): bad.append((where, cell, vals)); return
        for x, k, v in zip(a, d, vals):
            n += 1
            if abs(x - v) > .5 * 10 ** -k * (1 + 1e-6): bad.append((where, x, v))
    T = [l.rstrip() for l in open('paper_icaccp/tables/t1_intphys.tex')]
    cols = [('original', 'quad'), ('seamfix', 'quad'), ('original', 'pair'), ('seamfix', 'pair'), ('seamonly', 'pair')]
    for lab, m in (('V-JEPA ViT-L', 'M1'), ('V-JEPA ViT-H', 'M1H'), ('V-JEPA~2 ViT-L', 'M2'), ('Copy last frame', 'B2_M1runs')):
        i = next(j for j, l in enumerate(T) if l.startswith(lab))
        for (c, u), a, b in zip(cols, T[i].split('&')[1:], T[i + 1].split('&')[1:]):
            s, h = E[f'seam_acc.{m}.{c}.{u}.strict'], E[f'seam_acc.{m}.{c}.{u}.tiehalf']; chk(a, [s['value'], h['value']], (lab, c, u)); chk(b, s['ci'], (lab, c, u, 'ci'))
    g = lambda k: E['physcut_main_' + k]
    T = [l for l in open('paper_icaccp/tables/t2_physcut.tex') if 'V-JEPA' in l]; assert len(T) == 12
    for i, l in enumerate(T):
        p, m = ('solidity', 'support', 'pooled', 'permanence')[i // 3], ('M1', 'M1H', 'M2')[i % 3]; c = l.split('&'); f = lambda e, s=1: [v / s for v in (e['value'], *e['ci'])]
        chk(c[2], f(g(f'P0_{p}_{m}'), 1e-5), (p, m, 'P0')); chk(c[3], f(g(f'R_{p}_{m}')), (p, m, 'R')); chk(c[4], [g(f'R_{p}_latent_{m}')['value']], (p, m, 'copy'))
        for q, k in zip(c[5:], (f'acc_{p}_{m}', f'acccam1_{p}_{m}', f'acccam1_{p}_latent_{m}')): chk(q, [g(k)['value']], k)
        if i % 3 == 1:
            x, y = c[0].split(); k = {'cv': 'const_velocity', 'np': 'nearest_patch'}[x]; chk(y, [g(f'R_{p}_{k}')['value']], (p, k))
            assert g(f'R_{p}_{k}')['value'] == max(g(f'R_{p}_{j}')['value'] for j in ('const_velocity', 'nearest_patch'))
    rows = [('H1: ', 'H1_pholm_', 1), ('solidity, velocity', 'credit_diff_solidity_const_velocity_', .01), ('solidity, nearest', 'credit_diff_solidity_nearest_patch_', .01),
            ('solidity, latent', 'credit_diff_solidity_latent_copy_', .01), ('support, velocity', 'credit_diff_support_const_velocity_', .01), ('support, nearest', 'credit_diff_support_nearest_patch_', .01),
            ('support, latent', 'credit_diff_support_latent_copy_', .01), ('trained minus', 'training_diff_', 1), ('without the screen', 'noscreen_P_', 1e-3), ('H2:', 'H2_diff_', 1e-3), ('H3:', 'H3_diff_', 1e-5),
            ('minimum over', 'P0_minC_', 1e-5), ('informative', 'P0_inform_', 1e-5), ('Cut effect', 'K_', 1e-3), ('Cut above', 'cut_above_violation_', 1)]
    T = [l for l in open('paper_icaccp/tables/t3_tests.tex') if l.count('&') == 3]
    for lab, k, s in rows:
        l = [x for x in T if lab in x.split('&')[0]]; assert len(l) == 1, lab
        for m, c in zip(('M1', 'M1H', 'M2'), l[0].split('&')[1:]):
            e = g(k + m); chk(c, [e['value'] / s] + ([v / s for v in e['ci']] if e['ci'] and k[:3] != 'cut' else []), (lab, m))
            if 'credit' in k: assert ('textbf' in c) == (e['ci'][0] > 0)
    for p in PROPS:
        for k in ('M1', 'latent_M1', 'M1H', 'latent_M1H', 'M2', 'latent_M2', 'const_velocity', 'nearest_patch', 'copy_last'): assert g(f'R_{p}_{k}')['status'] == 'verified'
    return n, bad


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--append', action='store_true'); a = ap.parse_args()
    D = json.load(open(V)); old = copy.deepcopy(D['entries']); E = {e['key']: e for e in D['entries']}
    rows = []                                                   # printed in 03_intphys.tex, t1, abstract, 06
    keys = [f'seam_acc.{m}.{c}.{u}.{t}' for m in ('M1', 'M1H', 'M2', 'B2_M1runs') for c, u in (('original', 'quad'), ('seamfix', 'quad'), ('original', 'pair'), ('seamfix', 'pair'), ('seamonly', 'pair')) for t in ('strict', 'tiehalf')]
    keys += [f'seam_acc.M2.{c}.quad.{t}' for c, t in (('original_blurmid', 'strict'), ('seamfix_blurmid', 'strict'), ('seamfix_blurmid', 'tiehalf'))]
    keys += [f'seam_diff.{m}.original_minus_seamfix.{u}.strict' for m in ('M1', 'M1H', 'M2') for u in ('quad', 'pair')]
    keys += ['seam_diff.M1.model_minus_copylast_seamfix.quad.strict', 'seam_diff.M1H.model_minus_copylast_seamfix.quad.strict', 'seam_diff.M2.model_minus_copylast_seamfix.quad.strict', 'seam_diff.M2.model_minus_copylast_seamfix.quad.tiehalf']
    changed = []
    for k in keys:
        q = k.split('.'); tie = q[-1] == 'tiehalf'; u = q[-2]; m = q[1]
        if q[0] == 'seam_acc': y = points(m, q[2], u, tie)[0]
        elif q[2].startswith('original'): y = points(m, 'original', u, tie)[0] - points(m, 'seamfix', u, tie)[0]
        else:
            if m == 'M2':                                       # the paper's sentence does not say it: this entry uses copy-last from the M2 run (256 px)
                z = np.load(glob.glob('results/raw/*/results/EXPL_M2_ipdev_seamfix_s1/surprise.npz')[0]); s = z['B2'].astype(float).min(2).mean(1); l = z['label']; sc = z['scene_id']
                d = np.array([s[(sc == t) & (l == 1)].mean() - s[(sc == t) & (l == 0)].mean() for t in sorted(set(sc))]); b = 100 * (np.where(np.abs(d) <= 1e-4, .5, d > 0) if tie else (d > 0) * 1.)
            else: b = points('B2_M1runs', 'seamfix', u, tie)[0]
            y = points(m, 'seamfix', u, tie)[0] - b
        v, c = float(y.mean()), ci(WT @ y); e = E[k]
        ok = abs(v - e['value']) <= .0051 and max(abs(i - j) for i, j in zip(c, e['ci'])) <= 1.5
        rows.append((k, e['value'], e['ci'], v, c, e['status'], ok))
        if ok and e['status'] == 'info-only':
            e['status'] = 'verified'; changed.append(k)
            e['note'] = (e.get('note', '').rstrip() + f' Confirmed on 2026-12-24 by verify/p15_paper_audit.py: recomputed from the raw S and B2 arrays with new code, point value equal, interval {[round(x, 2) for x in c]} with other bootstrap draws.').strip()
    M2own = [points('M2', 'seamfix', 'quad', t)[0] - points('B2_M1runs', 'seamfix', 'quad', t)[0] for t in (False, True)]
    print('M2 minus copy-last at 224 px (table row):', [(round(float(y.mean()), 2), [round(x, 2) for x in ci(WT @ y)]) for y in M2own])
    new = []

    def add(key, val, civ, unit, src, note, expl, st='verified', tol='exact'):
        assert key not in E and key not in {e['key'] for e in new}, key
        new.append(dict(key=key, value=val, ci=civ, unit=unit, sources=src, tolerance=tol, status=st, exploratory=expl, note=note, compared_with='verify/p15_paper_audit.py'))
    for c, w in (('original', 'original'), ('seamfix', 'noise removed')):
        n = points('B2_M1runs', c, 'quad', True)[1]; r = RAW['M1', c]
        z = np.load(glob.glob(f'results/raw/*/results/{r}/surprise.npz')[0]); s = z['B2'].astype(float).min(2).mean(1); sc = z['scene_id']; l = z['label']
        n2 = sum(abs(s[(sc == t) & (l == 1)].mean() - s[(sc == t) & (l == 0)].mean()) <= 1e-4 for t in set(sc))
        add(f'seam_ties.B2_M1runs.{c}.quad', n, None, 'sets of 90', [r], f'EXPLORATORY. Sets of four with |margin| of copy-last-frame <= 1e-4, {w} clips; two codings agree.', True, 'verified' if n == n2 else 'mismatch'); print('quad ties', c, n, n2)
    sets = margins('M1', 'original')[1]
    with Pool(6) as pp: px = pp.map(one_video, sets)
    vid = [o for _, x in px for o in x]; cnt = collections.Counter(o[1] for o in vid); print('possible clips', sum(n for n, _ in px), 'impossible', len(vid), 'joins', cnt)
    lead3, lead25 = ([(o[k] - o[2]) / 15 for o in vid if o[k] >= 0] for k in (3, 4))
    print('lead in s, any pixel > 3 levels: max %.2f, n>=1s %d; at least 25 pixels > 3: max %.2f, n>=1s %d, never %d' % (max(lead3), sum(x >= 1 for x in lead3), max(lead25), sum(x >= 1 for x in lead25), sum(o[4] < 0 for o in vid)))
    S = [DEV]
    for key, val, ref, u in (('intphys_dev_n_clips', sum(n for n, _ in px) + len(vid), 'seam_sanity.n_clips.M1.original', 'clips'), ('intphys_dev_n_sets', len(px), 'expl.splice.quads_ok', 'sets'),
                             ('intphys_dev_n_impossible', len(vid), None, 'clips'), ('intphys_dev_n_one_join', cnt[1], 'expl.splice.n_single', 'clips'), ('intphys_dev_n_two_joins', cnt[2], 'expl.splice.n_double', 'clips')):
        add(key, val, None, u, S, 'Counted from the pixels of the development set: every impossible frame equals a possible partner\'s frame.' + (f' Same as {ref}.' if ref else ' One matched pair per impossible clip, so also the number of pairs.'), False,
            'verified' if ref is None or E[ref]['value'] == val else 'mismatch')
    for k, v, c, v2, c2, u, src, note, fl in physcut():
        name = k[1:] if k[0] == '!' else 'physcut_main_' + k; ex = 'EXPLORATORY' in note
        if c is None:
            ok = v == v2; rows.append((name, v, c, v2, c2, 'new', ok)); add(name, v, None, u, src, note, ex, 'verified' if ok else 'mismatch'); continue
        ok = abs(v - v2) <= max(1e-6 * abs(v), fl); w = c[1] - c[0]; d = max(abs(i - j) for i, j in zip(c, c2)) / w if c2 and w else 0; ok &= d <= .05
        if d > .05: print('interval ends differ by', round(d, 3), 'of the width:', name, c, c2)
        rows.append((name, v, c, v2, c2, 'new', ok))
        for kk, val, cc in ((name, v, c), (name + '_ci', c, None)):
            add(kk, val, cc, u, src, note + ' 95% interval, 10,000 resamples of scenes within property.', ex, 'verified' if ok else 'mismatch', 'relative 1e-6; interval ends 5% of the width')
    n, bad = tables(E); print('table numbers checked', n, 'bad', bad)
    print('changed', len(changed), 'new', len(new), collections.Counter(e['status'] for e in new)); print(*[r for r in rows if not r[-1]], sep='\n')
    fm = lambda x: str(x) if x is None or isinstance(x, bool) else str([float(f'{v:.4g}') for v in x]) if isinstance(x, list) else f'{x:.5g}'
    L = ['# P15: numbers printed in the ICACCP paper, second computation', '', f'{len(changed)} seam_* entries set from info-only to verified; {len(new)} new entries; {n} table numbers compared with VERIFIED.json, {len(bad)} wrong.',
         'Tolerance: seam points equal at two decimals, interval ends 1.5 points; PhysCut points relative 1e-6, interval ends 5% of the width.', '', '| key | stored | interval | second | second interval | status before | agrees |', '|---|---|---|---|---|---|---|']
    L += [f'| {k} | {fm(v)} | {fm(c)} | {fm(v2)} | {fm(c2)} | {s} | {ok} |' for k, v, c, v2, c2, s, ok in rows]; open('verify/p15_paper_audit.md', 'w').write('\n'.join(L) + '\n')
    if a.append:
        assert not any(e['key'].startswith('intphys_dev_') for e in old)
        D['entries'] += new; D['generated'] = datetime.date.today().isoformat(); D['generator'] += ' + verify/p15_paper_audit.py (P15: ICACCP paper audit; status and note of printed seam_* entries, new control entries)'
        json.dump(D, open(V + '.tmp', 'w'), indent=1, allow_nan=False); os.replace(V + '.tmp', V)
        N = json.load(open(V))['entries']; diff = [(o['key'], [f for f in {**o, **q} if o.get(f) != q.get(f)]) for o, q in zip(old, N) if o != q]
        assert sorted(k for k, _ in diff) == sorted(changed) and all(set(f) == {'status', 'note'} for _, f in diff) and len(N) == len(old) + len(new)
        print('written', len(old), '->', len(N), '; old entries changed only in status and note:', len(diff))


if __name__ == '__main__': main()
