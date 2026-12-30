import unittest, tempfile, json, io
from unittest.mock import patch
from pathlib import Path
from zipfile import ZipFile
import agent, server
class BidPilot(unittest.TestCase):
 def setUp(self):
    self.state=server.blank()
    self.t=agent.make_doc("tender-example.txt",(agent.ROOT/"examples/tender-fictional.txt").read_bytes(),"tender")
    self.e=agent.make_doc("evidence-example.txt",(agent.ROOT/"examples/evidence-fictional.txt").read_bytes(),"evidence")
    self.state["docs"]=[self.t,self.e]
 def test_agent_generates_clauses_and_tasks(self):
    report=agent.analyze(self.state)
    self.assertGreaterEqual(len(report["requirements"]),5)
    self.assertTrue(report["tasks"])
    self.assertTrue(report["deadline_candidates"])
    self.assertNotIn("confirmed",report["totals"])
 def test_no_false_eligibility(self):
    r=agent.analyze(self.state)
    row=next(x for x in r["requirements"] if "turnover" in x["categories"])
    self.assertEqual(row["status"],"review")
    self.assertIn("50 lakh",row["quote"])
    self.assertTrue(any("30 lakh" in e["quote"] for e in row["evidence"]))
    self.assertTrue(any(x["kind"]=="potential shortfall" for x in row["signals"]))
 def test_review_and_invalidation(self):
    r=agent.analyze(self.state);row=next(q for q in r["requirements"] if q["evidence"])
    with self.assertRaises(ValueError):server.approve(self.state,{"id":row["id"],"fingerprint":row["fingerprint"],"status":"confirmed","note":""})
    server.approve(self.state,{"id":row["id"],"fingerprint":row["fingerprint"],"status":"confirmed","note":"Owner checked actual supporting proof","selected":[row["evidence"][0]["sha"]]})
    self.assertEqual(agent.analyze(self.state)["totals"]["confirmed"],1)
    self.state["docs"]=[self.t]; rr=agent.analyze(self.state)
    self.assertNotIn("confirmed",rr["totals"])
    self.assertTrue(any(q["changed"] for q in rr["requirements"]))
 def test_pack_omits_unapproved_evidence(self):
    agent.analyze(self.state)
    with ZipFile(io.BytesIO(agent.pack(self.state))) as z:
      self.assertIn("REVIEW-FIRST.md",z.namelist())
      self.assertFalse(any(p.startswith("reviewed-candidates/") for p in z.namelist()))
 def test_invalid_file(self):
    with self.assertRaises(ValueError):agent.make_doc("x.pdf",b"not a PDF","tender")
    with self.assertRaises(ValueError):agent.make_doc("x.exe",b"abc","tender")
 def test_connector_missing_does_not_fake_sync(self):
    with patch("agent.gateway",side_effect=RuntimeError("not linked")):
      self.state["folder"]="123"; before=list(self.state["docs"])
      with self.assertRaises(RuntimeError):server.sync(self.state)
      self.assertEqual(self.state["docs"],before)
 def test_box_adapter_validates_scope(self):
    with self.assertRaises(ValueError):agent.fetch_box("0")
    listing={"total_count":1,"entries":[{"type":"file","name":"tender-test.txt","id":"1","size":30}]}
    with patch("agent.gateway",return_value="http://sprite.internal/v1/gateway/box/test"), patch("agent.request",side_effect=[json.dumps(listing).encode(),b"The bidder must submit valid GST evidence."]) as req:
      docs,w=agent.fetch_box("42")
      self.assertFalse(w);self.assertEqual(docs[0]["source"],"box:1");self.assertIn("/2.0/folders/42/items",req.call_args_list[0].args[0])
 def test_github_adapter_and_scope(self):
    with self.assertRaises(ValueError):agent.fetch_github("user/repo")
    with self.assertRaises(ValueError):agent.fetch_github("user/repo/../private")
    listing=[{"name":"tender-example.txt","type":"file","size":50}]
    with patch("agent.gateway",return_value="http://sprite.internal/v1/gateway/github/test"), patch("agent.request",side_effect=[json.dumps(listing).encode(),b"The bidder must possess GST registration."]) as req:
      docs,w=agent.fetch_github("user/repo/tenders")
      self.assertFalse(w);self.assertEqual(docs[0]["source"],"github:user/repo/tenders/tender-example.txt")
      self.assertIn("/repos/user/repo/contents/tenders",req.call_args_list[0].args[0])
 def test_ai_failure_falls_back_honestly(self):
    self.state["model"]="openrouter/free"
    with patch("agent.ai_extract",side_effect=RuntimeError("no connector")):
      r=agent.analyze(self.state);self.assertEqual(r["mode"],"Local evidence engine")
      self.assertTrue(any("AI connector unavailable" in x for x in r["notices"]))
 def test_real_pdf_if_present(self):
    path=Path("/tmp/bidpilot-sci.pdf")
    if not path.exists():self.skipTest("download public source separately")
    d=agent.make_doc("official.pdf",path.read_bytes(),"tender")
    rows=agent.extract(d)
    self.assertTrue(any(r["page"]==10 and "50.00 Lakhs" in r["quote"] for r in rows))
    self.assertTrue(any("20,000 reams" in r["quote"] for r in rows))
if __name__=="__main__":unittest.main()
