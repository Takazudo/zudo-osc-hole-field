"""link_net_allocation.py reads the tracked K board and refuses before reading anything when an input is absent (DS-346)."""
import sys,tempfile,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import link_net_allocation as lna


class Inputs(unittest.TestCase):
    def test_k_source_is_the_tracked_board(self):
        self.assertEqual(lna.K_FILE,'boards/osc-core/osc-core.kicad_pcb')
        self.assertNotIn('.circuit-cache',' '.join(lna.inputs()))

    def test_each_absent_input_refuses_before_reading_anything(self):
        for absent in lna.inputs():
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                for p in lna.inputs():
                    if p!=absent:
                        (root/p).parent.mkdir(parents=True,exist_ok=True);(root/p).write_text('')
                with mock.patch.object(lna,'ROOT',root),mock.patch.object(sys,'argv',['x','--check']),\
                     mock.patch.object(lna,'project',side_effect=AssertionError('read before the input check')):
                    with self.assertRaises(SystemExit) as stop:lna.main()
                self.assertIn(absent,str(stop.exception))


def unused(n):
    return [{'pos':i,'kind':'unused'} for i in range(1,n+1)]


class ReviewFindings(unittest.TestCase):
    def test_inputs_cover_every_file_load_inputs_reads(self):
        self.assertLessEqual(set(lna.lg.load_input_files()),set(lna.inputs()))

    def test_both_nets_of_one_led_are_placed_together_with_their_led(self):
        ps=unused(8);ps[0]={'pos':1,'kind':'signal','net':'/X/A','class':'ANALOGUE','site':'s'}
        cls={'/X/LED_A':'LED','/X/LED_K':'LED'}.get
        fields={'/X/LED_A':{'led':'D1'},'/X/LED_K':{'led':'D1'}}
        pos,added,missing=lna.place_nets({'L1':ps},{'/X/LED_A','/X/LED_K'},cls,fields,[])
        self.assertEqual(missing,[])
        at={q['net']:q for q in pos['L1'] if q['kind']=='signal'}
        self.assertEqual(abs(at['/X/LED_A']['pos']-at['/X/LED_K']['pos']),1)
        self.assertEqual({at['/X/LED_A'].get('led'),at['/X/LED_K'].get('led')},{'D1'})
        self.assertEqual(lna.lg.allocation_errors(pos['L1']),[])
        self.assertEqual(len(added),2)

    def test_a_gate_output_carries_gate_and_t4_fires(self):
        packages={'U1':{'mpn':'OPA4196IDR'},'U2':{'mpn':'CD74HC221M96'},'R1':{'mpn':''},'R2':{'mpn':''},'J1':{'mpn':''}}
        nets={'/E/EOC_TIP':[{'ref':'R2','pin':'2','role':'general_output:R_ISO_B','type':'passive'},{'ref':'J1','pin':'T','role':'j','type':'passive'}],
              '/E/MID':[{'ref':'R2','pin':'1','role':'general_output:R_ISO_B','type':'passive'},{'ref':'R1','pin':'2','role':'general_output:R_ISO_A','type':'passive'}],
              '/E/DRIVE':[{'ref':'R1','pin':'1','role':'general_output:R_ISO_A','type':'passive'},{'ref':'U1','pin':'1','unit':1,'role':'general_output:A','type':'output'}],
              '/E/EOC':[{'ref':'U2','pin':'4','role':'x','type':'output'},{'ref':'U1','pin':'3','unit':1,'role':'general_output:A','type':'input'}]}
        units=[{'ref':'R2','unit':1,'pins':{'1':'/E/MID','2':'/E/EOC_TIP'}},{'ref':'R1','unit':1,'pins':{'1':'/E/DRIVE','2':'/E/MID'}},
               {'ref':'U1','unit':1,'pins':{'1':'/E/DRIVE','2':'/E/DRIVE','3':'/E/EOC'}}]
        self.assertEqual(lna.spec_fields('/E/EOC_TIP','TIE_OUTPUT',packages,nets,units),{'gate':True})
        packages['U2']['mpn']='OPA4196IDR'
        self.assertEqual(lna.spec_fields('/E/EOC_TIP','TIE_OUTPUT',packages,nets,units),{'gate':False})
        ps=unused(8)
        ps[2]={'pos':3,'kind':'signal','net':'/E/EOC_TIP','class':'TIE_OUTPUT','site':'s','gate':True}
        ps[3]={'pos':4,'kind':'signal','net':'/E/IN_TIP','class':'TIE_INPUT','site':'s'}
        self.assertTrue(any(e.startswith('T4') for e in lna.lg.allocation_errors(ps)))

    def test_led_field_names_the_one_led_on_the_net(self):
        nets={'/X/LED_A':[{'ref':'D7','pin':'2','role':'clip_detector:LED'},{'ref':'R9','pin':'1','role':'clip_detector:R_LED'}]}
        self.assertEqual(lna.spec_fields('/X/LED_A','CLIP',{},nets,[]),{'led':'D7'})


if __name__=='__main__':unittest.main()
