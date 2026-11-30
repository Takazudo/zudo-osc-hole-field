"""DS-247 record corrections for run 2c (no re-run): U6101 against N1 and M4A, the ten spilled passives with owner,
distance and area, the centre-aimed ICs, and every pair of neighbouring areas under 3 mm against the reported narrowings.
Run from the repository root with the run 2c env. Usage: record_corrections_2c.py OUT.json"""
import json, math, sys
sys.path.insert(0, 'scripts/stack/studies/mc04_k_replace')
import k_rows as K
C = '.circuit-cache/mc04-k-replace/run2c/final'
S = 'scripts/stack/studies/mc04_k_replace'
c = K.setup('.circuit-cache/mc04-k-replace/k-before.json', K.HERE / K.RESITE); m = c['m']
P = json.load(open(f'{C}/poses.json')); pd = json.load(open(f'{C}/plan-draft.json'))
fl = set(P['flipped'])
for r, p in m.parts.items(): p.flip = r in fl
po = {r: (v[0]-K.TX, v[1]-K.TY, v[2], v[3]) for r, v in P['poses'].items()}
plan = json.load(open(f'{S}/area-plan-run2c-r3.json'))
rects = [(a['function'], a['face'], a['rect'], a.get('band')) for a in plan['functions']]
def ov(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
out = {}
# (1) U6101
u = m.parts['U6101']; cr = u.world_rect(po['U6101'], 0.0)
N1 = [r for f, fc, r, _ in rects if f == 'N1' and fc == 'B'][0]; M4A = [r for f, fc, r, _ in rects if f == 'M4A' and fc == 'B'][0]
past = max(N1[0] - cr[0], cr[2] - N1[2], N1[1] - cr[1], cr[3] - N1[3], 0)
into = max(0, min(cr[2], M4A[2]) - max(cr[0], M4A[0])) if ov(cr, M4A) > 0 else 0
out['U6101'] = {'courtyard_panel': [round(v, 2) for v in cr], 'N1_B': N1, 'M4A_B': M4A, 'past_N1_edge_mm': round(past, 2), 'into_M4A_mm': round(into, 2)}
# (2) spilled passives
sp = []
how = pd['how']
for r in ['D8335', 'D8337', 'RV4506', 'RVO1410', 'RVO1206', 'RVO1207', 'RVO1110', 'RV2111', 'RV4206', 'RV4603']:
    q = m.parts[r]; face = 'B' if po[r][3] else 'F'
    owner = m.owner.get(r)
    d = round(math.dist(po[r][:2], po[owner][:2]), 1) if owner in po else None
    cq = q.world_rect(po[r], 0.0)
    best = max(((ov(cq, R) / ((cq[2]-cq[0])*(cq[3]-cq[1])), f) for f, fc, R, _ in rects if fc == face), default=(0, None))
    own_fn = m.function_of(q)
    own_rect = [R for f, fc, R, _ in rects if f == own_fn and fc == face]
    sp.append({'ref': r, 'function': own_fn, 'face': face, 'how': how.get(r), 'owner': owner,
               'owner_face': ('B' if po[owner][3] else 'F') if owner in po else None, 'distance_to_owner_mm': d,
               'stands_in': best[1] if best[0] >= 0.5 else ('channel' if best[0] == 0 else f'straddles {best[1]} ({best[0]:.2f})'),
               'share_in_that_area': round(best[0], 2), 'own_function_has_area_on_this_face': bool(own_rect)})
out['spilled'] = sp
# (3) 43 centre-aimed ICs
cen = sorted(r for r, h in how.items() if r.startswith('U') and (h == 'in its area (rows full)' or 'crossing its edge' in h))
out['centre_aimed'] = [{'ic': r, 'function': m.function_of(m.parts[r]), 'face': 'B' if po[r][3] else 'F', 'angle': po[r][2], 'how': how[r]} for r in cen]
# channels under 3 mm
narrowed = {'F-row1', 'B-upper', 'F-row3'}
pairs = []
for i in range(len(rects)):
    for j in range(i + 1, len(rects)):
        f1, c1, a, b1 = rects[i]; f2, c2, b, b2 = rects[j]
        if c1 != c2: continue
        xo = min(a[2], b[2]) - max(a[0], b[0]); yo = min(a[3], b[3]) - max(a[1], b[1])
        if xo > 0 and yo <= 0: g = -yo
        elif yo > 0 and xo <= 0: g = -xo
        else: continue
        if g < 3.0 - 1e-6:
            inside = b1 == b2 and b1 in narrowed
            pairs.append({'a': f'{f1} {c1}', 'b': f'{f2} {c2}', 'gap_mm': round(g, 2), 'band_a': b1, 'band_b': b2,
                          'reported_narrowing': inside, 'axis': 'x' if yo > 0 else 'y'})
out['channels_under_3mm'] = pairs
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(out['U6101']); [print(x) for x in sp]; print(len(cen))
print(len(pairs), sum(p['reported_narrowing'] for p in pairs)); [print(p) for p in pairs if not p['reported_narrowing']]
