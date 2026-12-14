"""FA stage 1a (DS-350): retained-placement loader, applier and extractor, without KiCad."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import retained_placement as rp  # noqa: E402
from scripts.pcbgen import extract_retained_placement as ex  # noqa: E402


class FakePcbnew:
    F_Cu, B_Cu = 0, 31


class FakeFootprint:
    def __init__(self, ref, x, y, layer, angle):
        self.ref, self.pos, self.layer, self.angle = ref, (x, y), layer, angle

    def GetReference(self): return self.ref
    def GetPosition(self): return self.pos
    def SetPosition(self, v): self.pos = v
    def GetLayer(self): return self.layer
    def GetOrientationDegrees(self): return self.angle
    def SetOrientationDegrees(self, a): self.angle = a

    def Flip(self, _centre, _leftright):
        self.layer = FakePcbnew.B_Cu if self.layer == FakePcbnew.F_Cu else FakePcbnew.F_Cu
        self.angle = (180 - self.angle) % 360


class FakeBoard:
    def __init__(self, fps): self.fps = fps
    def GetFootprints(self): return list(self.fps)


def vec(x, y): return (round(x, 6), round(y, 6))
def to_kicad(x, y): return (x + 100.0, y + 50.0)


def pose_doc(board_id='osc-test', poses=None, **over):
    doc = {'schema_version': 1, 'kind': rp.KIND, 'board_id': board_id,
           'source': {'path': 'x/board.kicad_pcb', 'sha256': '0' * 64},
           'poses': poses if poses is not None else
           {'R1': {'x_mm': 1.0, 'y_mm': 2.0, 'side': 'B.Cu', 'kicad_orientation_deg': 90.0}}}
    doc.update(over)
    return doc


class Loader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, doc, board_id='osc-test'):
        path = rp.default_path(board_id, self.root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc))
        return path

    def test_no_file_means_no_poses(self):
        self.assertEqual(rp.load('osc-test', root=self.root), {})

    def test_tracked_pose_files_are_the_extractor_output(self):
        # FA stage 1c (DS-374). Old: no pose file tracked. New: K, JL, JR and P, each equal to a fresh extraction from
        # its durable target. Reason: stage 1c applies route 2 to those four boards (DS-350).
        folder = ROOT / 'design/partition/retained-placement'
        # DS-375 adds the route 1 link-part files (test_link_part_poses.py); old value: the four route 2 files only.
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         ['osc-control.json', 'osc-core.json', 'osc-jack-left.json', 'osc-jack-right.json',
                          'osc-octave-1.json', 'osc-octave-3.json', 'osc-octave-5.json', 'osc-stage-optical.json'])
        from scripts.pcbgen import extract_retained_placement as ex
        sources = json.loads(ex.SOURCES.read_text())
        root = Path(sources['durable_root'])
        if not root.exists():
            self.skipTest('durable targets not mounted')
        # DS-387 (3). Old: each file equals the fresh extraction. New: each file equals the fresh extraction with the
        # references the K block relocation moves off its board withdrawn (retained_withdraw.py). Reason: the S3 move
        # takes 357 JR parts to K; check_refs stays strict.
        from scripts.pcbgen import retained_withdraw as rw
        moved = rw.moved_off(json.loads(rw.RELOCATION.read_text()))
        keys = {b['id']: b['board_key'] for b in json.loads(rw.PARTITION.read_text())['boards']}
        # DS-391 (2), DS-393. Old: the fresh extraction with the withdrawals. New: that document with the recorded
        # re-seat steps applied (retained_reseat.py). Reason: the pose file is extraction - withdrawals + tracked moves
        # files; the T4 post-land step is the first.
        from scripts.pcbgen import retained_reseat as rs
        steps = rs.load_steps()
        for board_id, entry in sources['boards'].items():
            doc, _ = ex.extract(board_id, entry, root)
            doc = rw.withdraw(doc, moved.get(keys[board_id], set()))
            doc = rs.reseat(doc, board_id, steps)
            self.assertEqual(doc, json.loads((folder / f'{board_id}.json').read_text()), board_id)

    def test_reads_a_valid_file(self):
        self.write(pose_doc())
        self.assertEqual(rp.load('osc-test', root=self.root),
                         {'R1': {'x_mm': 1.0, 'y_mm': 2.0, 'side': 'B.Cu', 'kicad_orientation_deg': 90.0}})

    def test_refuses_bad_files(self):
        bad = [pose_doc(schema_version=2), pose_doc(kind='poses'), pose_doc(board_id='osc-other'),
               pose_doc(source={'path': 'x'}), pose_doc(poses={}),
               pose_doc(poses={'R1': {'x_mm': 1.0, 'y_mm': 2.0, 'side': 'In1.Cu', 'kicad_orientation_deg': 0}}),
               pose_doc(poses={'R1': {'x_mm': 1.0, 'y_mm': 2.0, 'side': 'F.Cu'}}),
               pose_doc(poses={'R1': {'x_mm': float('nan'), 'y_mm': 2.0, 'side': 'F.Cu', 'kicad_orientation_deg': 0}}),
               pose_doc(poses={'R1': {'x_mm': True, 'y_mm': 2.0, 'side': 'F.Cu', 'kicad_orientation_deg': 0}})]
        for doc in bad:
            self.write(doc, 'osc-test')
            with self.assertRaises(ValueError, msg=json.dumps(doc)[:120]):
                rp.load('osc-test', root=self.root)

    def test_one_pose_source_per_board(self):
        self.write(pose_doc())
        other = rp.pose_file_path('osc-test', self.root)
        other.parent.mkdir(parents=True)
        other.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'one pose source per board'):
            rp.load('osc-test', root=self.root)

    def test_refs_must_be_netlisted_and_free(self):
        poses = {'R1': {}, 'J1': {}}
        rp.check_refs(poses, {'R1', 'J1'}, set())
        with self.assertRaisesRegex(ValueError, 'not in the board netlist'):
            rp.check_refs(poses, {'R1'}, set())
        with self.assertRaisesRegex(ValueError, 'fixed hardware'):
            rp.check_refs(poses, {'R1', 'J1'}, {'J1'})


class Reseat(unittest.TestCase):
    """Addendum 11 T4 (DS-391 (2), DS-393): pose file = extraction - withdrawals + tracked re-seat moves files."""

    @classmethod
    def setUpClass(cls):
        from scripts.pcbgen import retained_reseat as rs
        cls.rs = rs
        cls.steps = rs.load_steps()
        cls.folder = ROOT / 'design/partition/retained-placement'
        cls.files = {p.stem: json.loads(p.read_text()) for p in sorted(cls.folder.glob('*.json'))}

    def named(self, board_id):
        return {ref for _, _, doc in self.steps for ref in doc['boards'].get(board_id, {})}

    def test_poses_not_in_a_moves_file_are_byte_equal(self):
        for board_id, doc in self.files.items():
            base = self.rs.unseat(doc)
            # DS-401 (4). Old: the re-seated file has the base file's references. New: it has them plus the staged S3
            # parts a step seats (reseated.seated_refs), appended. Reason: the T5 step seats the staged S3 parts on K.
            seated = (doc.get('reseated') or {}).get('seated_refs', [])
            self.assertEqual(list(base['poses']) + seated, list(doc['poses']), board_id)
            named = self.named(board_id)
            for ref, pose in doc['poses'].items():
                if ref not in named:
                    self.assertEqual(pose, base['poses'][ref], (board_id, ref))
            if named:
                rec = doc['reseated']
                # DS-401 (4). Old: replaced poses == named. New: named less the seated parts, which replace no pose.
                self.assertEqual(set(rec['replaced_poses']), named - set(seated))
                self.assertEqual(rec['poses_sha256_before'], self.rs.canonical(base['poses']))
                self.assertEqual(rec['poses_sha256_after'], self.rs.canonical(doc['poses']))
                for row in rec['steps']:
                    self.assertEqual(row['sha256'], hashlib.sha256((ROOT / row['file']).read_bytes()).hexdigest())
            else:
                self.assertNotIn('reseated', doc)

    def test_each_moved_pose_is_the_moves_file_pose(self):
        for board_id, doc in self.files.items():
            final = {}
            for _, _, step in self.steps:
                final.update(step['boards'].get(board_id, {}))
            for ref, pose in final.items():
                self.assertEqual(doc['poses'][ref], pose, (board_id, ref))

    def test_no_lock_row_is_moved(self):
        lock = {r['ref'] for r in json.loads((ROOT / 'design/grid/placements.lock.json').read_text())['placements']}
        for _, _, step in self.steps:
            for poses in step['boards'].values():
                self.assertEqual(set(poses) & lock, set())

    def test_post_land_step_puts_each_post_on_its_terminal(self):
        # TP990013-23 (JR) and TP990025-35 (P) are the front posts and TP990014-36 (K) the core posts, in the
        # order of load_distribution.branches[b].x_mm; the step moves exactly the posts whose terminal moved.
        step = next(doc for _, _, doc in self.steps if doc['step'].startswith('T4 step 1'))
        branches = json.loads((ROOT / 'design/partition/partition-input.json').read_text())['load_distribution']['branches']
        tp = lambda n: 'TP99%04d' % n  # noqa: E731
        expected = {}
        for key, front_id, front0, core0 in (('JR', 'osc-jack-right', 13, 14), ('P', 'osc-control', 25, 26)):
            b = branches[key]
            for i, x in enumerate(b['x_mm']):
                for board_id, ref, y in ((front_id, tp(front0 + 2 * i), b['pad_y_mm']),
                                         ('osc-core', tp(core0 + 2 * i), b['core_pad_y_mm'][i])):
                    base = self.rs.unseat(self.files[board_id])['poses'][ref]
                    if (base['x_mm'], base['y_mm']) != (x, y):
                        expected.setdefault(board_id, {})[ref] = dict(base, x_mm=float(x), y_mm=float(y))
        self.assertEqual(step['boards'], expected)
        self.assertEqual(sum(len(v) for v in expected.values()), 16)

    def test_slv_r1_step_is_the_oracle_record_of_its_moves_file(self):
        """DS-395 (1): step 04 holds the six SLV-R1 movers at the poses the oracle applied, its sources by hash."""
        import hashlib
        step = json.loads((ROOT / 'design/partition/retained-reseat/04-t4-jl-slv-r1-reseat.json').read_text())
        src = step['source']
        for key in ('path', 'record'):
            self.assertEqual(hashlib.sha256((ROOT / src[key]).read_bytes()).hexdigest(), src[key + '_sha256' if key == 'record' else 'sha256'])
        moves = json.loads((ROOT / src['path']).read_text())
        rec = json.loads((ROOT / src['record']).read_text())
        poses = step['boards']['osc-jack-left']
        self.assertEqual(sorted(poses), sorted(moves['moves']))
        self.assertEqual(sorted(poses), ['C8117', 'C8118', 'D8223', 'R8105', 'R8106', 'U8103'])
        self.assertEqual(rec['scratch_jl_ci_gate']['errors'], 0)
        self.assertEqual(rec['scratch_jl_ci_gate']['schematic_parity'], 0)
        self.assertEqual(rec['host_checks']['parts_under_hole_after'], [])
        for ref, m in moves['moves'].items():
            self.assertEqual(poses[ref]['side'] != {'F': 'F.Cu', 'B': 'B.Cu'}[rec['u8103_compromise']['parts'][ref]['face'][0]], m['flip'], ref)
            to = rec['u8103_compromise']['parts'][ref]['to']
            self.assertAlmostEqual(poses[ref]['x_mm'], to[0], places=3)
            self.assertAlmostEqual(poses[ref]['y_mm'], to[1], places=3)
        for row in rec['u8103_compromise']['ds339_rows']:
            self.assertTrue(row['same_face'])
            self.assertLessEqual(row['after_mm'], row['cap_mm'])

    def test_t5_step_is_the_oracle_record_of_its_moves_files(self):
        """DS-401 (4): step 05 holds, per board, exactly the parts of its moves file at the poses the oracle applied to
        the scratch board; on K the staged S3 parts it seats are listed under seats; its sources match by hash."""
        step = json.loads((ROOT / 'design/partition/retained-reseat/05-t5-k-reseat.json').read_text())
        src = step['source']
        for key in ('plan', 'rows_audit', 'list_split_before'):
            self.assertEqual(hashlib.sha256((ROOT / src[key]['path']).read_bytes()).hexdigest(), src[key]['sha256'], key)
        self.assertEqual(sorted(step['boards']), ['osc-control', 'osc-core', 'osc-jack-left', 'osc-jack-right'])
        for board_id, poses in step['boards'].items():
            for kind in ('moves', 'oracle'):
                f = src[kind][board_id]
                self.assertEqual(hashlib.sha256((ROOT / f['path']).read_bytes()).hexdigest(), f['sha256'], (board_id, kind))
            moves = json.loads((ROOT / src['moves'][board_id]['path']).read_text())
            rec = json.loads((ROOT / src['oracle'][board_id]['path']).read_text())
            self.assertEqual(rec['fails'], [])
            self.assertEqual(set(poses), set(moves['moves']) | set(moves.get('absolute', {})), board_id)
            for ref, pose in poses.items():
                g = rec['moved'][ref]
                self.assertEqual(pose['side'], g['side'], (board_id, ref))
                self.assertAlmostEqual(pose['x_mm'], g['xy'][0], places=5, msg=(board_id, ref))
                self.assertAlmostEqual(pose['y_mm'], g['xy'][1], places=5, msg=(board_id, ref))
                self.assertAlmostEqual(pose['kicad_orientation_deg'], g['rot'], places=3, msg=(board_id, ref))
        base = self.rs.unseat(self.files['osc-core'])['poses']
        seats = step['seats']['osc-core']
        self.assertEqual(sorted(seats), sorted(set(step['boards']['osc-core']) - set(base)))
        self.assertEqual(sorted(seats), sorted(self.rs.staged_refs('osc-core')))
        self.assertEqual(len(seats), 357)
        self.assertEqual(list(step['seats']), ['osc-core'])
        self.assertEqual(self.files['osc-core']['reseated']['seated_refs'], sorted(seats))

    def test_t5_compromise_record_is_complete_and_bounded(self):
        """DS-401 (2): every named part is either a recorded compromise with each C2 row over 5.0 mm at most 10.0 mm,
        or returned alone; RV5105 stays on the rear face with its in-plane distance recorded."""
        doc = json.loads((ROOT / 'design/partition/t5-k-compromises.json').read_text())
        named = {'U2115', 'U8110', 'U2209', 'U2216', 'U2316', 'D8414', 'RV5105', 'D5222', 'D5227', 'U116', 'U213', 'U215'}
        seated = {c['part'] for c in doc['compromises']}
        returned = {r['part'] for r in doc['returned_alone'] if r['named']}
        self.assertEqual(seated | returned, named)
        self.assertEqual(seated & returned, set())
        self.assertLessEqual(len(doc['returned_alone']), 3)  # gate K1
        self.assertEqual(sorted(r['part'] for r in doc['returned_alone']), doc['k1_returned'])
        for c in doc['compromises']:
            for row in c['rows_over_cap']:
                self.assertGreater(row['distance_mm'], row['cap_mm'])
                self.assertLessEqual(row['distance_mm'], 10.0)
                self.assertTrue(row['same_face'] or not row['same_face_on_base'] or row['face_rule_waived'], row)
        self.assertEqual(doc['rv5105_in_plane']['partner'], 'U5109')
        self.assertTrue(doc['rv5105_in_plane']['face_rule_waived'])
        k = self.files['osc-core']['poses']
        self.assertEqual(k['RV5105']['side'], 'B.Cu')
        for r in doc['ds340_rows']:
            self.assertLessEqual(r['distance_mm'], r['ds340_bound_mm'] + 1e-9)

    def test_ds404_bypass_on_the_opposite_face_and_gate_e_items(self):
        """DS-404 (1): U2115 and U2316 stay at their fallback site; a bypass capacitor not met on the same face sits on
        the opposite face within 3.0 mm in plane of its supply pad with one via (same-face term waived for these rows
        only); each returned part's open C2 rows are named blocking items for gate E."""
        doc = json.loads((ROOT / 'design/partition/t5-k-compromises.json').read_text())
        k = self.files['osc-core']['poses']
        rows = doc['bypass_opposite_face']
        self.assertEqual(sorted((r['part'], r['cap']) for r in rows), [('U2115', 'C2143'), ('U2115', 'C2144')])
        for r in rows:
            self.assertLessEqual(r['in_plane_mm'], 3.0)
            self.assertEqual((r['vias'], r['same_face_term_waived'], r['compromise']), (1, True, 'bypass on the opposite face'))
            self.assertNotEqual(k[r['cap']]['side'], k[r['part']]['side'])
            self.assertEqual(k[r['cap']]['side'], r['cap_face'])
        # DS-405 (2)-(4). Old: U2115 and U2316 returned, each with its open C2 rows (U2115 10, U2316 1). New: U2316
        # is seated (C1 and C2 met, U2307 a DS-340 row) and U2115 is the one returned part; every returned part has
        # both C1 rows met (same face <= 3.0 mm, or a recorded opposite-face row <= 3.0 mm in plane with a via), its
        # unmet rows equal the rows measured on the synced board, and the returned count equals the K1 list. Reason:
        # a C1 miss must not hide behind the returned flag (DS-405 (3)).
        measured = json.loads((ROOT / doc['source']['ds404_rows']).read_text())['rows']
        opposite = {(r['part'], r['cap']): r for r in rows}
        returned = {r['part']: r for r in doc['returned_alone']}
        self.assertEqual(sorted(returned), doc['k1_returned'])
        self.assertEqual(doc['k1_returned'], ['U2115'])
        self.assertEqual(doc['counts']['returned_alone'], len(doc['k1_returned']))
        for part, ret in returned.items():
            mine = [r for r in measured if r['ic'] == part]
            c1 = [r for r in mine if r['class'] == 'C1']
            self.assertEqual(len(c1), 2, part)
            for r in c1:
                self.assertLessEqual(r['distance_mm'], 3.0, (part, r['part']))
                if not r['same_face']:
                    o = opposite[(part, r['part'])]
                    self.assertEqual((o['in_plane_mm'], o['vias']), (r['distance_mm'], 1))
            unmet = sorted((r['part'], r['pin'], r['distance_mm']) for r in mine if r['distance_mm'] > r['cap_mm'])
            self.assertEqual(sorted((r['part'], r['pin'], r['distance_mm']) for r in ret['rows_open']), unmet)
            self.assertTrue(ret['gate_e_blocking'] and 'T6' in ret['remedy'])
        self.assertEqual(len(returned['U2115']['rows_open']), 10)
        seated = {c['part']: c for c in doc['compromises']}
        self.assertEqual({r['part'] for r in seated['U2316']['rows_met']}, {'C2345', 'C2346', 'RB2305'})
        u2307 = next(r for r in doc['ds340_rows'] if r['partner'] == 'U2316')
        self.assertEqual((u2307['part'], u2307['distance_mm'], u2307['ds340_bound_mm']), ('U2307', 46.312, 47.064))
        self.assertEqual(k['U2316']['side'], k['C2345']['side'])

    def test_ds404_jr_d4415_compromise(self):
        """DS-404 (2): JR D4415 on F.Cu at (275.725, 86.875), same-face term waived, 5.533 mm against 5.0 mm."""
        doc = json.loads((ROOT / 'design/partition/t5-jr-compromises.json').read_text())
        (c,) = doc['compromises']
        self.assertEqual((c['part'], c['partner'], c['distance_mm'], c['cap_mm'], c['face_rule_waived']),
                         ('D4415', 'U4448', 5.533, 5.0, True))
        pose = self.files['osc-jack-right']['poses']['D4415']
        self.assertEqual((pose['x_mm'], pose['y_mm'], pose['side']), (275.725, 86.875, 'F.Cu'))
        self.assertIn('F.Cu', json.loads((ROOT / 'design/partition/partition-input.json').read_text())['boards']['JR']['assembly_sides'])

    def test_jl_step_is_the_recorded_moves_file_plus_the_resited_connector(self):
        # DS-391 (2), DS-393 (3): exactly the parts in the recorded moves file plus the re-sited connectors (today
        # 24 parts and J700701), on JL only, at the poses of the oracle record that passed the JL CI gate.
        step = next(doc for _, _, doc in self.steps if doc['step'].startswith('T4 step 2'))
        src = step['source']
        self.assertEqual(hashlib.sha256((ROOT / src['path']).read_bytes()).hexdigest(), src['sha256'])
        self.assertEqual(hashlib.sha256((ROOT / src['record']).read_bytes()).hexdigest(), src['record_sha256'])
        moves = json.loads((ROOT / src['path']).read_text())
        self.assertEqual(list(step['boards']), ['osc-jack-left'])
        poses = step['boards']['osc-jack-left']
        self.assertEqual(set(poses), set(moves['moves']) | set(moves['absolute']))
        self.assertEqual((len(moves['moves']), sorted(moves['absolute'])), (24, ['J700701']))
        a = moves['absolute']['J700701']
        self.assertEqual(poses['J700701'], {'x_mm': round(a['x'] - 100, 4), 'y_mm': round(a['y'] - 50, 4),
                                            'side': a['side'], 'kicad_orientation_deg': a['rot']})
        base = self.rs.unseat(self.files['osc-jack-left'])['poses']
        flips = sorted(ref for ref, mv in moves['moves'].items() if mv['flip'])
        # the six face changes of the feasibility re-seat (records/feasibility.json faces_changed)
        self.assertEqual(flips, ['DH117', 'R3201', 'R3206', 'R3208', 'RB1406', 'RB1408'])
        for ref, mv in moves['moves'].items():
            # the move is the oracle's: displacement from the base pose; the face changes only where the moves file flips
            self.assertEqual(poses[ref]['side'] != base[ref]['side'], mv['flip'], ref)
            self.assertAlmostEqual(poses[ref]['x_mm'] - base[ref]['x_mm'], mv['dx'], places=3, msg=ref)
            self.assertAlmostEqual(poses[ref]['y_mm'] - base[ref]['y_mm'], mv['dy'], places=3, msg=ref)

    def test_unseat_and_reseat_round_trip(self):
        doc = pose_doc(poses={'R1': {'x_mm': 1.0, 'y_mm': 2.0, 'side': 'B.Cu', 'kicad_orientation_deg': 90.0},
                              'R2': {'x_mm': 3.0, 'y_mm': 4.0, 'side': 'F.Cu', 'kicad_orientation_deg': 0.0}})
        new = {'x_mm': 5.0, 'y_mm': 6.0, 'side': 'B.Cu', 'kicad_orientation_deg': 180.0}
        steps = [('s.json', '0' * 64, {'step': 's', 'decision': 'd', 'cause': 'c', 'boards': {'osc-test': {'R1': new}}})]
        out = self.rs.reseat(doc, 'osc-test', steps)
        self.assertEqual(out['poses']['R1'], new)
        self.assertEqual(out['poses']['R2'], doc['poses']['R2'])
        self.assertEqual(self.rs.unseat(out), doc)
        self.assertEqual(self.rs.reseat(out, 'osc-test', steps), out)
        bad = [('s.json', '0' * 64, {'step': 's', 'decision': 'd', 'cause': 'c', 'boards': {'osc-test': {'R9': new}}})]
        with self.assertRaisesRegex(ValueError, 'adds no reference'):
            self.rs.reseat(doc, 'osc-test', bad)

    def test_a_step_seats_only_a_listed_staged_part(self):
        """DS-401 (4): a step adds a reference only under seats, only a staged part, and unseat removes it again."""
        doc = pose_doc(poses={'R1': {'x_mm': 1.0, 'y_mm': 2.0, 'side': 'B.Cu', 'kicad_orientation_deg': 90.0}})
        new = {'x_mm': 5.0, 'y_mm': 6.0, 'side': 'B.Cu', 'kicad_orientation_deg': 180.0}
        step = lambda boards, seats: [('s.json', '0' * 64, {'step': 's', 'decision': 'd', 'cause': 'c', 'boards': boards, 'seats': seats})]  # noqa: E731
        good = step({'osc-test': {'R1': new, 'U9': new}}, {'osc-test': ['U9']})
        out = self.rs.reseat(doc, 'osc-test', good, seatable={'U9'})
        self.assertEqual(list(out['poses']), ['R1', 'U9'])
        self.assertEqual(out['reseated']['seated_refs'], ['U9'])
        self.assertEqual(out['reseated']['count'], 1)
        self.assertEqual(sorted(out['reseated']['replaced_poses']), ['R1'])
        self.assertEqual(self.rs.unseat(out), doc)
        self.assertEqual(self.rs.reseat(out, 'osc-test', good, seatable={'U9'}), out)
        with self.assertRaisesRegex(ValueError, 'not a staged S3 part'):
            self.rs.reseat(doc, 'osc-test', good, seatable=set())
        with self.assertRaisesRegex(ValueError, 'already has a pose'):
            self.rs.reseat(doc, 'osc-test', step({'osc-test': {'R1': new}}, {'osc-test': ['R1']}), seatable={'R1'})
        with self.assertRaisesRegex(ValueError, 'gives no pose'):
            self.rs.reseat(doc, 'osc-test', step({'osc-test': {'R1': new}}, {'osc-test': ['U9']}), seatable={'U9'})
        self.assertEqual(self.rs.staged_refs('osc-jack-right'), set())

    def test_staged_refs_is_the_k_block_poses_staged_list(self):
        from scripts.partition import k_block_poses as kb
        reloc = json.loads(kb.RELOCATION.read_text())
        self.assertEqual(sorted(self.rs.staged_refs('osc-core')), kb.staged(reloc))


