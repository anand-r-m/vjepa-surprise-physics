"""P12: compares verify/p12_seam_recompute.json (verifier) with results/analysis/seam_exploratory.json and the printed
output of results/analysis/seam_paired_check.py, writes verify/p12_seam_compare.md, and appends seam_* entries to
results/VERIFIED.json without touching existing entries. Run from the repo root."""
import json, datetime, copy, io, re, contextlib, sys

V = json.load(open('verify/p12_seam_recompute.json'))
T = json.load(open('results/analysis/seam_exploratory.json'))
RUNS, A, PD, X = V['runs'], V['accuracy'], V['paired'], V['extras']
TOL_ACC, TOL_CI = 0.1, 1.5

# --- the other side's paired differences exist only as printed lines; re-run their code in memory without its file write
src = open('scripts/seam_exploratory.py').read().replace('json.dump(out, open("results/analysis/seam_exploratory.json", "w"), indent=1)', 'pass')
assert 'json.dump(out' not in src
ns = {'__name__': 'seam_exploratory'}
with contextlib.redirect_stdout(io.StringIO()): exec(compile(src, 'seam_exploratory', 'exec'), ns)
mod = type(sys)('seam_exploratory'); mod.__dict__.update(ns); sys.modules['seam_exploratory'] = mod
chk = open('results/analysis/seam_paired_check.py').read().replace('with contextlib.redirect_stdout(io.StringIO()): import seam_exploratory as s', 'import seam_exploratory as s')
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(compile(chk, 'seam_paired_check', 'exec'), {})
printed = buf.getvalue().splitlines()

rows = []      # (key, mine, mine_ci, theirs, theirs_ci, ok)


def cmp(key, mine, ci, theirs, tci):
    ok = abs(round(mine, 1) - theirs) <= TOL_ACC + 1e-9
    if tci is not None: ok = ok and all(abs(round(a, 1) - b) <= TOL_CI + 1e-9 for a, b in zip(ci, tci))
    rows.append((key, mine, ci, theirs, tci, ok))


COND = {'original': 'original', 'original + blur': 'original_blurmid', 'seam removed': 'seamfix', 'seam only': 'seamonly',
        'seam removed + blur': 'seamfix_blurmid'}
NAME = {'M1': 'M1', 'M1H': 'M1H', 'M2': 'M2', 'copy-last (M1 input)': 'B2_M1runs', 'copy-last (M2 input)': 'B2_M2runs'}
seen = set()
for k, v in T.items():
    n, c = k.split(' | '); m, c = NAME[n], COND[c]; seen.add((m, c))
    for unit in ('pair', 'quad'):
        a = A[m][f'{c}.{unit}']['strict']
        cmp(f'acc.{m}.{c}.{unit}.strict', a['acc'], a['ci'], v[unit][0], v[unit][1:])
    mine_t = A[m][f'{c}.pair']['n_ties']
    rows.append((f'ties.{m}.{c}.pair', mine_t, None, v['near_ties'], None, mine_t == v['near_ties']))
assert seen == {(m, c.split('.')[0]) for m in A for c in A[m]}

LINE = re.compile(r'^(.{42}) (quad|pair) ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]$')
MAP = {'original - noise removed': lambda u: PD['M2'][f'original_minus_seamfix.{u}']['strict'],
       'blur: gain on original clips': lambda u: PD['M2'][f'blurgain_original.{u}']['strict'],
       'blur: gain once noise removed': lambda u: PD['M2'][f'blurmid_minus_seamfix.{u}']['strict'],
       'noise share of blurred score': lambda u: X['blur_orig_minus_blur_seamfix'][f'M2.{u}'],
       'V-JEPA2 - copy-last (removed+blur)': lambda u: PD['M2'][f'model_minus_copylast_blurmid.{u}']['strict']}
KEY = dict(zip(MAP, ('original_minus_seamfix', 'blurgain_original', 'blurmid_minus_seamfix', 'blur_orig_minus_blur_seamfix',
                     'model_minus_copylast_blurmid')))
n_diff = 0
CONDB = {'orig': 'original', 'removed': 'seamfix', 'orig+blur': 'original_blurmid', 'removed+blur': 'seamfix_blurmid'}
for line in printed:
    g = LINE.match(line)
    if g:
        name, u = g.group(1).strip(), g.group(2); a = MAP[name](u); n_diff += 1
        cmp(f'diff.M2.{KEY[name]}.{u}.strict', a['diff'], a['ci'], float(g.group(3)), [float(g.group(4)), float(g.group(5))])
    else:
        b = line.split()[0]
        for c, val in re.findall(r'(orig\+blur|removed\+blur|orig|removed) (\d+)', line):
            mine = X['per_block_quad_strict'][f'M2.{CONDB[c]}.{b}']
            rows.append((f'block.M2.{CONDB[c]}.{b}.quad.strict', mine, None, float(val), None, abs(mine - float(val)) <= 0.5))
