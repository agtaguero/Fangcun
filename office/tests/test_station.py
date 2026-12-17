"""Station integration tests run exclusively in private temporary directories."""
import io
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import unittest
from datetime import datetime
from unittest.mock import patch

import engine
import station
import station_files as fs
import station_rules as rules


def payload(**overrides):
    cfg = dict(name="文本整理", enabled=True, mode="single", pattern="*.txt",
               right_pattern="", trigger="manual", time="09:00", weekday=0,
               steps=[{"id":"file_lines"}])
    cfg.update(overrides)
    return cfg


def copy_worker(root, names, steps):
    path = root / "output.txt"
    path.write_bytes(b"|".join((root/"input"/name).read_bytes() for name in names))
    return path


class StationCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.root = self.base / "工作站"
        self.clock = datetime(2026, 5, 3, 8, 59, 0)
        self.s = self.instance()
        self.s.start()

    def instance(self):
        service = station.Station(self.root, poll_seconds=0.025, stable_seconds=0.06,
                                  retry_seconds=(0.03,0.05), clock=lambda:self.clock)
        self.addCleanup(service.stop)
        return service

    def wait(self, predicate, timeout=10):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            snap = self.s.snapshot()
            if predicate(snap):
                return snap
            time.sleep(.025)
        self.fail(f"Timed out: {self.s.snapshot()}")

    def finished(self, total=1):
        state = self.wait(lambda s: len(s["jobs"]) == total and all(
            j["status"] in ("succeeded","failed","skipped") for j in s["jobs"]))
        return state["jobs"][0]

    def setup_rule(self, **kw):
        rule = self.s.save(payload(**kw))
        return rule["id"],Path(rule["inbox"]),Path(rule["outbox"])

    def restart(self):
        self.s.stop()
        self.s = self.instance()
        self.s.start()

    def test_lazy_creation_and_invalid_rules_have_no_side_effects(self):
        self.assertFalse(self.root.exists())
        self.assertFalse(self.s.snapshot()["jobs"])
        invalid = [
            dict(pattern=s) for s in ("", "**", "../*.txt", "*.txt/xx", "a\\*.csv",
                                     "abc?.*", "abc[x]*", "a*b*c")
        ]
        invalid += [dict(mode="pair",right_pattern="*.txt"),dict(steps=[]),
                    dict(id="missing"),dict(id="../foreign"),dict(mode="invalid"),
                    dict(weekday=7),dict(enabled=1),dict(trigger="hourly"),
                    dict(time="24:00"),dict(steps=[{"id":"sheet_reconcile"}])]
        for values in invalid:
            with self.subTest(values=values),self.assertRaises(ValueError):
                self.s.save(payload(**values))
        for func in (self.s.scan,self.s.retry,self.s.archive,self.s.result):
            with self.assertRaises(ValueError):
                func("../bad")
        self.assertFalse(self.root.exists())

    def test_real_worker_permissions_archive_and_stable_download(self):
        rid, inbox, outbox = self.setup_rule(enabled=False)
        raw = b" left \nleft\n\nright\n"
        original = inbox / "工作文件.txt"
        original.write_bytes(raw)
        stamp = original.stat().st_mtime_ns
        self.s.scan(rid)
        job = self.finished()
        self.assertEqual(job["status"],"succeeded",job)
        self.assertEqual(job["attempts"],1)
        result = self.s.result(job["id"])
        self.assertEqual(result.parent,outbox)
        self.assertEqual(result.read_bytes(),b"left\nright\n")
        self.assertEqual(original.read_bytes(),raw)
        self.assertEqual(original.stat().st_mtime_ns,stamp)
        for path in (inbox,outbox,self.root,inbox.parent,self.root/station.QUEUE_DIR):
            self.assertEqual(path.stat().st_mode & 0o777,0o700)
        for path in (result,self.root/station.DATABASE):
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
        self.s.archive(rid)
        self.restart()
        self.assertEqual(self.s.snapshot()["rules"],[])
        self.assertIn(job["id"],[j["id"] for j in self.s.snapshot()["jobs"]])
        self.assertTrue(original.exists())
        stream,name = self.s.open_result(job["id"])
        self.assertEqual(name,result.name)
        with stream:
            result.rename(outbox/"moved")
            result.symlink_to(original)
            self.assertEqual(stream.read(),b"left\nright\n")
        with self.assertRaises(ValueError):
            self.s.open_result(job["id"])
        with self.assertRaises(ValueError):
            self.s.scan(rid)

    def test_real_reconcile_exact_pair_and_single_side_change(self):
        import openpyxl
        rid, inbox, outbox = self.setup_rule(
            pattern="甲方-*.csv",right_pattern="乙方-*.csv",mode="pair",trigger="watch",
            steps=[{"id":"sheet_reconcile","options":{"left_amount":"金额","trace":True}}])
        left = inbox/"甲方-A.csv"
        left.write_text("单号,金额\n订单1,100\n",encoding="utf-8-sig")
        (inbox/"乙方-B.csv").write_text("单号,金额\n订单1,100\n",encoding="utf-8-sig")
        self.wait(lambda x:x["rules"][0]["pending"]==2)
        self.assertFalse(self.s.snapshot()["jobs"])
        right=inbox/"乙方-A.csv"
        right.write_text("单号,金额\n订单1,25\n",encoding="utf-8-sig")
        job = self.finished()
        self.assertEqual(job["status"],"succeeded",job)
        self.assertEqual(job["files"],[left.name,right.name])
        self.assertEqual(self.s.snapshot()["rules"][0]["pending"],1)
        wb = openpyxl.load_workbook(self.s.result(job["id"]),read_only=True,data_only=True)
        try:
            self.assertIn("异常定位",wb.sheetnames)
            rows = list(wb["对账概览"].values)
            self.assertTrue(any("75" in str(row) for row in rows),rows)
        finally:
            wb.close()
        right.write_text("单号,金额\n订单1,55\n",encoding="utf-8-sig")
        held = self.wait(lambda s:any("仅一侧更新" in e["message"] for e in s["logs"]))
        self.assertEqual(held["rules"][0]["pending"],3)
        self.assertEqual(len(held["jobs"]),1)
        self.s.scan(rid)  # explicit confirmation of the current two versions
        second = self.finished(2)
        self.assertEqual(second["status"],"succeeded",second)
        self.assertEqual(len(list(outbox.iterdir())),2)
        self.assertNotEqual(second["result"],job["result"])

    def real_pair(self, trigger="watch"):
        return self.setup_rule(
            pattern="left-*.csv",right_pattern="right-*.csv",mode="pair",trigger=trigger,
            steps=[{"id":"sheet_reconcile","options":{"left_amount":"金额","trace":True}}])

    @staticmethod
    def bill(box,side,batch,amount):
        (box/f"{side}-{batch}.csv").write_text(f"单号,金额\nA01,{amount}\n",encoding="utf-8-sig")

    def test_real_pair_batch_identity_and_delayed_counterpart(self):
        rid,box,out=self.real_pair()
        for n in ("2026-01","2026-02"):
            self.bill(box,"left",n,100)
            self.bill(box,"right",n,90)
        self.finished(2)
        jobs=self.s.snapshot()["jobs"]
        self.assertTrue(all(j["status"]=="succeeded" for j in jobs),jobs)
        self.assertEqual({j["files"][0] for j in jobs},{"left-2026-01.csv","left-2026-02.csv"})
        self.bill(box,"left","2026-02",125)
        state=self.wait(lambda s:any("仅一侧更新" in e["message"] for e in s["logs"]))
        self.assertEqual(state["rules"][0]["pending"],2)
        self.assertEqual(len(state["jobs"]),2)
        self.restart()
        time.sleep(.25)
        self.assertEqual(len(self.s.snapshot()["jobs"]),2)
        self.bill(box,"right","2026-02",120)
        third=self.finished(3)
        self.assertEqual(third["status"],"succeeded",third)
        self.assertEqual(third["files"],["left-2026-02.csv","right-2026-02.csv"])
        self.assertEqual(len(list(out.iterdir())),3)
        self.assertEqual(self.s.snapshot()["rules"][0]["pending"],0)

    def test_real_scheduled_corrections_wait_without_running_other_batches(self):
        rid,box,_=self.real_pair(trigger="weekly")
        self.bill(box,"left","A",100)
        self.bill(box,"right","A",90)
        self.clock=datetime(2026,5,4,9,0)
        self.assertEqual(self.finished()["status"],"succeeded")
        self.bill(box,"left","A",151)
        self.clock=datetime(2026,5,11,9,0)
        self.wait(lambda s:any("仅一侧更新" in e["message"] for e in s["logs"]))
        self.restart()
        self.bill(box,"left","B",456)
        self.bill(box,"right","B",420)
        self.bill(box,"right","A",136)
        job=self.finished(2)
        self.assertEqual(job["files"],["left-A.csv","right-A.csv"])
        self.assertEqual(job["status"],"succeeded")
        time.sleep(.2)
        self.assertEqual(len(self.s.snapshot()["jobs"]),2)

    def test_real_daily_request_survives_rename_during_settling(self):
        self.s.stable=.25
        rid,box,_=self.setup_rule(trigger="daily")
        (box/"bill.txt").write_text(" A \nA\n")
        self.clock=datetime(2026,5,4,9,0)
        self.wait(lambda s:s["rules"][0]["pending"]==1 and not s["jobs"])
        self.s.save(payload(id=rid,trigger="daily",name="新名称"))
        job=self.finished()
        self.assertEqual(job["status"],"succeeded")
        self.assertEqual(job["rule_name"],"新名称")
        self.assertEqual(self.s.result(job["id"]).read_text(),"A\n")
        self.assertEqual(sum("定时触发" in e["message"] for e in self.s.snapshot()["logs"]),1)

    @patch.object(engine,"execute",side_effect=copy_worker)
    def test_poll_settle_content_dedup_flow_and_name_changes(self,execute):
        rid,box,_ = self.setup_rule(trigger="watch")
        source=box/"left.txt"
        source.write_bytes(b"partial")
        self.wait(lambda s:s["rules"][0]["pending"]==1)
        source.write_bytes(b"finished")
        job=self.finished()
        self.assertEqual(self.s.result(job["id"]).read_bytes(),b"finished")
        (box/"copy.txt").write_bytes(b"finished")
        self.wait(lambda s:s["rules"][0]["pending"]==0)
        self.s.toggle(rid,False)
        self.s.scan(rid)
        self.wait(lambda s:any("跳过重复 2 项" in log["message"] for log in s["logs"]))
        self.assertEqual(execute.call_count,1)
        edited = self.s.save(payload(id=rid,name="改名",steps=[{"id":"file_inventory"}]))
        self.assertEqual(Path(edited["inbox"]),box)
        self.s.scan(rid)
        self.finished(2)
        self.assertEqual(execute.call_count,2)

    @patch.object(engine,"execute",side_effect=copy_worker)
    def test_batch_is_all_current_files_and_order_is_stable(self,execute):
        rid,box,_ = self.setup_rule(mode="batch",trigger="watch",steps=[{"id":"file_merge"}])
        (box/"b.txt").write_bytes(b"b")
        (box/"a.txt").write_bytes(b"a")
        (box/".ignored.txt").write_bytes(b"x")
        (box/"~$lock.txt").write_bytes(b"x")
        first=self.finished()
        self.assertEqual(first["files"],["a.txt","b.txt"])
        (box/"z.txt").write_bytes(b"z")
        second=self.finished(2)
        self.assertEqual(self.s.result(second["id"]).read_bytes(),b"a|b|z")
        (box/"z.txt").unlink()
        self.s.scan(rid)
        self.wait(lambda s:any("跳过重复 1 项" in log["message"] for log in s["logs"]))
        self.assertEqual(execute.call_count,2)

    @patch.object(engine,"execute",side_effect=copy_worker)
    def test_daily_weekly_and_restart_do_not_double_fire(self,execute):
        daily,dbox,_ = self.setup_rule(trigger="daily")
        weekly,wbox,_ = self.setup_rule(trigger="weekly",weekday=0)
        (dbox/"d.txt").write_bytes(b"d")
        (wbox/"w.txt").write_bytes(b"w")
        time.sleep(.2)
        self.assertEqual(execute.call_count,0)
        self.clock=datetime(2026,5,3,9,30)
        self.assertEqual(self.finished()["rule_id"],daily)
        (dbox/"d2.txt").write_bytes(b"d2")
        self.restart()
        time.sleep(.2)
        self.assertEqual(execute.call_count,1)
        self.clock=datetime(2026,5,4,10,0)
        self.finished(3)
        current=self.s.snapshot()
        self.assertEqual(sum(j["rule_id"]==weekly for j in current["jobs"]),1)
        self.assertEqual(execute.call_count,3)

    @patch.object(engine,"execute",side_effect=ValueError("临时错误"))
    def test_retry_exact_snapshot_even_if_original_changes(self,execute):
        rid,box,_ = self.setup_rule()
        path=box/"item.txt"
        path.write_bytes(b"old")
        self.s.scan(rid)
        job=self.finished()
        self.assertEqual((job["status"],job["attempts"]),("failed",3))
        self.assertIn("临时错误",job["error"])
        path.write_bytes(b"new")
        self.restart()
        execute.side_effect=copy_worker
        self.s.retry(job["id"])
        retried=self.finished()
        self.assertEqual((retried["status"],retried["attempts"]),("succeeded",4))
        self.assertEqual(self.s.result(job["id"]).read_bytes(),b"old")
        self.assertEqual(path.read_bytes(),b"new")
        with self.assertRaises(ValueError):
            self.s.retry(job["id"])

    @patch.object(engine,"execute",side_effect=copy_worker)
    def test_interrupted_queue_and_publish_recovery(self,execute):
        rid,box,_ = self.setup_rule()
        source=box/"source.txt"
        source.write_bytes(b"immutable")
        with patch.object(self.s,"_claim",return_value=None):
            self.s.scan(rid)
            self.wait(lambda s:s["jobs"] and s["jobs"][0]["status"]=="queued")
            self.s.stop()
        with sqlite3.connect(self.root/station.DATABASE) as db:
            db.execute("UPDATE jobs SET status='running',attempts=1")
        source.unlink()
        self.restart()
        job=self.finished()
        self.assertEqual(self.s.result(job["id"]).read_bytes(),b"immutable")
        self.s.stop()
        with sqlite3.connect(self.root/station.DATABASE) as db:
            db.execute("UPDATE jobs SET status='running',output_sig=''")
        self.restart()
        self.assertEqual(self.finished()["status"],"succeeded")
        self.assertEqual(execute.call_count,1)

    def test_second_instance_blocked_then_can_take_over(self):
        rid,_,_ = self.setup_rule()
        other=self.instance()
        other.start()
        self.assertIn("另一实例",other.snapshot()["logs"][0]["message"])
        with self.assertRaisesRegex(ValueError,"另一实例"):
            other.save(payload())
        self.s.stop()
        self.assertEqual(other.snapshot()["rules"][0]["id"],rid)

    def test_pause_manual_and_archive_while_processing(self):
        entered=threading.Event()
        release=threading.Event()
        def slow(*args):
            entered.set()
            release.wait(4)
            return copy_worker(*args)
        with patch.object(engine,"execute",side_effect=slow):
            rid,box,_=self.setup_rule(enabled=False,trigger="watch")
            (box/"item.txt").write_text("work")
            self.assertFalse(entered.wait(.15))
            self.s.scan(rid)
            self.assertTrue(entered.wait(3))
            try:
                self.assertTrue(self.s.busy)
                with self.assertRaises(ValueError):
                    self.s.archive(rid)
                stopping=threading.Thread(target=self.s.stop)
                stopping.start()
                time.sleep(.05)
                self.assertTrue(stopping.is_alive())
            finally:
                release.set()
            stopping.join(3)
            self.assertFalse(stopping.is_alive())
            self.s.start()
            self.assertEqual(self.finished()["status"],"succeeded")

    def test_source_links_special_files_and_folder_swap_are_rejected(self):
        rid,box,_=self.setup_rule()
        other=self.base/"other.txt"
        other.write_text("private")
        os.mkfifo(box/"pipe.txt")
        (box/"link.txt").symlink_to(other)
        os.link(other,box/"hard.txt")
        (box/"dir.txt").mkdir()
        self.s.scan(rid)
        self.wait(lambda s:any("扫描结束" in x["message"] for x in s["logs"]))
        self.assertFalse(self.s.snapshot()["jobs"])
        box.rename(box.parent/"moved")
        box.symlink_to(self.base,target_is_directory=True)
        with self.assertRaises(ValueError):
            with self.s.open_directory(rid,"inbox"):
                self.fail("followed swapped input directory")
        self.assertEqual(other.read_text(),"private")

    def test_symlink_root_rejected_and_output_never_replaced(self):
        other=self.base/"private"
        other.mkdir(mode=0o700)
        self.root.symlink_to(other,target_is_directory=True)
        with self.assertRaises(ValueError):
            self.s.save(payload())
        self.assertEqual(list(other.iterdir()),[])
        taken=other/"result.txt"
        taken.write_bytes(b"keep")
        with fs.directory(other) as folder:
            with self.assertRaises(FileExistsError):
                fs.publish(folder,io.BytesIO(b"replace"),taken.name)
        self.assertEqual(taken.read_bytes(),b"keep")

    def test_changed_mid_copy_rejected(self):
        source=self.base/"sample.txt"
        source.write_bytes(b"one")
        class Mutate(io.BytesIO):
            def write(self,chunk):
                source.write_bytes(b"changed")
                return super().write(chunk)
        with fs.directory(self.base) as fd:
            before=fs.inspect(fd,source.name)
            with self.assertRaises(fs.Changed):
                fs.read_verified(fd,source.name,before,Mutate())

    def test_grouping_never_pairs_ambiguous_or_empty_batch_keys(self):
        config=rules.validate(payload(mode="pair",pattern="a*.csv",right_pattern="b*.csv"))
        names=["a1.csv","a.csv","b2.csv","b.csv","a2.csv"]
        entries={n:(*rules.relevant(n,config),True) for n in names}
        self.assertEqual(list(rules.batches(config,entries)),[["a2.csv","b2.csv"]])
        config["pattern"]="*.csv"
        self.assertEqual(rules.relevant("b1.csv",config)[0],2)


if __name__ == "__main__":
    unittest.main()
