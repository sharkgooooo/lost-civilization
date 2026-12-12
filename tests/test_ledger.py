"""Run python3 -B -m unittest discover -s tests -v from repository root."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from scenario import lc, start, world, observe, link, finish


class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "one"
        self.b = observe(start())
        self.tip = lc.save(self.b, self.path)

    def reject(self, **kw):
        old = lc.digest(self.b)
        with self.assertRaises(lc.Invalid):
            lc.step(self.b, "操作", kw.pop("day", 3), **kw)
        self.assertEqual(old, lc.digest(self.b))

    def mutate(self, change):
        k = world()
        change(k)
        with self.assertRaises(lc.Invalid):
            lc.new(k, "测试")

    def test_01_lock(self):
        self.b["core"]["events"]["F1"]["what"] = "更换起源"
        with self.assertRaises(lc.Invalid):
            lc.validate(self.b)

    def test_02_opposite_claim(self):
        other = observe(start(), "这里从未发生火灾")
        self.assertEqual(self.b["lock"], other["lock"])
        self.assertEqual(self.b["log"][-1]["public"], other["log"][-1]["public"])
        self.assertNotEqual(self.b["tip"], other["tip"])

    def test_03_ghost(self):
        self.reject(facts={"Z":"物证"}, links={"Z":link("X","photo")})

    def test_04_no_source(self):
        self.reject(facts={"Z":"无出处"})

    def test_05_anachronism(self):
        self.mutate(lambda k:k["sources"]["S1"].update(formed=120))

    def test_06_cycle(self):
        self.mutate(lambda k:k["events"]["F1"].update(parents=["F4"]))

    def test_07_future_cause(self):
        self.mutate(lambda k:k["events"]["F1"].update(end=38))

    def test_08_lexicon(self):
        self.b["core"]["civs"]["C1"]["writing"]["lex"]["N"] = "篡改"
        with self.assertRaises(lc.Invalid):
            lc.validate(self.b)

    def test_09_unknown_token(self):
        self.mutate(lambda k:k["civs"]["C1"]["writing"]["texts"]["X1"]["tokens"].append("XYZ"))

    def test_10_method(self):
        self.reject(facts={"Z":"读数"},links={"Z":link("S1","invalid")})

    def test_11_key(self):
        self.reject(facts={"Z":"改写读数"},links={"Z":link("S1","photo")})

    def test_12_id(self):
        self.reject(facts={"E1":"复用编号"},links={"E1":link("S1","section")})

    def test_13_time(self):
        self.reject(day=1)

    def test_14_funds(self):
        self.reject(cost=24)

    def test_15_consumption(self):
        self.b = lc.step(self.b,"取样",3,facts={"E2":"余量耗尽"},links={"E2":link("S1","sample",2)})
        self.reject(facts={"Z":"再次取样"},links={"Z":link("S1","sample",1,"new")})

    def test_16_future_award(self):
        self.reject(award=dict(id="G",amount=9,due=8))

    def test_17_double_award(self):
        award = dict(id="G",amount=9,due=3)
        self.b = lc.step(self.b,"入账",3,award=award)
        self.reject(award=award)

    def test_18_gap_domain(self):
        self.reject(add={"edge":"秘道"})

    def test_19_fixed_gap(self):
        self.b = lc.step(self.b,"补色",3,add={"edge":"浅灰"})
        self.reject(add={"edge":"灰白"})

    def test_20_projection(self):
        data = lc.raw(lc.view(finish(self.b))).decode()
        for word in ["fixed-test-only","修灶倒灰","东沟淤浅","S1.photo","私有","X3","甲收粟"]:
            self.assertNotIn(word,data)

    def test_21_public_edit(self):
        p = self.path/"field.json"
        p.write_bytes(p.read_bytes().replace(b'"funds":23',b'"funds":90'))
        with self.assertRaises(lc.Invalid):
            lc.restore(self.path)

    def test_22_missing(self):
        (self.path/"sealed.lc").unlink()
        with self.assertRaises(lc.Invalid):
            lc.restore(self.path)

    def test_23_mix(self):
        p = self.path.parent/"two"
        lc.save(finish(self.b),p)
        (p/"sealed.lc").write_bytes((self.path/"sealed.lc").read_bytes())
        with self.assertRaises(lc.Invalid):
            lc.restore(p)

    def test_24_cut(self):
        p = self.path/"sealed.lc"
        p.write_bytes(p.read_bytes()[:-8])
        with self.assertRaises(lc.Invalid):
            lc.restore(self.path)

    def test_25_anchor(self):
        with self.assertRaises(lc.Invalid):
            lc.restore(self.path,finish(self.b)["tip"])

    def test_26_replay(self):
        self.assertEqual(finish(self.b),finish(lc.restore(self.path,self.tip)))

    def test_27_process(self):
        r = subprocess.run([sys.executable,"-B",lc.__file__,str(self.path),"--tip",self.tip],
                           check=True,capture_output=True)
        self.assertEqual(lc.unpack(r.stdout),lc.view(self.b,True))

    def test_28_log_edit(self):
        self.b["log"][0]["private"]["state"]["queue"] = "虚构发现"
        with self.assertRaises(lc.Invalid):
            lc.validate(self.b)

    def test_29_no_reroll(self):
        self.assertEqual(lc.roll(self.b,"S1.1"),lc.roll(finish(self.b),"S1.1"))

    def test_30_long(self):
        b = self.b
        for i in range(120):
            b = lc.step(b,"仅观察",3+i,notes={"notices":["无公开变化"]})
        p = self.path.parent/"long"
        self.assertEqual(lc.restore(p,lc.save(b,p)),b)

    def test_31_fantasy(self):
        self.mutate(lambda k:k.update(fantasy={"effect":"万能"}))

    def test_32_unchanged(self):
        with self.assertRaises(FileExistsError):
            lc.save(finish(self.b),self.path)
        self.assertEqual(self.b,lc.restore(self.path,self.tip))

    def test_33_unwritten(self):
        k=world()
        k["civs"]["C1"]["writing"]=None
        for x in ["S2","S3","S4"]:
            del k["sources"][x]
        lc.validate(lc.new(k,"无文字"))

    def test_34_hidden_note_key(self):
        self.reject(notes={"secret":"未公开"})

    def test_35_stale_version(self):
        p=self.path/"sealed.lc"
        p.write_bytes(b"LC2."+p.read_bytes()[4:])
        with self.assertRaises(lc.Invalid):
            lc.restore(self.path)

    def test_36_transcription(self):
        self.reject(facts={"Z":"A M II K T"},links={"Z":link("S2","facsimile")})

    def test_37_exact_copy(self):
        b=lc.step(self.b,"摹本",6,facts={"Z":"A M II K S"},links={"Z":link("S2","facsimile")})
        self.assertEqual(b["lock"],self.b["lock"])

    def test_38_disjoint(self):
        b=lc.step(self.b,"交换观点",2,notes={"hypotheses":["H1 挑战","H2 保留"]})
        self.assertEqual(lc.validate(b),lc.validate(self.b))
        self.assertEqual(b["lock"],self.b["lock"])