assert n_diff == 10

fmt = lambda x, ci: f'{x:.2f}' + (f' [{ci[0]:.2f}, {ci[1]:.2f}]' if ci is not None else '')
n_bad = sum(not r[5] for r in rows)
md = ['# P12: seam runs, verifier vs results/analysis (EXPLORATORY)', '',
      f'Tolerance: accuracies/differences {TOL_ACC} pp, interval ends {TOL_CI} pp. Verifier bootstrap is block-stratified (seed 20261015); '
      'the analysis script is unstratified (seed 0). Per-block values are printed as integers (tolerance 0.5). '
      'Their paired differences exist only as printed output of seam_paired_check.py (re-run in memory, nothing written).', '',
      f'{len(rows)} numbers compared, {n_bad} mismatches.', '',
      '| number | verifier | analysis | diff | max end diff | verdict |', '|---|---|---|---|---|---|']
for k, m, ci, t, tci, ok in rows:
    end = f'{max(abs(round(a, 1) - b) for a, b in zip(ci, tci)):.2f}' if tci is not None else ''
    md.append(f'| {k} | {fmt(m, ci)} | {fmt(t, tci)} | {round(m, 1) - t:+.2f} | {end} | {"match" if ok else "MISMATCH"} |')
m6 = [A[s]['seamfix.quad']['strict']['acc'] for s in ('B2_M1runs', 'B2_M2runs')]
md += ['', '## Against the note (notes/SEAM_EXPLORATORY.md, "known before this run")', '',
       f'| copy-last seamfix quadruplet | verifier {m6[0]:.2f} (M1 input), {m6[1]:.2f} (M2 input) | note 60.0 | MISMATCH |',
       '', 'Verifier-only numbers (tie-half version, M1/M1H differences, most model-minus-copy-last differences) have nothing to compare with; '
       'they are in VERIFIED.json with status info-only.']
open('verify/p12_seam_compare.md', 'w').write('\n'.join(md) + '\n')

# --- VERIFIED.json
D = json.load(open('results/VERIFIED.json')); before = copy.deepcopy(D['entries']); E = D['entries']; have = {e['key'] for e in E}
assert not any(k.startswith('seam_') for k in have), 'seam_ entries already present'
status = {r[0]: ('verified' if r[5] else 'mismatch') for r in rows}
C = 'verify/p12_seam_compare.md'
BASE = 'EXPLORATORY (post-hoc, not preregistered; notes/SEAM_EXPLORATORY.md). '
r2 = lambda x: round(x, 2)


def add(key, value, ci=None, unit='%', note='', src=None, tol='0.1 pp (CI ends 1.5 pp)', st='info-only', compared=None):
    key = 'seam_' + key; assert key not in have; have.add(key)
    d = dict(key=key, value=value, ci=ci, unit=unit, sources=src, tolerance=tol, status=st, exploratory=True, note=BASE + note)
    if compared: d['compared_with'] = compared
    E.append(d)


def srcs(m, *conds):
    mm = {'B2_M1runs': 'M1', 'B2_M2runs': 'M2'}.get(m, m)
    return [RUNS[mm][c] for c in conds]


CI = 'CI: 10,000 resamples of 90 quadruplets, block-stratified, seed 20261015. '
for m in A:
    for ck, v in A[m].items():
        c, unit = ck.split('.')
        for ver in ('strict', 'tiehalf'):
            key = f'acc.{m}.{ck}.{ver}'
            rule = 'mean score of the 2 impossible clips > mean of the 2 possible' if unit == 'quad' else 'impossible > possible'
            add(key, r2(v[ver]['acc']), [r2(x) for x in v[ver]['ci']], src=srcs(m, c, *(['seamfix'] if c == 'seamonly' else [])),
                note=f'{rule}; {"ties |d|<=1e-4 count 0.5" if ver == "tiehalf" else "strict d>0"}; n={v["n"]}, ties {v["n_ties"]}. '
                     + ('Impossible from seamonly, possible from seamfix. ' if c == 'seamonly' else '') + CI,
                st=status.get(key, 'info-only'), compared=C if key in status else None)
        if unit == 'pair':
            key = f'ties.{m}.{ck}'
            add(key, v['n_ties'], unit='pairs', tol='exact', src=srcs(m, c, *(['seamfix'] if c == 'seamonly' else [])),
                note='Pairs with |margin| <= 1e-4.', st=status.get(key, 'info-only'), compared=C if key in status else None)
