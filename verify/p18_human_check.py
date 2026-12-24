"""P18: independent score of the small human legibility check (rules: notes/HUMAN_CHECK.md).

Written without opening results/human_check/score_codes.py. The code format was read from the page source in
results/human_check/make_page.py: N-BBBB-CC, base 32, first clip = highest bit, 1 = "could happen", CC = checksum mod 1021.
Second route for every count: a truth and an answer vector per viewer, combined without the per-answer records.

    .venv/bin/python verify/p18_human_check.py [--append]
Writes verify/p18_human_check.json; --append also adds the entries to results/VERIFIED.json."""
import argparse, copy, datetime, json, os, re
from collections import Counter
import cv2
import numpy as np

V, H, D, OUT = 'results/VERIFIED.json', 'results/human_check', 'data/physcut/pilot_v2', 'verify/p18_human_check.json'
ABC = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'
RULE = {'A1': True, 'B2': True, 'A2': False, 'B1': False}
PROPS = ('solidity', 'support', 'permanence')


def decode(code):
    m = re.fullmatch(r'([1-5])-([0-9A-HJKMNP-TV-Z]{4})-([0-9A-HJKMNP-TV-Z]{2})', code); assert m, code
    who, body, chk = m.groups(); h = 7
    for ch in who + body: h = (h * 37 + ABC.index(ch)) % 1021
    bits = ''.join(f'{ABC.index(ch):05b}' for ch in body)
    return who, [b == '1' for b in bits], ABC.index(chk[0]) * 32 + ABC.index(chk[1]) == h