class Applier(unittest.TestCase):
    def board(self):
        return FakeBoard([FakeFootprint('R1', 100.0, 50.0, FakePcbnew.F_Cu, 0.0),
                          FakeFootprint('R2', 110.0, 60.0, FakePcbnew.F_Cu, 90.0)])

    def state(self, board):
        return {fp.ref: (fp.pos, fp.layer, fp.angle) for fp in board.fps}

    POSES = {'R1': {'x_mm': 5.0, 'y_mm': 6.0, 'side': 'B.Cu', 'kicad_orientation_deg': 270.0},
             'R2': {'x_mm': 10.0, 'y_mm': 10.0, 'side': 'F.Cu', 'kicad_orientation_deg': 90.0}}

    def test_sets_face_position_and_angle(self):
        b = self.board()
        changed = rp.apply(b, self.POSES, FakePcbnew, vec, to_kicad)
        self.assertEqual(self.state(b)['R1'], ((105.0, 56.0), FakePcbnew.B_Cu, 270.0))
        self.assertEqual(changed, ['R1'])

    def test_angle_is_set_after_the_flip(self):
        b = self.board()
        rp.apply(b, {'R1': {'x_mm': 0.0, 'y_mm': 0.0, 'side': 'B.Cu', 'kicad_orientation_deg': 0.0}}, FakePcbnew, vec, to_kicad)
        self.assertEqual(self.state(b)['R1'][2], 0.0)

    def test_mutation_an_altered_pose_changes_the_output(self):
        base = self.board()
        rp.apply(base, self.POSES, FakePcbnew, vec, to_kicad)
        for field, value in (('x_mm', 5.5), ('y_mm', 6.25), ('side', 'F.Cu'), ('kicad_orientation_deg', 180.0)):
            poses = json.loads(json.dumps(self.POSES))
            poses['R1'][field] = value
            b = self.board()
            rp.apply(b, poses, FakePcbnew, vec, to_kicad)
            self.assertNotEqual(self.state(b)['R1'], self.state(base)['R1'], field)
            self.assertEqual(self.state(b)['R2'], self.state(base)['R2'], field)

    def test_a_pose_for_an_absent_footprint_stops(self):
        with self.assertRaisesRegex(ValueError, 'not on the board'):
            rp.apply(self.board(), {'R9': self.POSES['R1']}, FakePcbnew, vec, to_kicad)

    def test_sync_hook_runs_after_the_component_loop_and_before_the_holes(self):
        text = (ROOT / 'scripts/pcbgen/sync.py').read_text()
        hook = text.index('retained_placement.apply(board,retained,pcbnew,vec,to_kicad)')
        self.assertLess(text.index('owned_refs.add(c.ref)'), hook)
        self.assertLess(hook, text.index('# Drawing-defined NPTH mounting holes'))
        self.assertIn('retained_placement.check_refs(retained,refs,set(by_ref))', text)
        guard = text.index('if retained and (poses is not None or pose_rows):')
        self.assertLess(text.index('pose_rows=check_pose_refs('), guard)
        self.assertLess(guard, text.index('owned_refs.add(c.ref)'))