BOTH = {'original_minus_seamfix': ('original', 'seamfix'), 'blurmid_minus_seamfix': ('seamfix_blurmid', 'seamfix'),
        'model_minus_copylast_seamfix': ('seamfix',), 'model_minus_copylast_blurmid': ('seamfix_blurmid',),
        'blurgain_original': ('original_blurmid', 'original')}
for m in PD:
    for k, v in PD[m].items():
        name, unit = k.split('.')
        for ver in ('strict', 'tiehalf'):
            key = f'diff.{m}.{k}.{ver}'
            add(key, r2(v[ver]['diff']), [r2(x) for x in v[ver]['ci']], unit='pp', src=srcs(m, *BOTH[name]),
                note=f'Paired difference, {unit}, {ver}. ' + ('Copy-last = B2 (min over context, mean over windows) from the '
                     + ('M2' if m == 'M2' else 'M1') + ' runs. ' if 'copylast' in name else '') + CI,
                st=status.get(key, 'info-only'), compared=C if key in status else None)
for k, v in X['blur_orig_minus_blur_seamfix'].items():
    m, unit = k.split('.'); key = f'diff.{m}.blur_orig_minus_blur_seamfix.{unit}.strict'
    add(key, r2(v['diff']), [r2(x) for x in v['ci']], unit='pp', src=srcs(m, 'original_blurmid', 'seamfix_blurmid'),
        note='Original+blur minus seamfix+blur, strict. ' + CI, st=status.get(key, 'info-only'), compared=C if key in status else None)
for k, v in X['per_block_quad_strict'].items():
    m, c, b = k.split('.'); key = f'block.{m}.{c}.{b}.quad.strict'
    add(key, r2(v), src=srcs(m, c), note=f'Block {b}, 30 quadruplets, strict.', tol='0.5 pp (compared value is an integer)',
        st=status.get(key, 'info-only'), compared=C if key in status else None)

ID = V['sanity']['possible_identity']
for k, e in ID.items():
    m, rest = k.split('.', 1); a, b = rest.split('_vs_')
    same = all(v for kk, v in e.items() if kk.endswith('_identical'))
    add(f'sanity.possible_identical.{k}', bool(same), unit='bool', tol='exact', src=srcs(m, a, b), st='verified' if same else 'mismatch',
        note=f'{e["n"]} possible clips: input hashes, surprise, S' + (', B1, B2' if 'B2_identical' in e else '') + ' bit-identical.')
rr = V['sanity']['runs']
bad = sum(v for r in rr.values() for kk, v in r.items() if kk.startswith('nan_or_inf'))
add('sanity.nan_or_inf', bad, unit='values', tol='exact', src=[r['run_id'] for r in rr.values()], st='verified' if bad == 0 else 'mismatch',
    note='Non-finite values in surprise, S, B1, B2 over all runs used (M1H runs store no baselines).')
for k, r in rr.items():
    add(f'sanity.n_clips.{k}', r['n_clips'], unit='videos', tol='exact', src=[r['run_id']], st='verified',
        note=f'{r["n_possible"]} possible, {r["n_impossible"]} impossible, {r["n_unique_ids"]} unique ids, {r["n_windows"]} windows.')

for s, m in (('B2_M1runs', 'M1'), ('B2_M2runs', 'M2')):
    tr = X['copylast_tie_range'][f'{s}.tau1e-06']
    add(f'note_copylast60.{m}input', r2(A[s]['seamfix.quad']['strict']['acc']), unit='%', src=srcs(m, 'seamfix'), st='mismatch',
        compared='notes/SEAM_EXPLORATORY.md (60.0)',
        note=f'The note quotes 60.0 for copy-last seamfix quadruplet; the stored run gives {A[s]["seamfix.quad"]["strict"]["acc"]:.2f} (strict). Tie-half {A[s]["seamfix.quad"]["tiehalf"]["acc"]:.2f}. '
             f'{tr["tied"]} of 90 quadruplet margins are within 1e-6, so strict counting can give anything from {tr["min_acc"]:.1f} to {tr["max_acc"]:.1f}. '
             'Source of 60.0 not found; do not quote it.')

assert E[:len(before)] == before
D['generated'] = datetime.date.today().isoformat()
D['generator'] += ' + verify/p12_make_verified.py (P12: exploratory render-noise seam runs; values from verify/p12_seam_recompute.json)'
json.dump(D, open('results/VERIFIED.json', 'w'), indent=1)
chk2 = json.load(open('results/VERIFIED.json'))['entries']
assert chk2[:len(before)] == before
new = chk2[len(before):]
from collections import Counter
print('compared', len(rows), 'mismatch', n_bad, [r[0] for r in rows if not r[5]])
print('existing', len(before), 'unchanged; added', len(new), dict(Counter(e['status'] for e in new)))
