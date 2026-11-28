"""Pure data-based H4 framing tests, no sockets or applications."""
import struct
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'suite/scenarios/S05_academic'))
import s05
import s05_h4_selection as selection
import s05_h4_udp as udp
import s05_debug_active_session as session

class H4UDP(unittest.TestCase):
    def setUp(self):
        self.catalog=selection.scenario_catalog(s05,'S05_18fec52d77c2','MINIMAL')
        self.plan=selection.make_s05_plan(self.catalog,{'S_1':('DDB_1',),'Counter':('DDB_0',)},
                                          {'S_1':'trace','Counter':'monitor'})
        self.ids={('DDB_1','S_1'):12,('DDB_0','Counter'):13}
    def packet(self, forced=1001.0, counter=4, tail=b''):
        return (struct.pack('<IIQI',udp.MAGIC,1,555,2)
                + struct.pack('<IQI',12,100,8)+struct.pack('<d',forced)
                + struct.pack('<IQI',13,101,4)+struct.pack('<I',counter)+tail)
    def test_existing_h4_framing_float64_and_uint32(self):
        out=udp.decode_s05_udp(self.packet(),self.ids,self.catalog,self.plan)
        self.assertEqual(out['values'][('DDB_1','S_1')],(1001.0,))
        self.assertEqual(out['values'][('DDB_0','Counter')],(4,))
        self.assertFalse(out['scientific_pass_claimed'])
    def test_distinct_forced_phase(self):
        out=udp.decode_s05_udp(self.packet(forced=2001),self.ids,self.catalog,self.plan,
                               {('DDB_1','S_1'):2001})
        self.assertEqual(out['values'][('DDB_1','S_1')],(2001.0,))
        with self.assertRaises(session.ActiveError):
            udp.decode_s05_udp(self.packet(forced=2001),self.ids,self.catalog,self.plan)
    def test_truncation_unknown_id_bad_size_and_trailing_data(self):
        for sample in (self.packet()[:-1],self.packet()+b'extra',
                       self.packet()[:20]+struct.pack('<IQI',99,100,8)+self.packet()[36:],
                       self.packet()[:20]+struct.pack('<IQI',12,100,4)+self.packet()[36:]):
            with self.assertRaises(session.ActiveError):
                udp.decode_s05_udp(sample,self.ids,self.catalog,self.plan)
    def test_nonfinite_and_duplicate_selected_ids(self):
        with self.assertRaises(session.ActiveError):
            udp.decode_s05_udp(self.packet(forced=float('nan')),self.ids,self.catalog,self.plan)
        with self.assertRaises(session.ActiveError):
            udp.decode_s05_udp(self.packet(),{('DDB_1','S_1'):12,('DDB_0','Counter'):12},
                               self.catalog,self.plan)

if __name__=='__main__': unittest.main()
