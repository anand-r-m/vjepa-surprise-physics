"""P14: PhysCut main-set entries for results/VERIFIED.json.

Values: verify/p13_physcut_main.json (independent analysis). Second check: everything is recomputed here from the raw
npz files with fresh code (p13 is not imported; other bootstrap draws). Writes verify/p14_physcut_verified.md; with
--append also appends the entries to results/VERIFIED.json and checks that all earlier entries are unchanged.

    .venv/bin/python verify/p14_physcut_make_verified.py [--ideal-cache FILE] [--append]
"""
import argparse, collections, copy, datetime, glob, hashlib, json, math, os, re, sys
from multiprocessing import Pool
import cv2
import numpy as np

NB = 10_000
PROPS, POOL = ('solidity', 'support', 'permanence'), ('solidity', 'support')
MODELS = ('M1', 'M1H', 'M2')
CTL = {'nearest_patch': 'nearest_patch', 'const_velocity': 'const_velocity', 'latent_copy': None}
D = 'data/physcut/main'
P13 = 'verify/p13_physcut_main.json'
REL, CIW = 1e-6, 0.05            # point values: relative; interval ends: share of the interval width (fixed before running)
NSEED = 40

ap = argparse.ArgumentParser(); ap.add_argument('--append', action='store_true'); ap.add_argument('--ideal-cache')
args = ap.parse_args() if __name__ == '__main__' else None


# ---------------------------------------------------------------- raw loading
def read(files, key, hashes=None):
    out = {}
    for f in files:
        z = np.load(f); arr = z[key].astype(np.float64)
        for i, h, a in zip(z['video_ids'], z['video_hash'], arr):
            assert str(i) not in out, i
            if hashes is not None: assert hashes[str(i)] == str(h), ('hash', i)
            out[str(i)] = a
    return out


def runs(m): return sorted(glob.glob(f'results/raw/physcut_main_*/results/MAIN_{m}_physcut_s1_h?'))


# ---------------------------------------------------------------- ideal pixel predictor, from the clips
def small(cid):
    f = np.load(f'{D}/{cid}.npz')['frames'][0:95:2]
    return np.stack([cv2.resize(x, (224, 224), interpolation=cv2.INTER_LINEAR) for x in f]).astype(np.float32) / 255


def ideal_scene(job):
    """R of the ideal predictor: P = outcome difference where the context has shown the A/B difference and not yet the
    outcome; H = shift change where the context ends before the join; mean over 17 windows x 5 context lengths."""
    stem, t = job
    c = {k: small(f'{stem}_{k}') for k in ('A1_cam1', 'A2_cam1', 'B1_cam1', 'B2_cam1', 'A1_shift', 'B2_shift')}
    d = lambda a, b: np.abs(c[a] - c[b]).mean((1, 2, 3), dtype=np.float64)
    pre = np.arange(48) * 2 < t
    res = []
    for ctx, o in ((d('A1_cam1', 'B1_cam1'), d('A1_cam1', 'A2_cam1')), (d('A2_cam1', 'B2_cam1'), d('B1_cam1', 'B2_cam1'))):
        assert ctx[~pre].max() == 0 and o[pre].max() == 0
        p = h = 0.
        ch = (d('A1_shift', 'A1_cam1') + d('B2_shift', 'B2_cam1')) / 2
        for w in range(17):
            for C in (2, 4, 6, 8, 10):
                a, b, e = 2 * w, 2 * w + C, 2 * w + 16
                if ctx[a:b].any() and not o[a:b].any(): p += o[b:e].mean() / 85
                if pre[b - 1]: h += ch[b:e].mean() / 85
        res.append(p / h)
    return stem, float(np.mean(res))


