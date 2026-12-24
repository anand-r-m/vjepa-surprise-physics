"""P12 verifier: independent recomputation of the EXPLORATORY render-noise seam runs (notes/SEAM_EXPLORATORY.md).
Uses only results/raw arrays and verify/p7_lib.py (pairing, block-stratified 90-quadruplet bootstrap, seed 20261015).
Run from the repo root. M2 original = mask_index 0 run (clean-mi0), same setting as blur-mid and seam runs (possible clips bit-identical).
Four-clip definition: mean of the 2 impossible clip scores > mean of the 2 possible ones."""
import sys, json, numpy as np
sys.path.insert(0, 'verify')
from p7_lib import find, ids, lab, pair, scene, scenes, pos_i, imp_i, pair_sc, counts, pair_w, P

TIE = 1e-4
RUNS = {  # model -> condition -> run id
    'M1': dict(original='P4_M1_ipdev_clean_s1', original_blurmid='P4_M1_ipdev_blur-mid_s1'),
    'M1H': dict(original='P2H_M1H_ipdev_clean_s1'),
    'M2': dict(original='P4_M2_ipdev_clean-mi0_s1', original_blurmid='P4_M2_ipdev_blur-mid_s1'),
}
for m in RUNS:
    for c, t in (('seamfix', 'seamfix'), ('seamfix_blurmid', 'seamfix-blurmid'), ('seamonly', 'seamonly')):
        RUNS[m][c] = f'EXPL_{m}_ipdev_{t}_s1'
R = {m: {c: find(n) for c, n in d.items()} for m, d in RUNS.items()}

quad_pairs = [np.where(pair_sc == i)[0] for i in range(90)]
assert all(len(q) == 2 for q in quad_pairs)
QP = np.array([pos_i[q] for q in quad_pairs]); QI = np.array([imp_i[q] for q in quad_pairs])
idx = {v: i for i, v in enumerate(ids)}
ref = find('P4_M1_ipdev_clean_s1')

sanity = dict(runs={})


def load_scores(r, key):
    """per-video score (mean over windows) in the reference id order; NaN where the run lacks the video"""
    a = r['surprise'] if key == 'M' else r[key].min(-1)
    out = np.full(len(ids), np.nan)
    for j, v in enumerate(r['video_ids']):
        i = idx[v]
        assert r['label'][j] == lab[i] and r['pair_id'][j] == pair[i] and r['scene_id'][j] == scene[i]
        out[i] = np.mean(np.asarray(a[j], float))
    return out


for m, d in R.items():
    for c, r in d.items():
        n = len(r['video_ids'])
        s = dict(run_id=RUNS[m][c], n_clips=n, n_possible=int((r['label'] == 0).sum()), n_impossible=int((r['label'] == 1).sum()),
                 n_unique_ids=len(set(r['video_ids'])), n_windows=int(r['surprise'].shape[1]),
                 n_short_lengths=int((r['lengths'] != r['lengths'].max()).sum()))
        for k in ('surprise', 'S', 'B1', 'B2'):
            if k in r: s['nan_or_inf_' + k] = int((~np.isfinite(r[k])).sum())
        s['surprise_vs_minS_maxdev'] = float(np.abs(r['surprise'] - r['S'].min(-1)).max())
        sanity['runs'][f'{m}.{c}'] = s

# possible-clip identity, original vs seamfix (and blurmid vs blurmid)
sanity['possible_identity'] = {}
for m, d in R.items():
    for a, b in (('original', 'seamfix'), ('original_blurmid', 'seamfix_blurmid')):
        if a not in d: continue
        x, y = d[a], d[b]; xi = {v: i for i, v in enumerate(x['video_ids'])}
        yj = np.where(y['label'] == 0)[0]; xj = np.array([xi[y['video_ids'][j]] for j in yj])
        e = dict(n=len(yj))
        for k in ('surprise', 'S', 'B1', 'B2', 'video_hash'):
            if k in x and k in y:
                u, v = x[k][xj], y[k][yj]
                e[k + '_identical'] = bool(np.array_equal(u, v))
                if k != 'video_hash': e[k + '_maxabsdiff'] = float(np.abs(u.astype(float) - v).max())
        sanity['possible_identity'][f'{m}.{a}_vs_{b}'] = e