def closest(name, x):
    """Is the page's mp4 closest to the clip named in the key, among all 12 clips of that scene (4 combinations, 3 versions)?"""
    cap = cv2.VideoCapture(f'{H}/page/clips/{name}.mp4'); fr = []
    while True:
        ok, im = cap.read()
        if not ok: break
        fr.append(cv2.cvtColor(cv2.resize(im, (288, 288), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
    fr = np.stack(fr).astype(np.int16); assert len(fr) == 100, name; e = {}
    for c in RULE:
        for v in ('cam1', 'cam2', 'cut'):
            z = np.load(f"{D}/{x['property']}_{x['scene']}_{c}_{v}.npz"); e[c, v] = float(np.abs(fr - z['frames']).mean())
            if (c, v) == (x['combo'], x['version']): flag = bool(z['is_possible'])
    a, b = sorted(e.values())[:2]
    return min(e, key=e.get) == (x['combo'], x['version']) and a < b, flag


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--append', action='store_true'); a = ap.parse_args()
    key = json.load(open(f'{H}/key.json')); K = key['clips']; codes = open(f'{H}/codes.txt').read().split()
    page = json.loads(re.search(r'var LISTS = (\{.*?\});', open(f'{H}/page/index.html').read()).group(1))
    dec = [decode(c) for c in codes]; who = sorted(d[0] for d in dec); chk = {}
    chk['codes'] = len(codes); chk['checksums_valid'] = sum(d[2] for d in dec); chk['viewer_numbers_distinct'] = len(set(who)) == len(who)
    chk['page_order_equals_key'] = page == key['viewers']
    chk['page_template_equals_make_page'] = open(f'{H}/page/index.html').read() == open(f'{H}/make_page.py').read().split('HTML = r"""', 1)[1].split('"""', 1)[0].replace('__LISTS__', json.dumps(page, separators=(',', ':')))
    chk['per_viewer'] = {}
    for v, names in key['viewers'].items():           # all five lists, also the one nobody returned
        c = [K[x] for x in names]
        chk['per_viewer'][v] = dict(clips=len(names), distinct=len(set(names)), possible=sum(x['is_possible'] for x in c), impossible=sum(not x['is_possible'] for x in c),
                                    max_clips_per_scene=max(Counter((x['property'], x['scene']) for x in c).values()), answered=v in who)
    chk['truth_follows_combo_rule'] = sum(x['is_possible'] == RULE[x['combo']] for x in K.values()); chk['key_clips'] = len(K)
    chk['key_fields_match_source_name'] = sum(x['source'] == f"{x['property']}_{x['scene']}_{x['combo']}_{x['version']}.npz" for x in K.values())
    vid = {n: closest(n, x) for n, x in K.items()}
    chk['truth_equals_flag_in_source_file'] = sum(vid[n][1] == K[n]['is_possible'] for n in K); chk['mp4_closest_to_named_clip'] = sum(e for e, _ in vid.values())
    good = (chk['checksums_valid'] == len(codes) and chk['viewer_numbers_distinct'] and chk['page_order_equals_key'] and chk['page_template_equals_make_page']
            and all(p['clips'] == p['distinct'] == 20 and p['possible'] == p['impossible'] == 10 and p['max_clips_per_scene'] == 1 for p in chk['per_viewer'].values())
            and chk['truth_follows_combo_rule'] == chk['key_fields_match_source_name'] == chk['truth_equals_flag_in_source_file'] == chk['mp4_closest_to_named_clip'] == len(K) == 100)

    rec = [dict(K[n], viewer=v, ans=x, ok=x == K[n]['is_possible'], pos=i + 1) for v, ans, _ in dec for i, (n, x) in enumerate(zip(key['viewers'][v], ans, strict=True))]
    A = {v: np.array(ans) for v, ans, _ in dec}; C = {v: [K[n] for n in key['viewers'][v]] for v in A}
    G = {'overall': lambda x: True, **{p: (lambda x, p=p: x['property'] == p) for p in PROPS}, 'cut': lambda x: x['version'] == 'cut', 'nocut': lambda x: x['version'] != 'cut',
         'possible': lambda x: x['combo'] in ('A1', 'B2'), 'impossible': lambda x: x['combo'] in ('A2', 'B1')}
    WORD = dict(overall='all clips', permanence='object persistence', cut='clips with a camera cut', nocut='clips without a cut (cam1 and cam2)', possible='possible clips (A1, B2)', impossible='impossible clips (A2, B1)')
    counts = {}
    for g, f in G.items():
        r = [x for x in rec if f(x)]; first = (sum(x['ok'] for x in r), len(r)); k = n = 0
        for v in A:
            t = np.array([RULE[x['combo']] for x in C[v]]); s = np.array([f(x) for x in C[v]]); k += int((s & ~(t ^ A[v])).sum()); n += int(s.sum())
        counts[g] = (*first, first == (k, n), WORD.get(g, g))
    for v in who:
        r = [x for x in rec if x['viewer'] == v]; t = np.array([RULE[x['combo']] for x in C[v]])
        counts[f'viewer{v}'] = (sum(x['ok'] for x in r), len(r), (int((t == A[v]).sum()), 20) == (sum(x['ok'] for x in r), len(r)), f'viewer number {v}')
    fa, miss = sum(x['is_possible'] and not x['ans'] for x in rec), sum(not x['is_possible'] and x['ans'] for x in rec)
    assert fa + miss == len(rec) - counts['overall'][0]
    errors = [{k: x[k] for k in ('viewer', 'pos', 'property', 'scene', 'combo', 'version')} | {'said': 'could happen' if x['ans'] else 'could not happen'} for x in rec if not x['ok']]

    src = [f'{H}/codes.txt', f'{H}/key.json']; base = 'Small human legibility check (notes/HUMAN_CHECK.md): not in the frozen plan, pilot scenes, volunteers. Descriptive only, no interval. '
    E = []
    def add(k, v, unit, note, ok=True):
        E.append(dict(key='human_check_' + k, value=v, ci=None, unit=unit, sources=src, tolerance='exact', status='verified' if ok and good else 'mismatch', exploratory=True, note=base + note, compared_with='verify/p18_human_check.py (second count in the same script)'))
    add('n_viewers', len(who), 'count', 'Viewers with a finished set (a code exists only after all 20 answers).')
    add('viewer_numbers', [int(v) for v in who], 'list', 'Viewer numbers for which a code came back; the page has lists for numbers 1 to 5.')
    add('n_answers', len(rec), 'count', 'All answers, 20 per viewer.', len(rec) == 20 * len(who))
    for g, (k, n, ok, w) in counts.items():
        add(f'correct_{g}', k, 'count', f'Correct answers, {w}, out of {n}.', ok); add(f'total_{g}', n, 'count', f'Answers, {w}.', ok)
        add(f'share_{g}', 100 * k / n, '%', f'Correct answers, {w}: {k} of {n}.', ok)
    add('errors_possible_called_impossible', fa, 'count', 'Possible clips answered "could not happen".', fa == counts['possible'][1] - counts['possible'][0])
    add('errors_impossible_called_possible', miss, 'count', 'Impossible clips answered "could happen".', miss == counts['impossible'][1] - counts['impossible'][0])
    json.dump(dict(all_checks_pass=bool(good), checks=chk, counts={g: dict(correct=k, total=n, share=100 * k / n, second_count_agrees=bool(ok)) for g, (k, n, ok, _) in counts.items()},
                   errors=dict(possible_called_impossible=fa, impossible_called_possible=miss, list=errors)), open(OUT, 'w'), indent=1)
    print(open(OUT).read()); print(len(E), 'entries, not verified:', [e['key'] for e in E if e['status'] != 'verified'])
    if a.append:
        J = json.load(open(V)); old = copy.deepcopy(J['entries']); assert not {e['key'] for e in old} & {e['key'] for e in E} and len({e['key'] for e in E}) == len(E)
        J['entries'] += E; J['generator'] += ' + verify/p18_human_check.py (P18: human legibility check)'; J['generated'] = datetime.date.today().isoformat()
        json.dump(J, open(V + '.tmp', 'w'), indent=1, allow_nan=False); N = json.load(open(V + '.tmp')); assert N['entries'][:len(old)] == old
        os.replace(V + '.tmp', V); print('appended', len(old), '->', len(N['entries'])); print([e['key'] for e in E])


if __name__ == '__main__': main()
