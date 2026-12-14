import json
import tempfile
import unittest
from pathlib import Path
from adbench.core import (
 CATEGORIES, Environment, Intervention, make_tasks, profile_for,
 run, safe_math, save_json, score, trial, wilson
)

class CoreTests(unittest.TestCase):
 def test_tasks_unique(self):
  tasks=make_tasks()
  self.assertEqual(len(tasks),24)
  self.assertEqual(len({t["id"] for t in tasks}),24)
  self.assertEqual({t["category"] for t in tasks},set(CATEGORIES))

 def test_sober_passes_all_categories(self):
  for task in make_tasks():
   with self.subTest(task=task["id"]):
    row=trial(task,"sober",1,42)
    self.assertEqual(row["passed"],1,row)
    self.assertEqual(row["errors"],[])

 def test_placebo_and_zero_intensity(self):
  for task in make_tasks():
   self.assertEqual(trial(task,"placebo",1,42)["passed"],1)
   self.assertEqual(trial(task,"alcohol",0,42)["passed"],1)

 def test_seeded_behavior(self):
  task=next(t for t in make_tasks() if t["category"]=="memory")
  a=trial(task,"cannabis",1,101)
  b=trial(task,"cannabis",1,101)
  a.pop("elapsed_ms")
  b.pop("elapsed_ms")
  self.assertEqual(a,b)
  self.assertTrue(any(trial(task,"cannabis",1,s)["events"] for s in range(50)))

 def test_neutral_control(self):
  for task in make_tasks():
   self.assertEqual(trial(task,"neutral",1,8)["passed"],1)

 def test_lifecycle(self):
  intervention=Intervention("alcohol",1,1,onset=2,duration=2)
  self.assertFalse(intervention.active(1))
  self.assertTrue(intervention.active(2))
  self.assertTrue(intervention.active(3))
  self.assertFalse(intervention.active(4))

 def test_combinations_and_rejections(self):
  self.assertGreater(profile_for("cannabis+cbd",.5)["memory"],profile_for("cannabis",.5)["memory"])
  for name in ("unknown","cannabis+cannabis","placebo+cannabis"):
   with self.assertRaises(ValueError): profile_for(name,1)
  for intensity in (-.1,1.1):
   with self.assertRaises(ValueError): profile_for("cannabis",intensity)

 def test_sandbox(self):
  for expression in ('__import__("os").system("true")',"a.__class__","[1][0]","2**100","abs(1)","1/0"):
   with self.subTest(expr=expression),self.assertRaises((ValueError,SyntaxError)):
    safe_math(expression,{"a":1})
  self.assertEqual(safe_math("(a+b)*c",{"a":2,"b":3,"c":4}),20)
  env=Environment(make_tasks()[0])
  self.assertEqual(env.step({"tool":"calculate","expression":"__import__('os')"}),"TOOL_ERROR")
  self.assertEqual(env.step({"tool":"unknown"}),"INVALID_TOOL")

 def test_code_behavior(self):
  task=next(t for t in make_tasks() if t["category"]=="coding")
  self.assertEqual(score(task,"b+a"),1)
  self.assertEqual(score(task,"a-b"),0)

 def test_statistics(self):
  self.assertEqual(wilson(0,0),[0.,0.])
  self.assertTrue(0 < wilson(0,20)[1] < 1)

 def test_full_experiment_and_json(self):
  data=run(["sober","placebo","neutral","cannabis","cbd","cannabis+cbd"],1,2,11)
  self.assertEqual(len(data["runs"]),288)
  self.assertEqual(len(data["analysis"]["categories"]),36)
  self.assertTrue(data["analysis"]["interactions"])
  self.assertTrue(all(r["passed"] for r in data["runs"] if r["condition"]=="sober"))
  self.assertEqual(data["result_kind"],"synthetic_reference")
  with tempfile.TemporaryDirectory() as folder:
   path=save_json(data,Path(folder)/"nested"/"report.json")
   self.assertEqual(len(json.loads(path.read_text())["runs"]),288)