def vec(score_pos, score_imp, unit):
    if unit == 'pair':
        d = score_imp[imp_i] - score_pos[pos_i]
    else:
        d = score_imp[QI].mean(1) - score_pos[QP].mean(1)
    assert np.isfinite(d).all()
    return d


def boot(v):
    return (pair_w @ v) / pair_w.sum(1) if len(v) == P else (counts @ v) / 90.0


def stat(v):
    return dict(acc=100 * float(v.mean()), ci=[100 * float(x) for x in np.percentile(boot(v), [2.5, 97.5])])


def diff(a, b):
    v = a - b
    return dict(diff=100 * float(v.mean()), ci=[100 * float(x) for x in np.percentile(boot(v), [2.5, 97.5])])


S = {}
for m in R:
    S[m] = {c: load_scores(r, 'M') for c, r in R[m].items()}
for src, m in (('B2_M1runs', 'M1'), ('B2_M2runs', 'M2')):
    S[src] = {c: load_scores(r, 'B2') for c, r in R[m].items()}

acc, V = {}, {}
for m, d in S.items():
    acc[m] = {}
    for c in d:
        pos = d['seamfix'] if c == 'seamonly' else d[c]
        for unit in ('pair', 'quad'):
            dd = vec(pos, d[c], unit)
            strict = (dd > 0).astype(float); tie = np.where(np.abs(dd) <= TIE, 0.5, strict)
            V[m, c, unit, 'strict'] = strict; V[m, c, unit, 'tiehalf'] = tie
            acc[m][f'{c}.{unit}'] = dict(strict=stat(strict), tiehalf=stat(tie), n=len(dd), n_correct_strict=int(strict.sum()),
                                         n_ties=int((np.abs(dd) <= TIE).sum()), n_exact_zero=int((dd == 0).sum()))

paired = {}
for m in S:
    base = {'M1': 'B2_M1runs', 'M1H': 'B2_M1runs', 'M2': 'B2_M2runs'}.get(m)
    for unit in ('pair', 'quad'):
        for ver in ('strict', 'tiehalf'):
            g = lambda c, mm=m: V[mm, c, unit, ver]
            e = {'original_minus_seamfix': diff(g('original'), g('seamfix')),
                 'blurmid_minus_seamfix': diff(g('seamfix_blurmid'), g('seamfix'))}
            if base:
                e['model_minus_copylast_seamfix'] = diff(g('seamfix'), g('seamfix', base))
                e['model_minus_copylast_blurmid'] = diff(g('seamfix_blurmid'), g('seamfix_blurmid', base))
            if 'original_blurmid' in S[m]:
                e['blurgain_original'] = diff(g('original_blurmid'), g('original'))
            for k, v in e.items():
                paired.setdefault(m, {}).setdefault(f'{k}.{unit}', {})[ver] = v