BOARD = '''(kicad_pcb
\t(footprint "Lib:R0603"
\t\t(layer "B.Cu")
\t\t(uuid "a")
\t\t(at 110.5 60.25 270)
\t\t(property "Reference" "R1"
\t\t)
\t)
\t(footprint "Lib:SW"
\t\t(layer "F.Cu")
\t\t(at 131.5 235)
\t\t(property "Reference" "SW1"
\t\t)
\t)
\t(footprint ""
\t\t(locked yes)
\t\t(layer "F.Cu")
\t\t(at 115.5 171)
\t\t(property "Reference" "MH_K-SUP-1"
\t\t)
\t)
)
'''


class Extractor(unittest.TestCase):
    def test_reads_poses_in_the_panel_frame_including_unnamed_footprints(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'b.kicad_pcb'
            p.write_text(BOARD)
            poses = ex.read_poses(p)
        self.assertEqual(poses['R1'], {'x_mm': 10.5, 'y_mm': 10.25, 'side': 'B.Cu', 'kicad_orientation_deg': 270.0,
                                       'footprint': 'Lib:R0603'})
        self.assertEqual(poses['SW1']['kicad_orientation_deg'], 0.0)
        self.assertIn('MH_K-SUP-1', poses)

    def test_extract_checks_hashes_and_leaves_out_holes_and_fixed_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 'target.kicad_pcb').write_text(BOARD)
            (tmp / 'source.kicad_pcb').write_text(BOARD.replace('110.5 60.25 270', '111.5 60.25 270'))
            h = lambda n: hashlib.sha256((tmp / n).read_bytes()).hexdigest()  # noqa: E731
            entry = {'target': {'path': 'target.kicad_pcb', 'sha256': h('target.kicad_pcb')},
                     'placement_source': {'path': 'source.kicad_pcb', 'sha256': h('source.kicad_pcb')}}
            fixed = {'SW1': {'ref': 'SW1', 'x_mm': 31.5, 'y_mm': 185.0, 'rot_deg': 180}}
            with mock.patch.object(ex, 'fixed_hardware', return_value=fixed):
                doc, record = ex.extract('osc-test', entry, tmp)
                self.assertEqual(sorted(doc['poses']), ['R1'])
                self.assertEqual(record['holes_left_out'], ['MH_K-SUP-1'])
                row = record['fixed_left_out'][0]
                self.assertEqual((row['ref'], row['xy_equal'], row['rotation_equal']), ('SW1', True, False))
                self.assertEqual(record['common_pose_differs'], ['R1'])
                entry['target']['sha256'] = '1' * 64
                with self.assertRaisesRegex(ValueError, 'SHA-256'):
                    ex.extract('osc-test', entry, tmp)

    def test_written_file_loads_with_the_applier_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 't.kicad_pcb').write_text(BOARD)
            h = hashlib.sha256((tmp / 't.kicad_pcb').read_bytes()).hexdigest()
            entry = {'target': {'path': 't.kicad_pcb', 'sha256': h}, 'placement_source': {'path': 't.kicad_pcb', 'sha256': h}}
            with mock.patch.object(ex, 'fixed_hardware', return_value={}):
                doc, _ = ex.extract('osc-test', entry, tmp)
            path = rp.default_path('osc-test', tmp)
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(doc))
            self.assertEqual(set(rp.load('osc-test', root=tmp)), {'R1', 'SW1'})

    def test_sources_name_the_ds350_targets(self):
        spec = json.loads(ex.SOURCES.read_text())
        self.assertEqual({k: v['target']['sha256'][:8] for k, v in spec['boards'].items()},
                         {'osc-core': '2d6ddeaa', 'osc-jack-left': '4035ce51', 'osc-jack-right': 'fb58d7d5',
                          'osc-control': 'e1a075eb'})
        self.assertEqual({k: v['placement_source']['sha256'][:8] for k, v in spec['boards'].items()},
                         {'osc-core': 'c12c1616', 'osc-jack-left': 'b219e112', 'osc-jack-right': 'ac724e99',
                          'osc-control': '40c306e1'})


if __name__ == '__main__':
    unittest.main()