# ---------------------------------------------------------------- main
def main():
    J = json.load(open(P13)); H, RES = J['hypotheses'], J['results']; PRI = RES['primary']; PS = J['per_scene_primary']
    man = json.load(open(f'{D}/manifest.json')); pk = json.load(open('kaggle/datasets/physcut-main/manifest.json'))
    sha = hashlib.sha256(open(f'{D}/manifest.json', 'rb').read()).hexdigest()
    assert sha == pk['source_manifest_sha256'] == J['inputs']['manifest_sha256']
    fh = {f"{s['property']}_{s['seed']}_{n}": c['frame_hash'] for s in pk['scenes'] for n, c in s['clips'].items()}
    clips = {k for s in man['scenes'] for k in s['clips']}; assert clips == set(fh)
    SC = {p: sorted((s for s in man['scenes'] if s['property'] == p), key=lambda s: s['seed']) for p in PROPS}
    n = {p: len(SC[p]) for p in PROPS}

    X, bad = {}, {}
    for m in MODELS + ('M0r',):
        f = [d + '/surprise.npz' for d in runs(m)]; assert len(f) == 2
        X[m] = read(f, 'S', fh)
        want = clips if m != 'M0r' else {c for c in clips if c.endswith(('_cam1', '_cam2'))}
        bad[m] = len(want ^ set(X[m])) + int(sum((~np.isfinite(a)).sum() for a in X[m].values()))
        if m in MODELS:
            X['latent_' + m] = read([d + '/latent_copy.npz' for d in runs(m)], 'S', fh)
            assert set(X['latent_' + m]) == {c for c in clips if c.endswith(('_cam1', '_shift'))}
            assert all(np.isfinite(a).all() for a in X['latent_' + m].values())
    X['copy_last'] = read([d + '/surprise.npz' for d in runs('M1')], 'B2', fh)
    X['copy_last_M2'] = read([d + '/surprise.npz' for d in runs('M2')], 'B2', fh)
    X['nearest_patch'] = read([f'{D}/cpu_controls.npz'], 'NN', fh); X['const_velocity'] = read([f'{D}/cpu_controls.npz'], 'CV', fh)
    for k in ('nearest_patch', 'const_velocity', 'copy_last'):
        assert set(X[k]) == clips and all(np.isfinite(a).all() for a in X[k].values())

    # join windows, read off the scores: before the join S(cut) = S(cam1), after it S(cut) = S(cam2)
    join, odd, jn, js = {}, 0, 0, 0
    for p in PROPS:
        for s in SC[p]:
            t = s['t_star']; stem = f"{p}_{s['seed']}"
            j = [w for w in range(17) if 4 * w < t <= 4 * w + 30]; join[stem] = j
            for c in ('A1', 'B2'):
                a, b, k = (X['copy_last'][f'{stem}_{c}_{v}'] for v in ('cam1', 'cam2', 'cut'))
                for w in range(17):
                    same = np.allclose(k[w], a[w] if 4 * w + 30 < t else b[w], rtol=1e-5, atol=1e-9)
                    odd += w not in j and not same
                    jn += w in j; js += w in j and same != (4 * w + 2 >= t)      # only the first sampled frame before the join: copy-last cannot see it
    assert odd == 0 and js == 0, (odd, js, jn)      # no window outside the set differs, and inside it only those copy-last cannot see are equal

    # per-scene effects
    red = {'primary': lambda a, w: a.mean(), 'minC': lambda a, w: a.min(-1).mean(), 'windows': lambda a, w: a[w].mean()}

    def eff(x, score='primary'):
        out = collections.defaultdict(dict)
        for p in PROPS:
            rows = collections.defaultdict(list)
            for s in SC[p]:
                stem = f"{p}_{s['seed']}"
                iw = sorted(set.intersection(*({w for w, _ in s['checks']['informative'][v]} for v in ('cam1', 'cam2', 'cut'))))
                S = {}
                for c in ('A1', 'A2', 'B1', 'B2'):
                    for v in ('cam1', 'cam2', 'cut', 'shift', 'noscreen'):
                        if f'{stem}_{c}_{v}' in x: S[c, v] = red[score](x[f'{stem}_{c}_{v}'], iw)
                for v, k in (('cam1', 'P_cam1'), ('cam2', 'P_cam2'), ('cut', 'P1'), ('noscreen', 'P_noscreen')):
                    if ('A2', v) in S: rows[k].append(.5 * (S['A2', v] - S['A1', v] + S['B1', v] - S['B2', v]))
                if ('A1', 'shift') in S: rows['H'].append(.5 * (S['A1', 'shift'] - S['A1', 'cam1'] + S['B2', 'shift'] - S['B2', 'cam1']))
                if ('A1', 'cut') in S:
                    jw = join[stem]
                    rows['K'].append(np.mean([x[f'{stem}_{c}_cut'][jw].mean() - .5 * x[f'{stem}_{c}_cam1'][jw].mean() - .5 * x[f'{stem}_{c}_cam2'][jw].mean() for c in ('A1', 'B2')]))
                    rows['Kall'].append(np.mean([S[c, 'cut'] - .5 * S[c, 'cam1'] - .5 * S[c, 'cam2'] for c in ('A1', 'B2')]))
                    rows['cut_above'].append(.5 * (float(S['A1', 'cut'] > S['B1', 'cam1']) + float(S['B2', 'cut'] > S['A2', 'cam1'])))
            for k, v in rows.items(): out[k][p] = np.array(v)
            if 'P_cam2' in rows: out['P0'][p] = (out['P_cam1'][p] + out['P_cam2'][p]) / 2
        return out

    E = {k: eff(v) for k, v in X.items()}
    E2 = {(m, sc): eff(X[m], sc) for m in MODELS for sc in ('minC', 'windows')}

    # bootstrap: multinomial counts per property, shared by all quantities
    def draws(seed, sizes):
        r = np.random.default_rng(seed); return {p: r.multinomial(k, np.full(k, 1 / k), size=NB).astype(float) for p, k in sizes.items()}
    W = draws(0, n); WS = draws(0, {p: 30 for p in PROPS})
    bm = lambda x, p, w=None: (w or W)[p] @ x / len(x)

    def q(b): return [float(v) for v in np.percentile(b, [2.5, 97.5])]

    def mean(e, p, w=None):
        """(estimate, bootstrap) of the mean effect in a property or pooled."""
        if p == 'pooled':
            a = [mean(e, k, w) for k in POOL]; return (a[0][0] + a[1][0]) / 2, (a[0][1] + a[1][1]) / 2
        w = w or (WS if len(e[p]) == 30 else W)
        return float(e[p].mean()), bm(e[p], p, w)

    def ratioR(e, p):
        if p == 'pooled':
            a = [ratioR(e, k) for k in POOL]; return (a[0][0] + a[1][0]) / 2, (a[0][1] + a[1][1]) / 2
        a, b = mean(e['P_cam1'], p), mean(e['H'], p)
        assert q(b[1])[0] > 0, 'R fallback needed'
        return a[0] / b[0], a[1] / b[1]

    def snr(e):
        est = b = 0
        for p in POOL:
            x, k = e[p], len(e[p]); mu = bm(x, p); var = (bm(x * x, p) - mu ** 2) * k / (k - 1)
            est += x.mean() / x.std(ddof=1) / 2; b = b + mu / np.sqrt(var) / 2
        return float(est), b

    share = lambda x: np.where(np.abs(x) <= 1e-6, .5, (x > 0) * 1.)

    def acc(e, p): return mean({k: share(v) for k, v in e.items()}, p)
    pv = lambda b: float(min(1, 2 * min((1 + (b <= 0).sum()) / (NB + 1), (1 + (b >= 0).sum()) / (NB + 1))))

    OUT, ROWS = [], []

    def close(a, b, floor):
        return abs(a - b) <= max(REL * max(abs(a), abs(b)), floor)

    def add(key, value, mine, ci=None, mine_ci=None, unit='score units', note='', src=(), expl=False, floor=1e-15, ci_entry=True, st=None, tol=None, own_ci=False, boot=None):
        """value: p13 (or file); mine: recomputed here."""
        key = 'physcut_main_' + key if not key.startswith('physcut_') else key
        if isinstance(value, (bool, str)) or (isinstance(value, int) and isinstance(mine, int)): ok, t = value == mine and type(value) is type(mine), 'exact'
        else: ok, t = close(value, mine, floor), f'relative {REL:g} (absolute floor {floor:g})'
        dci = None
        if ci is not None and mine_ci is not None:
            w = ci[1] - ci[0]; dci = max(abs(a - b) for a, b in zip(ci, mine_ci)) / w if w > 0 else float(ci != mine_ci)
            t += f'; interval ends within {CIW:.0%} of the interval width (other bootstrap draws)'
            if ok and dci > CIW and boot:         # heavy-tailed ratio: is the difference resampling noise?
                ends = []
                for sd in range(100, 100 + NSEED): W.update(draws(sd, n)); ends.append(q(boot()))
                W.update(draws(0, n)); lo, hi = np.min(ends, 0), np.max(ends, 0)
                ok = all(l <= c <= h for l, c, h in zip(lo, ci, hi)); SEEDS[key] = (lo.tolist(), hi.tolist(), ci, mine_ci, ok)
                t += f'; exceeded here ({dci:.0%}), so each end must lie within its range over {NSEED} other bootstrap seeds'
                note += f' UNSTABLE INTERVAL (denominator close to zero in some resamples): over {NSEED} other seeds the lower end is {lo[0]:.4g} to {hi[0]:.4g}, the upper end {lo[1]:.4g} to {hi[1]:.4g}. Print few digits.'
                if not ok: note += ' MISMATCH IS IN THE INTERVAL ONLY: the point value agrees, but the stored interval has an end outside that range.'
            else: ok = ok and dci <= CIW
        if own_ci: note += ' Interval computed by p14 only (10,000 scene resamples, seed 0).'
        s = st or ('verified' if ok else 'mismatch')
        ROWS.append((key, value, mine, ci, mine_ci, dci, s))
        base = dict(unit=unit, sources=[P13] * (not key.startswith(('physcut_main_rejected', 'physcut_main_ideal', 'physcut_pilot'))) + list(src), tolerance=tol or t, status=s, exploratory=expl)
        OUT.append(dict(key=key, value=value, ci=ci, **base, note=note.strip()))
        if ci is not None and ci_entry:
            OUT.append(dict(key=key + '_ci', value=ci, ci=None, **base, note=('95% interval of ' + key + '. ' + note).strip()))
    rid = lambda m: [os.path.basename(d) for d in runs(m)]
    CPU = [f'{D}/cpu_controls.npz']
    srcof = lambda k: CPU if k in ('nearest_patch', 'const_velocity') else rid('M1') if k == 'copy_last' else [r + '/latent_copy.npz' for r in rid(k[7:])] if k.startswith('latent') else rid(k)
    RAW = 'Raw unscaled value; the table column has no scale factor today, so divide by the scale if one is added to the header. '
    BT = '95% percentile interval, 10,000 resamples of scenes within property, seed 0. '
    pool = lambda p: 'Mean of solidity and support, equal weight. ' if p == 'pooled' else 'Object persistence, not part of the primary pool. ' if p == 'permanence' else ''

    def eff_entry(key, name, k, p, note, score='primary', scale='', **kw):
        r = RES[score][name][k][p]; e = (E[name] if score == 'primary' else E2[name, score])[k]
        est, b = mean(e, p); add(key, r['est'], est, r['ci'], q(b), src=srcof(name), note=note + pool(p) + BT + RAW + scale, **kw)

    ALLP = PROPS + ('pooled',)
    for m in MODELS:
        for p in ALLP:
            eff_entry(f'P0_{p}_{m}', m, 'P0', p, 'Physics effect P0 = mean of P(cam1) and P(cam2), primary score. ', scale='Suggested scale 1e-5.')
            eff_entry(f'P1_{p}_{m}', m, 'P1', p, 'Physics effect in the cut version, primary score. ', scale='Suggested scale 1e-5.')
            eff_entry(f'H_{p}_{m}', m, 'H', p, 'Harmless-change effect (shift minus cam1, A1 and B2). ', scale='Suggested scale 1e-3.')
            r = PRI[m]['P0'][p]; a, b = acc(E[m]['P0'], p)
            add(f'acc_{p}_{m}', 100 * r['acc4'], 100 * a, q(100 * b), unit='%', src=srcof(m), ci_entry=False, own_ci=True, note='Share of scenes with P0 > 0, |P| <= 1e-6 counts 0.5. Descriptive. ' + pool(p))
        eff_entry(f'noscreen_P_{m}', m, 'P_noscreen', 'pooled', 'Physics effect without the screen, camera 1, first 30 scenes per property. ', scale='Suggested scale 1e-3.')
        eff_entry(f'P0_minC_{m}', m, 'P0', 'pooled', 'P0 under secondary score (a), minimum over C. ', score='minC', scale='Suggested scale 1e-5.')
        eff_entry(f'P0_inform_{m}', m, 'P0', 'pooled', 'P0 under secondary score (b), mean over C on the informative windows. ', score='windows', scale='Suggested scale 1e-5.')
        eff_entry(f'K_{m}', m, 'K', 'pooled', 'Cut effect on possible clips, averaged over the windows that contain the join only. ', scale='Suggested scale 1e-2.')
        r = PRI[m]['cut_above']['pooled']; a, b = mean(E[m]['cut_above'], 'pooled')
        add(f'cut_above_violation_{m}', 100 * r['est'], 100 * a, [100 * v for v in r['ci']], q(100 * b), unit='%', src=srcof(m), ci_entry=False,
            note='Share of comparisons in which a possible clip with a cut scores strictly above the impossible cam1 clip with the same outcome, two per scene. Mean of solidity and support. Descriptive. ')
    for p in ALLP:
        eff_entry(f'P0_{p}_M0r', 'M0r', 'P0', p, 'P0 of the random-weight ViT-L. Largest |P0| in a scene of the three properties: ' + f'{max(np.abs(E["M0r"]["P0"][k]).max() for k in PROPS):.2g}. ')

    # R
    for name, tag in [(m, m) for m in MODELS] + [('nearest_patch',) * 2, ('const_velocity',) * 2, ('copy_last',) * 2] + [('latent_' + m,) * 2 for m in MODELS]:
        for p in ALLP:
            r = PRI[name]['R'][p]; assert r['measure'] == 'R'; est, b = ratioR(E[name], p)
            add(f'R_{p}_{tag}', r['est'], est, r['ci'], q(b), unit='ratio', src=srcof(name), floor=1e-10, boot=lambda: ratioR(E[name], p)[1],
                note='R = mean P(cam1) / mean H; 0 = pixel copy, 1 = ideal pixel predictor. ' + ('Mean of the solidity and support ratios. ' if p == 'pooled' else pool(p))
                + BT + ('From the B2 score in the M1 run; zero up to float error. ' if name == 'copy_last' else '') + 'Unscaled ratio.')

    # credit rule
    pmine = {}
    for m in MODELS:
        low, passes = {}, {}
        for ctl in ('const_velocity', 'nearest_patch', 'latent_copy'):
            cn = 'latent_' + m if ctl == 'latent_copy' else ctl
            for p in POOL:
                r = H[m]['credit'][ctl][p]; assert r['measure'] == 'R'
                a, b = ratioR(E[m], p), ratioR(E[cn], p); ci = q(a[1] - b[1]); low[ctl, p] = ci[0]; passes[ctl, p] = ci[0] > 0
                s = srcof(m) + srcof(cn)
                add(f'credit_diff_{p}_{ctl}_{m}', r['difference']['est'], a[0] - b[0], r['difference']['ci'], ci, unit='ratio (difference in R)', src=s, boot=lambda: ratioR(E[m], p)[1] - ratioR(E[cn], p)[1],
                    note=f'R of {m} ({r["model"]:.4g}) minus R of {ctl} ({r["control"]:.4g}), same resampled scenes. ' + BT)
                add(f'credit_pass_{p}_{ctl}_{m}', r['passes'], bool(ci[0] > 0), unit='bool', src=s, note='True if the 95% interval of the difference in R lies above 0.')
        cr = {(c, p): H[m]['credit'][c][p]['difference']['ci'] for c in H[m]['credit'] for p in POOL}
        k = min(cr, key=lambda x: cr[x][0]); k2 = min(low, key=low.get); w = cr[k][1] - cr[k][0]
        sd = SEEDS.get(f'physcut_main_credit_diff_{k[1]}_{k[0]}_{m}'); okl = sd[4] if sd else abs(cr[k][0] - low[k2]) <= CIW * w
        add(f'credit_min_lower_{m}', cr[k][0], low[k2], unit='ratio (difference in R)', src=srcof(m) + srcof('latent_' + m) + CPU, floor=CIW * w,
            st='verified' if k == k2 and okl else 'mismatch', tol=f'within its range over {NSEED} other bootstrap seeds' if sd else 'within 5% of that interval\'s width (other bootstrap draws)',
            note=f'Smallest lower end of the 95% interval over the six credit comparisons; it is {k[0]} in {k[1]}. The rule needs this above 0. Unscaled.' + (f' UNSTABLE: over {NSEED} other seeds this end is {sd[0][0]:.4g} to {sd[1][0]:.4g}; print few digits.' if sd else ''))
        add(f'credit_pass_all_{m}', H[m]['credit_passes'], all(passes.values()), unit='bool', src=srcof(m) + srcof('latent_' + m) + CPU,
            note='Credit rule of H1. Fails in: ' + (', '.join(f'{c} ({p})' for (c, p), v in passes.items() if not v) or 'none') + '.')
        d2 = {p: E[m]['H'][p] - E[m]['P_cam1'][p] for p in POOL}; d3 = {p: E[m]['P0'][p] - E[m]['P1'][p] for p in POOL}
        h1, h2, h3 = mean(E[m]['P0'], 'pooled'), mean(d2, 'pooled'), mean(d3, 'pooled')
        pmine[m] = dict(H1=pv(h1[1]), H2=pv(h2[1]), H3=pv(h3[1]), pos1=h1[0] > 0, credit=all(passes.values()))
        r = H[m]['H2_H_minus_Pcam1']; add(f'H2_diff_{m}', r['est'], h2[0], r['ci'], q(h2[1]), src=srcof(m), note='Pooled mean H minus P(cam1). Not interpreted, H1 fails. ' + BT + RAW + 'Suggested scale 1e-3.')
        r = H[m]['H3_P0_minus_P1']; add(f'H3_diff_{m}', r['est'], h3[0], r['ci'], q(h3[1]), src=srcof(m), note='Pooled P0 minus P1. Not a test: H1 fails, so H3 is not testable. ' + BT + RAW + 'Suggested scale 1e-5.')
        a, b = snr(E[m]['P0']), snr(E['M0r']['P0']); r = J['stop_checks']['trained_vs_random'][m]['difference']
        add(f'training_diff_{m}', r['est'], a[0] - b[0], r['ci'], q(a[1] - b[1]), unit='SD units', src=srcof(m) + srcof('M0r'), note='P0/SD (ddof 1, within property, mean of solidity and support), trained minus random-weight ViT-L. ' + BT + 'Unscaled.')
        r = PRI[m]['P_noscreen']['pooled']; g = q(mean(E[m]['P_noscreen'], 'pooled')[1])[0] > 0
        add(f'noscreen_gate_{m}', H[m]['no_screen_gate_passes'], bool(g), unit='bool', src=srcof(m), note='True if the 95% interval of the pooled effect without the screen lies above 0. A pixel copy passes it too.')
        a, b = acc(E[m]['P_noscreen'], 'pooled'); add(f'noscreen_acc_{m}', 100 * r['acc4'], 100 * a, q(100 * b), unit='%', src=srcof(m), ci_entry=False, own_ci=True, note='4-clip accuracy without the screen, camera 1, 30 scenes each in solidity and support. Descriptive.')

    # Holm over nine; untested H3 counts as p = 1
    def holm(ps):
        o = sorted(ps, key=ps.get); r, adj = 0, {}
        for i, k in enumerate(o): r = max(r, min(1, (len(o) - i) * ps[k])); adj[k] = float(r)
        return adj
    raw = {(h, m): pmine[m][h] for h in ('H1', 'H2', 'H3') for m in MODELS}
    adj = holm(raw); ok1 = {m: bool(adj['H1', m] < .05 and pmine[m]['pos1'] and pmine[m]['credit']) for m in MODELS}
    adj = holm({k: 1. if k[0] == 'H3' and not ok1[k[1]] else v for k, v in raw.items()})
    pn = 'Holm over 9 tests, an untested H3 counted as p = 1 (field p_holm_untested_H3_as_1). Smallest possible raw p is 2/10001. '
    for m in MODELS:
        for h, x in (('H1', 'P0 > 0. '), ('H2', 'H > P(cam1); not interpreted, H1 fails. '), ('H3', 'Not testable because H1 fails; the value 1 is a convention, not a test result. ')):
            add(f'{h}_pholm_{m}', H[m]['p_holm_untested_H3_as_1'][h], adj[h, m], unit='p', src=srcof(m), note=x + pn)
        add(f'H1_supported_{m}', H[m]['H1'], ok1[m], unit='bool', src=srcof(m), note='Needs P0 > 0 (Holm) and all six credit comparisons. P0 > 0 holds, the credit rule does not.')
        for h, t in (('H2', 'not interpreted (H1 false)'), ('H3', 'not testable (H1 false)')):
            mine = t if not ok1[m] else 'needs a verdict'
            add(f'{h}_status_{m}', H[m][h], mine, unit='text', src=srcof(m), note='Gated on H1 by the frozen plan.')

    # accuracy, controls and cam1 only
    for p in ALLP:
        for name in ('nearest_patch', 'const_velocity'):
            a, b = acc(E[name]['P0'], p); add(f'acc_{p}_{name}', 100 * PRI[name]['P0'][p]['acc4'], 100 * a, q(100 * b), unit='%', src=CPU, ci_entry=False, own_ci=True, note='Share of scenes with P0 > 0, ties 0.5. Descriptive. ' + pool(p))
        for name in MODELS + tuple('latent_' + m for m in MODELS) + ('nearest_patch', 'const_velocity'):
            a, b = acc(E[name]['P_cam1'], p); add(f'acccam1_{p}_{name}', 100 * PRI[name]['P_cam1'][p]['acc4'], 100 * a, q(100 * b), unit='%', src=srcof(name), ci_entry=False, own_ci=True, expl=True,
                note='Post-hoc comparison. Share of scenes with P(cam1) > 0, ties 0.5; same cam1 clips for models and latent copy, which exists only on cam1 and shift. ' + pool(p))

    # ratios (exploratory)
    T = {}
    for m in MODELS:
        def fromp13(k, first=False): return {p: np.array(PS[m][k][p])[:30 if first else None] for p in POOL}
        first = lambda e: {p: e[p][:30] for p in POOL}
        V2 = draws(1, n); VS2 = draws(1, {p: 30 for p in PROPS})
        for name, num, den, nm2, dn2, w, w2, txt in (
            ('noscreen_to_hidden', E[m]['P_noscreen'], first(E[m]['P0']), fromp13('P_noscreen'), fromp13('P0', True), WS, VS2, 'P without the screen (camera 1) / P0 (mean of both cameras), same 30 scenes per property. '),
            ('cut_to_hidden', E[m]['K'], E[m]['P0'], fromp13('K'), fromp13('P0'), W, V2, 'K / P0, all scenes. K averages only the windows with the join, P0 all 17 windows. '),
            ('harmless_to_hidden', E[m]['H'], E[m]['P_cam1'], fromp13('H'), fromp13('P_cam1'), W, V2, 'H / P(cam1), all scenes. ')):
            (a, ab), (b, bb) = mean(num, 'pooled', w), mean(den, 'pooled', w); (c, cb), (d, db) = mean(nm2, 'pooled', w2), mean(dn2, 'pooled', w2)
            dci = q(bb); ok = dci[0] > 0; ci = q(ab / bb)
            extra = ''
            if name == 'cut_to_hidden': k = mean(E[m]['Kall'], 'pooled'); extra = f'With the cut effect also averaged over all 17 windows the ratio is {k[0] / b:.4g} {[float(f"{v:.4g}") for v in q(k[1] / bb)]}. '
            if name == 'noscreen_to_hidden': k = mean(first(E[m]['P_cam1']), 'pooled', w); kc = q(k[1]); extra = f'With P(cam1) as denominator (same camera) it is {a / k[0]:.4g}' + (f' {[float(f"{v:.4g}") for v in q(ab / k[1])]}. ' if kc[0] > 0 else ', not reportable: that denominator interval includes 0. ')
            T[name, m] = (a / b, ci, dci, ok)
            add(f'ratio_{name}_{m}', a / b, c / d, ci, q(cb / db), unit='ratio', src=srcof(m), expl=True,
                boot=(lambda: mean(num, 'pooled')[1] / mean(den, 'pooled')[1]) if w is W else None,
                note='EXPLORATORY, descriptive, not in the plan. Ratio of pooled means (solidity and support, equal weight), primary score. ' + txt + extra
                + f'Denominator {b:.4g}, 95% interval [{dci[0]:.4g}, {dci[1]:.4g}]: ' + ('above zero, reportable. ' if ok else 'NOT clearly above zero, DO NOT REPORT this ratio. ')
                + '10,000 scene resamples within property, seed 0. Second check from the per-scene values in p13, seed 1.')

    # checks and counts
    cp = max(float(np.abs(E[k][v][p]).max()) for k in ('copy_last', 'copy_last_M2') for v in ('P_cam1', 'P_cam2', 'P1') for p in PROPS)
    add('copylast_max_abs_P', max(v for d in J['stop_checks']['copy_last_max_abs_P'].values() for v in d.values()), cp, src=rid('M1') + rid('M2'),
        note='Largest |P| of copy-last-frame over all 250 scenes, cam1, cam2 and cut, in the M1 and M2 runs. Limit 1e-6. Unscaled.')
    add('n_missing_or_nan', len(J['stop_checks']['nan']), sum(bad.values()), unit='values', src=sum((rid(m) for m in MODELS + ('M0r',)), []), note='Missing or unexpected clips plus non-finite scores over all eight runs. Frame hashes equal the manifest for every clip.')
    add('n_clips', J['stop_checks']['clips_checked']['M1'], len(X['M1']), unit='clips', src=rid('M1') + rid('M1H') + rid('M2'), note='Clips per full model run (M1, M1H, M2). Random weights ran on the 2000 cam1 and cam2 clips.')
    assert len(X['M1']) == len(X['M1H']) == len(X['M2']) == len(clips)
    add('n_runs', len(J['inputs']['runs']), len(glob.glob('results/raw/physcut_main_*/results/MAIN_*/surprise.npz')), unit='runs', src=[os.path.basename(r) for r in J['inputs']['runs']], note='Four models, two halves each.')
    MS = [f'{D}/manifest.json']
    for p in PROPS: add(f'n_scenes_{p}', J['n_scenes'][p], n[p], unit='scenes', src=MS)
    ns = {p: sum(f"{p}_{s['seed']}_A1_noscreen" in X['M1'] for s in SC[p]) for p in PROPS}; assert len(set(ns.values())) == 1
    add('scenes_noscreen_per_property', PRI['M1']['P_noscreen']['solidity']['n'], ns['solidity'], unit='scenes', src=MS, note='First 30 scenes by seed.')
    log = open('data/physcut/main_render.log').read() if os.path.exists('data/physcut/main_render.log') else ''
    for p in PROPS:
        rj = [r for r in man['rejected'] if r['property'] == p]; seeds = sorted([r['seed'] for r in rj] + [s['seed'] for s in SC[p]])
        gap = sorted(set(range(max(s['seed'] for s in SC[p]) + 1)) - {s['seed'] for s in SC[p]})
        late = [r for r in rj if r['seed'] > SC[p][-1]['seed']]
        nt = 'Field "rejected" of the manifest; second check: seeds from 0 to the last accepted seed that were not accepted. ' + (f'{len(late)} rejected after the last accepted seed.' if late else '')
        add(f'rejected_{p}', len(rj), len(gap) + len(late), unit='scenes', src=MS, note=nt); assert len(set(seeds)) == len(seeds)
        for rs, c in sorted(collections.Counter(r['reason'] for r in rj).items()):
            lg = len({x for x in re.findall(rf'{p}\D+(\d+)\b[^\n]*{rs}', log)})
            LOGC[p, rs] = (c, lg)
            add(f'rejected_{p}_reason_{re.sub("[^a-z0-9]+", "_", rs.lower())}', c, sum(r['reason'] == rs for r in rj), unit='scenes', src=MS, note=f'Reason in the manifest: {rs}. Count of the generator\'s own record.' + (' Render log gives the same count.' if lg == c else ''))

    # ideal predictor, recomputed from the clips
    ia = {f"{p}_{s['seed']}": s['checks']['ideal']['R'] for p in PROPS for s in SC[p]}
    if args.ideal_cache and os.path.exists(args.ideal_cache): ib = json.load(open(args.ideal_cache))
    else:
        with Pool(6) as pp: ib = dict(pp.map(ideal_scene, [(f"{p}_{s['seed']}", s['t_star']) for p in PROPS for s in SC[p]], chunksize=4))
        if args.ideal_cache: json.dump(ib, open(args.ideal_cache, 'w'))
    dev = max(abs(ia[k] - ib[k]) for k in ia); print('ideal R: largest per-scene difference', dev)
    for nme, f in (('min', min), ('max', max)):
        k = f(ia, key=ia.get)
        ok = abs(ia[k] - f(ib.values())) < 1e-4
        add(f'ideal_R_{nme}', ia[k], f(ib.values()), unit='ratio', src=MS, st='verified' if ok else 'mismatch', tol='absolute 1e-4', note=f'{nme}imum over all 250 scenes of checks.ideal.R in the manifest ({k}); recomputed by p14 from the stored clips at 224 px, largest per-scene difference {dev:.1g}.')

    # pilot, constant velocity
    pm = json.load(open('data/physcut/pilot/manifest.json')); pj = json.load(open('verify/p13_physcut_pilot.json'))
    psha = hashlib.sha256(open('data/physcut/pilot/manifest.json', 'rb').read()).hexdigest()
    assert psha == pj['inputs']['manifest_sha256'] == json.load(open('kaggle/datasets/physcut-pilot/manifest.json'))['source_manifest_sha256']
    cv = read(['data/physcut/pilot/cpu_controls.npz'], 'CV'); P = []
    for s in pm['scenes']:
        if s['property'] == 'solidity':
            g = lambda c, v: cv[f"solidity_{s['seed']}_{c}_{v}"].mean()
            P.append([(g('A2', v) + g('B1', v) - g('A1', v) - g('B2', v)) / 2 for v in ('cam1', 'cam2')])
    P = np.array(P); a0 = share(P.mean(1)); assert len(a0) == 10
    pr = pj['results']['primary']['const_velocity']['P0']['solidity']
    add('physcut_pilot_constvel_solidity_correct_of_10', int(round(10 * pr['acc4'])), int(a0.sum()), unit='scenes of 10', src=['data/physcut/pilot/cpu_controls.npz', 'verify/p13_physcut_pilot.json'],
        note=f'Pilot scenes with P0 > 0 for constant velocity, solidity, 10 scenes, pilot that was scored (manifest {psha[:12]}). On cam1 alone {share(P[:, 0]).sum():g} of 10, on cam2 alone {share(P[:, 1]).sum():g} of 10 (a tie counts 0.5).')

    # ---------------- output
    for e in OUT: e['compared_with'] = 'verify/p14_physcut_make_verified.py (recomputed from raw files)'
    keys = [e['key'] for e in OUT]; assert len(keys) == len(set(keys)), [k for k, c in collections.Counter(keys).items() if c > 1]
    json.dumps(OUT, allow_nan=False)
    need = set()
    for f in glob.glob('paper_icaccp/**/*.tex', recursive=True): need |= set(re.findall(r'\\need\{(physcut_[^}]*)\}', open(f).read()))
    missing = sorted(need - set(keys))
    cnt = collections.Counter(e['status'] for e in OUT); mm = [r for r in ROWS if r[6] != 'verified']
    fm = lambda v: 'none' if v is None else '[' + ', '.join(f'{x:.5g}' for x in v) + ']' if isinstance(v, list) else f'{v:.6g}' if isinstance(v, float) else str(v)
    L = ['# P14: PhysCut main set, values for VERIFIED.json', '', f'Entries: {len(OUT)}, {dict(cnt)}. Paper keys without an entry: {missing or "none"}.', '',
         'Value: `verify/p13_physcut_main.json`. Second: recomputed from raw files with other code and other bootstrap draws.',
         f'Tolerance: points relative {REL:g}, interval ends {CIW:.0%} of the interval width. End diff is the largest end difference as a share of the width.',
         f'The 5% rule was set before the first run and failed for {len(SEEDS)} heavy-tailed ratio intervals. After that, a second rule was added for these only: each end must lie inside its range over {NSEED} other seeds.', '',
         *[f'- `{k}`: used {fm(v[2])}, second {fm(v[3])}; lower end over seeds {v[0][0]:.4g} to {v[1][0]:.4g}, upper {v[0][1]:.4g} to {v[1][1]:.4g}; inside: {v[4]}' for k, v in SEEDS.items()], '',
         '| key | value | second | interval | second interval | end diff | status |', '|---|---|---|---|---|---|---|']
    L += [f'| {k} | {fm(v)} | {fm(b)} | {fm(c)} | {fm(d)} | {"" if e is None else f"{e:.3f}"} | {s} |' for k, v, b, c, d, e, s in ROWS]
    open('verify/p14_physcut_verified.md', 'w').write('\n'.join(L) + '\n')
    print(len(OUT), dict(cnt), '\npaper keys missing:', missing, '\nmismatch:', *mm, sep='\n ')
    print('largest CI end diff', sorted(((r[5], r[0]) for r in ROWS if r[5] is not None), reverse=True)[:8]); print('log check', LOGC); print(*SEEDS.items(), sep='\n'); print('join windows', jn, 'max M0r', max(np.abs(E['M0r']['P0'][k]).max() for k in PROPS))
    for k, v in T.items(): print(k, [f'{x:.4g}' for x in (v[0], *v[1], *v[2])], v[3])
    if args.append:
        VF = 'results/VERIFIED.json'; DD = json.load(open(VF)); before = copy.deepcopy(DD['entries']); top = {k: v for k, v in DD.items() if k != 'entries'}
        assert len(before) == 1307 and not {e['key'] for e in before} & set(keys)
        DD['entries'] += OUT; DD['generated'] = datetime.date.today().isoformat()
        DD['generator'] += ' + verify/p14_physcut_make_verified.py (P14: PhysCut main set; values from verify/p13_physcut_main.json)'
        json.dump(DD, open(VF + '.tmp', 'w'), indent=1, allow_nan=False); os.replace(VF + '.tmp', VF)
        new = json.load(open(VF)); assert [json.dumps(e) for e in new['entries'][:1307]] == [json.dumps(e) for e in before] and new['entries'][1307:] == OUT
        print('appended; existing', len(before), 'unchanged; total', len(new['entries']))


LOGC, SEEDS = {}, {}
if __name__ == '__main__': main()