# item 6: copy-last-frame on seamfix under alternative definitions
variants = {}
for src, m in (('M1runs', 'M1'), ('M2runs', 'M2')):
    for c in ('original', 'seamfix'):
        r = R[m][c]; A = r['B2'].astype(float)
        order = [list(r['video_ids']).index(v) for v in ids]; A = A[order]
        cs = {'minC_meanW': A.min(-1).mean(1), 'meanC_meanW': A.mean((1, 2)), 'maxC_meanW': A.max(-1).mean(1),
              'minC_maxW': A.min(-1).max(1), 'meanC_maxW': A.mean(-1).max(1)}
        for j, cl in enumerate(r['context_lengths']): cs[f'C{int(cl)}_meanW'] = A[..., j].mean(1)
        for name, s in cs.items():
            o = {}
            for unit in ('pair', 'quad'):
                dd = vec(s, s, unit)
                for tl, t in (('strict', None), ('tie1e-4', 1e-4)):
                    y = (dd > 0).astype(float)
                    if t: y = np.where(np.abs(dd) <= t, 0.5, y)
                    o[f'{unit}.{tl}'] = round(100 * float(y.mean()), 3)
                o[f'{unit}.n_ties'] = int((np.abs(dd) <= 1e-4).sum())
            # other four-clip rules
            sp, si = s[QP], s[QI]
            o['quad.all4_separated'] = round(100 * float((si.min(1) > sp.max(1)).mean()), 3)
            o['quad.both_pairs_correct'] = round(100 * float(np.mean([(s[imp_i[q]] > s[pos_i[q]]).all() for q in quad_pairs])), 3)
            dq = vec(s, s, 'quad'); dp = vec(s, s, 'pair'); tau = 2e-4 * np.median(s)
            for tl, t in (('tie_exact0', 0.0), ('tie1e-6', 1e-6), ('tie_taurel', tau)):
                for unit, dd in (('quad', dq), ('pair', dp)):
                    o[f'{unit}.{tl}'] = round(100 * float(np.where(np.abs(dd) <= t, 0.5, (dd > 0).astype(float)).mean()), 3)
                    o[f'{unit}.n_{tl}'] = int((np.abs(dd) <= t).sum())
            variants[f'{src}.{c}.{name}'] = o

# extras added after the comparison target's script was opened (same arrays, same definitions)
extras = dict(blur_orig_minus_blur_seamfix={}, per_block_quad_strict={}, copylast_tie_range={})
for m in ('M2', 'M1'):
    for unit in ('pair', 'quad'):
        extras['blur_orig_minus_blur_seamfix'][f'{m}.{unit}'] = diff(V[m, 'original_blurmid', unit, 'strict'], V[m, 'seamfix_blurmid', unit, 'strict'])
extras['M2_minus_copylast_blurmid_seamfix'] = {u: paired['M2'][f'model_minus_copylast_blurmid.{u}'] for u in ('pair', 'quad')}
for c in ('original', 'seamfix', 'original_blurmid', 'seamfix_blurmid'):
    for i, b in enumerate(('O1', 'O2', 'O3')):
        sel = np.array([s.split('/')[0] == b for s in scenes]); assert sel.sum() == 30
        extras['per_block_quad_strict'][f'M2.{c}.{b}'] = 100 * float(V['M2', c, 'quad', 'strict'][sel].mean())
for src in ('B2_M1runs', 'B2_M2runs'):
    d = vec(S[src]['seamfix'], S[src]['seamfix'], 'quad')
    for t in (1e-6, 1e-4):
        won = int((d > t).sum()); tied = int((np.abs(d) <= t).sum())
        extras['copylast_tie_range'][f'{src}.tau{t:g}'] = dict(won=won, tied=tied, lost=90 - won - tied, min_acc=100 * won / 90, max_acc=100 * (won + tied) / 90)

json.dump(dict(runs=RUNS, tie=TIE, bootstrap=dict(n=10000, seed=20261015, stratified_by='block', clusters=90),
               sanity=sanity, accuracy=acc, paired=paired, copylast_variants=variants, extras=extras),
          open('verify/p12_seam_recompute.json', 'w'), indent=1)

for m in acc:
    for c, v in acc[m].items():
        print(f"{m:10s} {c:22s} strict {v['strict']['acc']:6.2f} [{v['strict']['ci'][0]:.1f},{v['strict']['ci'][1]:.1f}] tie {v['tiehalf']['acc']:6.2f} [{v['tiehalf']['ci'][0]:.1f},{v['tiehalf']['ci'][1]:.1f}] ties {v['n_ties']}")
for m in paired:
    for k, v in paired[m].items():
        print(f"{m:10s} {k:36s} strict {v['strict']['diff']:6.2f} [{v['strict']['ci'][0]:.1f},{v['strict']['ci'][1]:.1f}] tie {v['tiehalf']['diff']:6.2f} [{v['tiehalf']['ci'][0]:.1f},{v['tiehalf']['ci'][1]:.1f}]")
print(json.dumps(sanity, indent=0))
for k, v in variants.items():
    if 'seamfix' in k or 'minC_meanW' in k: print(k, v)
