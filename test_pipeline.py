import unittest,tempfile
from pipeline import *
class PipelineTests(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            results,q,logs=run(d)
            self.assertEqual(len(results),3)
            self.assertEqual(len(q),1)
            for r in results:
                self.assertTrue(r["after"]["diff"])
                self.assertEqual([x["module"] for x in r["before"]["timeline"]],[x["module"] for x in r["after"]["timeline"]])
                seen=set()
                for row in r["after"]["timeline"]:
                    self.assertTrue(set(row["requires"])<=seen)
                    seen.add(row["module"])
    def test_leakage(self):
        r=load("cases.json")[0];r["available_at"]="2027-01-01"
        with self.assertRaises(ValueError):features(r)
    def test_fairness_and_skew(self):
        r=load("cases.json")[0];f=features(r)
        self.assertEqual(f,features(r))
        r["hours"]=1.5;r["shift"]="rotational"
        self.assertEqual(f["gaps"],features(r)["gaps"])
    def test_quarantine(self):
        self.assertTrue(validate(load("cases.json")[-1]))
        self.assertEqual(scrub("fake@example.com"),"[REDACTED]")
if __name__=="__main__":unittest.main()
