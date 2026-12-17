"""Persistent local-only task queues for Fangcun.

A Station belongs to one service instance. The scheduler scans dedicated inboxes;
a separate serial worker runs existing engine workflows against immutable copies.
Neither web requests nor result lookup accept a filesystem path.
"""
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from functools import wraps

import engine
import station_files as fs
import station_rules as rules

DATABASE = "station.sqlite3"
QUEUE_DIR = ".queue"
JOB_WINDOW = 100
MAX_BACKLOG = 64
MAX_BACKLOG_BYTES = 2 * 1024**3
SCHEMA = """
CREATE TABLE IF NOT EXISTS rules(
    id TEXT PRIMARY KEY, config TEXT NOT NULL, flow TEXT NOT NULL, revision INTEGER NOT NULL,
    inbox TEXT NOT NULL, outbox TEXT NOT NULL, pending INTEGER NOT NULL DEFAULT 0,
    requested TEXT NOT NULL DEFAULT '', last_slot TEXT NOT NULL DEFAULT '',
    held TEXT NOT NULL DEFAULT '[]', archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS jobs(
    id TEXT PRIMARY KEY, rule_id TEXT NOT NULL REFERENCES rules(id), rule_name TEXT NOT NULL,
    flow TEXT NOT NULL, steps TEXT NOT NULL, fingerprint TEXT NOT NULL, batch_key TEXT NOT NULL DEFAULT '',
    files TEXT NOT NULL, hashes TEXT NOT NULL, bytes INTEGER NOT NULL, spool TEXT NOT NULL,
    created TEXT NOT NULL, updated TEXT NOT NULL,
    status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 3,
    retry_at REAL NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT '',
    result TEXT NOT NULL DEFAULT '', output_hash TEXT NOT NULL DEFAULT '', output_sig TEXT NOT NULL DEFAULT '',
    UNIQUE(rule_id,flow,fingerprint)
);
CREATE INDEX IF NOT EXISTS jobs_ready ON jobs(status,retry_at);
CREATE TABLE IF NOT EXISTS logs(time TEXT NOT NULL,message TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS staging(id TEXT PRIMARY KEY, directory TEXT NOT NULL);
"""


def _id():
    return uuid.uuid4().hex


def _time():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _explain(exc):
    if isinstance(exc, (sqlite3.Error, OSError)):
        if isinstance(exc, sqlite3.Error):
            return "工作站数据库无法读写，请检查目录权限、磁盘空间或备份。"
        return "无法安全访问本地文件，请检查目录、权限、链接及可用空间。"
    if isinstance(exc, (ValueError, OverflowError, RecursionError)):
        return str(exc)[:450] or "请检查处理参数和文件。"
    return "任务处理异常，请检查输入文件和运行环境。"


def _public(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (sqlite3.Error, OSError, OverflowError, RecursionError, UnicodeError) as exc:
            raise ValueError(_explain(exc)) from exc
    return call


class Station:
    def __init__(self, root, *, poll_seconds=0.8, stable_seconds=1.5,
                 retry_seconds=(3, 9), clock=None):
        self.root = fs.absolute(root)
        self.poll = max(0.01, float(poll_seconds))
        self.stable = max(0, float(stable_seconds))
        self.delays = tuple(map(float, retry_seconds))
        if len(self.delays) != 2 or min(self.delays) < 0:
            raise ValueError("请设置两次非负的重试延迟。")
        self._clock = clock or datetime.now
        self._lock = threading.RLock()
        self._lifecycle = threading.Lock()
        self._cancel = threading.Event()
        self._scan_signal = threading.Event()
        self._work_signal = threading.Event()
        self._threads = []
        self._started = False
        self._closing = False
        self._db = None
        self._dirfd = None
        self._queue_key = None
        self._startup_issue = ""
        self._scanning, self._running = "", ""
        self._observations = {}
        self._warnings = {}

    @property
    def busy(self):
        with self._lock:
            return bool(self._scanning or self._running)

    def _log(self, message):
        self._db.execute("INSERT INTO logs(time,message) VALUES(?,?)", (_time(), str(message)[:500]))
        self._db.execute("DELETE FROM logs WHERE rowid <= (SELECT MAX(rowid)-250 FROM logs)")

    def _warn(self, key, message):
        """Do not repeat a persistent folder error every polling interval."""
        with self._lock:
            if not message:
                self._warnings.pop(key, None)
            elif self._warnings.get(key) != message:
                try:
                    with self._db:
                        self._log(message)
                    self._warnings[key] = message
                except sqlite3.Error:
                    self._startup_issue = message

    def _attach(self, create=False):
        """Caller holds _lock. Empty state and ordinary tool use require no writes."""
        if self._closing and threading.current_thread() not in self._threads:
            raise ValueError("工作站正在关闭，请稍后再试。")
        if self._db is not None:
            return True
        if not create and not os.path.lexists(self.root / DATABASE):
            return False
        with fs.directory(self.root, create=create, private=True) as root_fd:
            try:
                fcntl.flock(root_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("工作站由另一实例使用。请在原窗口操作，其他工具仍可使用。") from None
            for filename in (DATABASE, DATABASE+"-wal", DATABASE+"-shm", DATABASE+"-journal"):
                try:
                    check = os.stat(filename, dir_fd=root_fd, follow_symlinks=False)
                except FileNotFoundError:
                    if filename == DATABASE:
                        if not create:
                            return False
                        fs.create_private(root_fd, DATABASE).close()
                    continue
                fs.signature(check)
                if check.st_uid != os.geteuid() or check.st_mode & 0o077:
                    raise ValueError("工作站数据文件应为当前用户私有文件，权限应为 0600。")
            self._dirfd = os.dup(root_fd)
        try:
            # Anchor SQLite's database name at our pinned, exclusively locked private directory.
            db = sqlite3.connect(f"/proc/self/fd/{self._dirfd}/{DATABASE}",
                                 timeout=4, check_same_thread=False)
            self._db = db
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.executescript(SCHEMA)
            self._upgrade_pairs()
            with self._private(self.root / QUEUE_DIR, create=True) as fd:
                self._queue_key = fs.identity(fd)
            self._recover()
            self._startup_issue = ""
        except BaseException:
            self._detach()
            raise
        return True

    def _upgrade_pairs(self):
        """Maintain pairing identity for queues created before batch-aware digests."""
        with self._db as db:
            db.execute("BEGIN IMMEDIATE")
            if "held" not in {r["name"] for r in db.execute("PRAGMA table_info(rules)")}:
                db.execute("ALTER TABLE rules ADD COLUMN held TEXT NOT NULL DEFAULT '[]'")
            if "batch_key" not in {r["name"] for r in db.execute("PRAGMA table_info(jobs)")}:
                db.execute("ALTER TABLE jobs ADD COLUMN batch_key TEXT NOT NULL DEFAULT ''")
                rows = db.execute("""SELECT j.id,j.files,j.hashes,r.config FROM jobs j
                    JOIN rules r ON r.id=j.rule_id AND r.flow=j.flow WHERE j.status!='skipped'""").fetchall()
                for old in rows:
                    config = json.loads(old["config"])
                    names = json.loads(old["files"])
                    if config["mode"] != "pair" or len(names) != 2:
                        continue
                    key = rules.key_for(names[0], config["pattern"])
                    if key and rules.key_for(names[1], config["right_pattern"]) == key:
                        digest = rules.digest(["pair",key,json.loads(old["hashes"])])
                        db.execute("UPDATE jobs SET batch_key=?,fingerprint=? WHERE id=?", (key,digest,old["id"]))
            db.execute("CREATE INDEX IF NOT EXISTS pair_history ON jobs(rule_id,flow,batch_key)")

    def _detach(self):
        try:
            if self._db is not None:
                self._db.close()
        finally:
            self._db = None
            if self._dirfd is not None:
                os.close(self._dirfd)
                self._dirfd = None
            self._queue_key = None
            self._observations.clear()
            self._warnings.clear()

    @contextmanager
    def _private(self, path, *, create=False):
        """Descend from the original root; never follow a renamed parent or link."""
        parts = path.relative_to(self.root).parts
        with fs.directory(self.root, private=True) as visible:
            if self._dirfd is None or fs.identity(visible) != fs.identity(self._dirfd):
                raise ValueError("工作站目录已被替换，请恢复原目录后重启。")
            fd = os.dup(visible)
        try:
            for part in parts:
                fs.leaf(part)
                if create:
                    try:
                        os.mkdir(part, mode=0o700, dir_fd=fd)
                    except FileExistsError:
                        pass
                nxt = os.open(part, fs.DIR_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = nxt
                st = os.fstat(fd)
                if part == QUEUE_DIR and self._queue_key and fs.identity(fd) != self._queue_key:
                    raise ValueError("工作站缓存目录已替换，拒绝继续。")
                if st.st_uid != os.geteuid() or st.st_mode & 0o077:
                    raise ValueError("工作站子目录需为当前用户私有，权限应为 0700。")
            yield fd
        finally:
            os.close(fd)

    def _rule(self, rid, *, archived=False):
        rules.identifier(rid)
        if not self._attach():
            raise ValueError("找不到该规则。")
        row = self._db.execute("SELECT * FROM rules WHERE id=?", (rid,)).fetchone()
        if not row or (row["archived"] and not archived):
            raise ValueError("规则不存在或已经归档。")
        return row

    def _job(self, jid):
        rules.identifier(jid)
        if not self._attach():
            raise ValueError("找不到该任务。")
        row = self._db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        if not row:
            raise ValueError("找不到该任务。")
        return row

    @contextmanager
    def open_directory(self, rule_id, kind="inbox"):
        if kind not in ("inbox", "outbox"):
            raise ValueError("工作站目录类型无效。")
        try:
            with self._lock:
                expected = self._rule(rule_id, archived=kind == "outbox")[kind]
                path = self.root / rule_id / kind
            with self._private(path) as fd:
                if fs.identity(fd) != expected:
                    raise ValueError("规则文件夹被替换，请恢复原目录。")
                yield fd
        except OSError as exc:
            raise ValueError("无法打开规则目录，请检查目录是否移除、改名或变成链接。") from exc

    def start(self):
        """A blocked station must not prevent the rest of the desktop app starting."""
        with self._lifecycle, self._lock:
            if self._started:
                return
            self._cancel.clear()
            self._work_signal.clear()
            self._scan_signal.clear()
            self._started = True
            try:
                if self._attach():
                    self._spawn()
            except (ValueError, OSError, sqlite3.Error) as exc:
                self._startup_issue = _explain(exc)

    def _spawn(self):
        if not self._started or self._threads or self._db is None or self._closing:
            return
        self._threads = [
            threading.Thread(target=self._scheduler, name="fangcun-scan", daemon=True),
            threading.Thread(target=self._worker, name="fangcun-jobs", daemon=True),
        ]
        for thread in self._threads:
            thread.start()

    def stop(self):
        """Stop picking work, let an in-flight child finish, then release the lock."""
        with self._lifecycle:
            with self._lock:
                self._closing = True
                self._cancel.set()
                self._scan_signal.set()
                self._work_signal.set()
                self._started = False
                workers = list(self._threads)
            for worker in workers:
                worker.join()
            with self._lock:
                self._threads.clear()
                try:
                    if self._db is not None:
                        self._prune()
                except (OSError, ValueError, sqlite3.Error):
                    pass  # A later startup repeats private cache cleanup.
                finally:
                    self._detach()
                    self._closing = False

    def _rule_view(self, row):
        base = self.root / row["id"]
        return dict(json.loads(row["config"]), id=row["id"], inbox=str(base / "inbox"),
                    outbox=str(base / "outbox"), pending=row["pending"])

    @staticmethod
    def _job_view(row):
        item = {key: row[key] for key in (
            "id", "rule_id", "rule_name", "created", "updated", "status", "attempts", "error")}
        item["files"] = json.loads(row["files"])
        item["result"] = row["result"] if item["status"] == "succeeded" else ""
        return item

    @_public
    def snapshot(self):
        with self._lock:
            out = dict(root=str(self.root), rules=[], jobs=[], logs=[])
            try:
                online = self._attach()
            except (OSError, sqlite3.Error, ValueError) as exc:
                self._startup_issue = _explain(exc)
                online = False
            if online:
                self._spawn()
                db = self._db
                out["rules"] = [self._rule_view(row) for row in db.execute(
                    "SELECT * FROM rules WHERE archived=0 ORDER BY rowid DESC")]
                out["jobs"] = [self._job_view(row) for row in db.execute(
                    "SELECT * FROM jobs ORDER BY rowid DESC LIMIT ?", (JOB_WINDOW,))]
                out["logs"] = [dict(row) for row in db.execute(
                    "SELECT time,message FROM logs ORDER BY rowid DESC LIMIT 50")]
            if self._startup_issue:
                out["logs"].insert(0, dict(time=_time(), message=self._startup_issue))
                out["logs"] = out["logs"][:50]
            return out

    @_public
    def save(self, payload):
        config = rules.validate(payload)
        rid = payload.get("id")
        flow = rules.flow_hash(config)
        if rid not in (None, ""):
            rules.identifier(rid)
        with self._lock:
            if not self._attach(create=not rid):
                raise ValueError("找不到该规则。")
            db = self._db
            with db:
                if rid:
                    row = self._rule(rid)
                    previous = json.loads(row["config"])
                    schedule = ("trigger", "time", "weekday")
                    reschedule = any(previous[k] != config[k] for k in schedule)
                    changed = row["flow"] != flow or any(
                        previous[k] != config[k] for k in ("pattern", "right_pattern"))
                    request = row["requested"]
                    if changed or (not request.startswith("manual-") and (reschedule or not config["enabled"])):
                        request = ""
                    db.execute("""UPDATE rules SET config=?,flow=?,revision=revision+1,
                        requested=?,pending=?,last_slot=?,held=? WHERE id=?""",
                        (rules.encode(config), flow, request, 0 if changed else row["pending"],
                         "" if reschedule else row["last_slot"],
                         "[]" if changed or reschedule else row["held"], rid))
                    if changed:
                        self._observations.pop(rid,None)
                        db.execute("""UPDATE jobs SET status='skipped', updated=?,error='规则已修改，旧任务停止排队'
                                      WHERE rule_id=? AND status='queued'""", (_time(),rid))
                        # Skipped fingerprints must not suppress a future legitimate scan.
                        db.execute("""UPDATE jobs SET fingerprint='skipped:' || id
                                      WHERE rule_id=? AND status='skipped'""", (rid,))
                else:
                    rid = _id()
                    base = self.root / rid
                    os.mkdir(rid, mode=0o700, dir_fd=self._dirfd)
                    with self._private(base / "inbox", create=True) as left:
                        inbox = fs.identity(left)
                    with self._private(base / "outbox", create=True) as right:
                        outbox = fs.identity(right)
                    db.execute("""INSERT INTO rules(id,config,flow,revision,inbox,outbox)
                                  VALUES(?,?,?,1,?,?)""", (rid, rules.encode(config), flow, inbox, outbox))
                self._log(f"保存规则「{config['name']}」，{'已启用' if config['enabled'] else '已暂停'}。")
                result = self._rule_view(self._rule(rid))
            self._spawn()
            self._scan_signal.set()
            return result

    @_public
    def toggle(self, rid, enabled):
        if type(enabled) is not bool:
            raise ValueError("请提供有效的启用状态。")
        with self._lock:
            row = self._rule(rid)
            config = json.loads(row["config"])
            config["enabled"] = enabled
            with self._db:
                self._db.execute("""UPDATE rules SET config=?,revision=revision+1,
                    requested=CASE WHEN requested LIKE 'manual-%' THEN requested ELSE '' END WHERE id=?""",
                    (rules.encode(config), rid))
                self._log(f"已{'启用' if enabled else '暂停'}规则「{config['name']}」。")
            self._scan_signal.set()

    @_public
    def archive(self, rid):
        with self._lock:
            row = self._rule(rid)
            active = self._db.execute("""SELECT 1 FROM jobs WHERE rule_id=?
                                         AND status IN ('running','queued') LIMIT 1""", (rid,)).fetchone()
            if self._scanning == rid or row["requested"] or active:
                raise ValueError("规则仍有扫描或排队中的任务，请处理完成后归档。")
            config = json.loads(row["config"])
            config["enabled"] = False
            with self._db:
                self._db.execute("UPDATE rules SET archived=1,config=?,revision=revision+1 WHERE id=?",
                                 (rules.encode(config),rid))
                self._log(f"已归档「{config['name']}」，原件、结果及任务记录均保留。")
            self._observations.pop(rid, None)

    @_public
    def scan(self, rid):
        with self._lock:
            row = self._rule(rid)
            # A manual request is durable, including while waiting for stable file sizes.
            with self._db:
                self._db.execute("UPDATE rules SET requested=? WHERE id=?", ("manual-"+_id(),rid))
                self._log(f"已请求扫描「{json.loads(row['config'])['name']}」，等待文件写入稳定。")
            self._spawn()
            self._scan_signal.set()

    @_public
    def retry(self, jid):
        with self._lock:
            job = self._job(jid)
            if job["status"] != "failed":
                raise ValueError("只有已失败的任务可以重试。")
            row = self._rule(job["rule_id"])
            if row["flow"] != job["flow"]:
                raise ValueError("处理步骤已变更，请重新扫描当前规则。")
            if not job["spool"]:
                raise ValueError("该任务的重试副本已过保留期。")
            with self._db:
                self._db.execute("""UPDATE jobs SET max_attempts=attempts+3,status='queued',
                    error='',updated=?,retry_at=0 WHERE id=?""", (_time(), jid))
                self._log(f"重新排队「{job['rule_name']}」任务 {jid[:8]}。")
            self._spawn()
            self._work_signal.set()

    # ---- Scheduler: persisted requests plus two independent observations. ----

    def _scheduled(self):
        with self._lock:
            candidates = []
            moment = self._clock()
            with self._db:
                for row in self._db.execute("SELECT * FROM rules WHERE archived=0"):
                    cfg = json.loads(row["config"])
                    due = rules.slot(cfg, moment)
                    request = row["requested"]
                    if due and due != row["last_slot"]:
                        request = request or "timer-"+_id()
                        self._db.execute("UPDATE rules SET requested=?,last_slot=? WHERE id=?",
                                         (request, due, row["id"]))
                        self._log(f"定时触发「{cfg['name']}」，本机日期 {due}。")
                    if request or (cfg["enabled"] and (cfg["trigger"] == "watch" or row["held"] != "[]")):
                        candidates.append((row["id"],row["revision"]))
            return candidates

    def _scheduler(self):
        while not self._cancel.is_set():
            self._scan_signal.clear()
            try:
                for rid,revision in self._scheduled():
                    if self._cancel.is_set():
                        break
                    with self._lock:
                        row = self._db.execute("SELECT * FROM rules WHERE id=? AND archived=0", (rid,)).fetchone()
                        if not row or row["revision"] != revision:
                            continue
                        self._scanning = rid
                    try:
                        self._scan_one(row)
                    except Exception as exc:
                        self._warn(rid, f"扫描「{json.loads(row['config'])['name']}」失败，{_explain(exc)}")
                        with self._lock, self._db:
                            self._db.execute("UPDATE rules SET requested='' WHERE id=? AND requested=?",
                                             (rid,row["requested"]))
                    finally:
                        with self._lock:
                            self._scanning = ""
                self._prune()
            except Exception as exc:
                self._warn("scheduler", "调度检查未完成，" + _explain(exc))
            self._scan_signal.wait(self.poll)

    def _scan_one(self, row):
        rid, cfg = row["id"], json.loads(row["config"])
        template = engine.TOOLS[cfg["steps"][0]["id"]]
        allowed = {s.strip().lower() for s in template["accept"].split(",") if s.strip()}
        clock = time.monotonic()
        with self._lock:
            seen = self._observations.get(rid,{})
        observations, entries = {}, {}
        waiting = False
        # A timer may revisit only the exact batches held after a one-sided correction.
        # Other new files still wait for their scheduled time.
        is_timer = cfg["trigger"] in ("daily","weekly")
        restricted = is_timer and not row["requested"]
        previous_holds = set(json.loads(row["held"]))
        holds = set()
        problem = set()
        added, duplicate, handled = 0,0,0
        with self.open_directory(rid) as fd:
            for name in os.listdir(fd):
                if self._cancel.is_set():
                    return
                match = rules.relevant(name, cfg)
                if match is None or (restricted and match[1] not in previous_holds):
                    continue
                try:
                    signature = fs.inspect(fd,name)
                except (OSError,fs.Changed):
                    problem.add("已忽略目录、链接或无法读取的文件")
                    continue
                if match[0] == 2 or (cfg["mode"] == "pair" and not match[1]):
                    problem.add("批号为空或同时匹配两侧，请检查模式")
                    entries[name] = (2,"",False)
                    continue
                if allowed and Path(name).suffix.lower() not in allowed:
                    problem.add("存在首步不支持的格式")
                    continue
                before = seen.get(name)
                if before and before.signature == signature:
                    if clock - before.first >= self.stable:
                        before.stable = True
                    obs = before
                else:
                    obs = rules.Observation(signature, clock)
                observations[name] = obs
                entries[name] = (*match, obs.stable)
                waiting |= not obs.stable

            with self._lock:
                if not self._current(row):
                    return
                self._observations[rid] = observations

            for names in rules.batches(cfg, entries):
                if self._cancel.is_set():
                    return
                if not template["min"] <= len(names) <= template["max"]:
                    problem.add(f"首步文件数须为 {template['min']} 至 {template['max']} 个")
                    continue
                size = sum(observations[n].signature[2] for n in names)
                if size > engine.MAX_INPUT:
                    problem.add("单项任务超过 200 MiB，请拆分")
                    continue
                try:
                    outcome = self._enqueue(row, cfg, fd, observations, names, size)
                except (fs.Changed, FileNotFoundError):
                    for name in names:
                        observations.pop(name,None)
                    waiting = True
                    continue
                except (ValueError, OSError) as exc:
                    problem.add(_explain(exc))
                    continue
                if outcome == "hold":
                    holds.add(entries[names[0]][1])
                    continue
                if outcome == "full":
                    problem.add("队列暂满，等待已有任务完成")
                    waiting = True
                    break
                if outcome == "stale":
                    return
                handled += len(names)
                added += outcome == "new"
                duplicate += outcome == "duplicate"

            # A moved or substituted inbox must not receive further scans.
            with self.open_directory(rid) as check:
                if fs.identity(fd) != fs.identity(check):
                    raise fs.Changed("收件目录发生变化。")

        pending = len(entries) - handled
        if holds:
            keys = "、".join(key[:42] for key in sorted(holds)[:3])
            problem.add(f"批号「{keys}」仅一侧更新，已暂缓配对。等待另一侧也更新，或点击「立即扫描」确认使用当前两份文件")
        if cfg["mode"] == "pair" and pending > 2 * len(holds) and not waiting:
            problem.add("有文件尚未按相同批号配齐")
        with self._lock, self._db:
            if not self._current(row):
                return
            if is_timer and not waiting:
                if restricted:
                    # Keep monitoring an incomplete replacement, but drop deleted batches.
                    incomplete = {entry[1] for entry in entries.values() if entry[1] in previous_holds}
                    if pending > len(holds)*2:
                        for key in incomplete:
                            if sum(1 for e in entries.values() if e[1] == key) == 1:
                                holds.add(key)
                if holds != previous_holds:
                    self._db.execute("UPDATE rules SET held=? WHERE id=?", (rules.encode(sorted(holds)),rid))
            if pending != row["pending"]:
                self._db.execute("UPDATE rules SET pending=? WHERE id=?", (pending,rid))
            if not waiting and row["requested"]:
                self._db.execute("UPDATE rules SET requested='' WHERE id=? AND requested=?",
                                 (rid,row["requested"]))
                self._log(f"「{cfg['name']}」扫描结束，新增 {added} 项，跳过重复 {duplicate} 项，待处理 {pending} 份。")
        self._warn(rid, f"「{cfg['name']}」" + "；".join(sorted(problem)) if problem else "")

    def _current(self, row):
        match = self._db.execute("SELECT revision FROM rules WHERE id=? AND archived=0",
                                 (row["id"],)).fetchone()
        return bool(match and match[0] == row["revision"])

    def _enqueue(self, row, cfg, fd, observed, names, size):
        """Copy the exact bytes that contributed to the fingerprint before committing."""
        rid = row["id"]
        for name in names:
            obs = observed[name]
            if not obs.digest:
                obs.digest = fs.read_verified(fd,name,obs.signature)
        hashes = [observed[name].digest for name in names]
        key = rules.key_for(names[0],cfg["pattern"]) if cfg["mode"] == "pair" else ""
        fingerprint = rules.digest(["pair",key,hashes]) if key else rules.digest(hashes)
        with self._lock:
            if not self._current(row):
                return "stale"
            if self._db.execute("SELECT 1 FROM jobs WHERE rule_id=? AND flow=? AND fingerprint=?",
                                (rid,row["flow"],fingerprint)).fetchone():
                return "duplicate"
            if key and not row["requested"].startswith("manual-"):
                previous = self._db.execute("""SELECT hashes FROM jobs WHERE rule_id=? AND flow=?
                    AND batch_key=? AND status IN ('queued','running','succeeded')
                    ORDER BY rowid DESC LIMIT 1""", (rid,row["flow"],key)).fetchone()
                if previous and sum(a != b for a,b in zip(json.loads(previous["hashes"]),hashes)) == 1:
                    return "hold"
            count,total = self._db.execute("""SELECT COUNT(*),COALESCE(SUM(bytes),0)
                                            FROM jobs WHERE status IN ('queued','running')""").fetchone()
            if count >= MAX_BACKLOG or total+size > MAX_BACKLOG_BYTES:
                return "full"

        jid = _id()
        committed = False
        spool_key = ""
        path = self.root / QUEUE_DIR / jid
        try:
            with self._private(self.root / QUEUE_DIR) as queue:
                os.mkdir(jid, mode=0o700, dir_fd=queue)
                os.fsync(queue)
            with self._private(path) as spool:
                spool_key = fs.identity(spool)
                with self._lock, self._db:
                    self._db.execute("INSERT INTO staging(id,directory) VALUES(?,?)", (jid,spool_key))
                for i,name in enumerate(names):
                    if self._cancel.is_set():
                        return "stale"
                    with fs.create_private(spool,f"{i:03d}.blob") as dst:
                        observed_hash = fs.read_verified(fd,name,observed[name].signature,dst)
                        if observed_hash != hashes[i]:
                            raise fs.Changed("文件内容已变更，请稍后重试。")
                        fs.sync(dst)
                os.fsync(spool)
            with self.open_directory(rid) as current:
                if fs.identity(current) != fs.identity(fd):
                    raise fs.Changed("收件目录已变化。")
                for name in names:
                    if fs.inspect(current,name) != observed[name].signature:
                        raise fs.Changed("同组文件在等待期间已变化。")
            with self._lock:
                if self._cancel.is_set() or not self._current(row):
                    return "stale"
                stamp = _time()
                with self._db:
                    self._db.execute("""INSERT INTO jobs(
                        id,rule_id,rule_name,flow,steps,fingerprint,batch_key,files,hashes,bytes,spool,created,updated,status)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'queued')""",
                        (jid,rid,cfg["name"],row["flow"],rules.encode(cfg["steps"]),fingerprint,key,
                         rules.encode(names),rules.encode(hashes),size,spool_key,stamp,stamp))
                    self._db.execute("DELETE FROM staging WHERE id=?", (jid,))
                    self._log(f"「{cfg['name']}」已排队 {jid[:8]}，共 {len(names)} 份。")
                committed = True
                self._work_signal.set()
            return "new"
        finally:
            if not committed and spool_key:
                self._discard(jid,spool_key)

    def _discard(self, jid, expected):
        """Delete only generated spool names, never traverse arbitrary entries."""
        rules.identifier(jid)
        try:
            with self._private(self.root / QUEUE_DIR) as parent:
                target = os.open(jid,fs.DIR_FLAGS,dir_fd=parent)
                try:
                    if fs.identity(target) != expected:
                        raise ValueError("任务缓存目录身份变化，已跳过清理。")
                    for name in os.listdir(target):
                        if len(name)==8 and name[:3].isdigit() and name[3:]==".blob":
                            os.unlink(name,dir_fd=target)
                finally:
                    os.close(target)
                os.rmdir(jid,dir_fd=parent)
        except FileNotFoundError:
            pass
        except (OSError,ValueError) as exc:
            self._warn("spool", "无法清理工作站私有缓存，"+_explain(exc))
            return
        with self._lock, self._db:
            self._db.execute("DELETE FROM staging WHERE id=? AND directory=?", (jid,expected))

    def _prune(self):
        """Keep retry copies for failures in the visible job window, never originals."""
        with self._lock, self._db:
            rows = self._db.execute("""SELECT id,spool FROM jobs WHERE spool<>'' AND
                (status IN ('succeeded','skipped') OR
                 (status='failed' AND rowid <= (SELECT MAX(rowid)-? FROM jobs)))""",
                (JOB_WINDOW,)).fetchall()
            if rows:
                self._db.executemany("INSERT OR REPLACE INTO staging(id,directory) VALUES(?,?)",
                                     [(r["id"],r["spool"]) for r in rows])
                self._db.executemany("UPDATE jobs SET spool='' WHERE id=?", [(r["id"],) for r in rows])
        for item in rows:
            self._discard(item["id"],item["spool"])

    # ---- One worker. Only short state transitions hold the database lock. ----

    def _claim(self):
        with self._lock:
            if self._cancel.is_set():
                return None
            db = self._db
            with db:
                job = db.execute("""SELECT * FROM jobs WHERE status='queued' AND retry_at<=?
                                    ORDER BY rowid LIMIT 1""", (time.time(),)).fetchone()
                if not job:
                    return None
                jid = job["id"]
                db.execute("""UPDATE jobs SET status='running',attempts=attempts+1,
                              updated=?,error='',retry_at=0 WHERE id=?""", (_time(),jid))
                self._log(f"开始处理「{job['rule_name']}」任务 {jid[:8]}，第 {job['attempts']+1} 次。")
            self._running = jid
            return self._job(jid)

    def _worker(self):
        while not self._cancel.is_set():
            self._work_signal.clear()
            try:
                job = self._claim()
                if job:
                    self._process(job)
                    continue
            except Exception as exc:
                self._warn("worker", "任务状态暂时无法更新，" + _explain(exc))
            finally:
                with self._lock:
                    self._running = ""
            self._work_signal.wait(min(self.poll, 1))

    def _process(self, job):
        try:
            # If a prior attempt published but lost its DB acknowledgement,
            # honor the exact same file instead of producing an extra copy.
            if self._finish_if_present(job):
                return
            with tempfile.TemporaryDirectory(prefix="fangcun-worker-") as parent:
                root = Path(parent).resolve()
                names = self._stage_inputs(job,root)
                output = engine.execute(root,names,json.loads(job["steps"]))
                self._publish(job,root,output)
        except Exception as exc:
            with self._lock:
                current = self._job(job["id"])
            if current["status"] == "running" and not self._finish_if_present(current):
                self._fail(current,_explain(exc))

    def _stage_inputs(self, job, root):
        inputs = root / "input"
        inputs.mkdir(mode=0o700)
        names, used = [],set()
        hashes = json.loads(job["hashes"])
        with self._private(self.root / QUEUE_DIR / job["id"]) as queue:
            if fs.identity(queue) != job["spool"]:
                raise ValueError("任务缓存目录已替换，无法继续。")
            with fs.directory(inputs,private=True) as target:
                total = 0
                for i,name in enumerate(json.loads(job["files"])):
                    safe = engine.safe_name(name,used)
                    blob = f"{i:03d}.blob"
                    check = fs.inspect(queue,blob)
                    total += check[2]
                    if total > engine.MAX_INPUT:
                        raise ValueError("任务缓存大小异常。")
                    with fs.create_private(target,safe) as dst:
                        digest = fs.read_verified(queue,blob,check,dst)
                    if digest != hashes[i]:
                        raise ValueError("待处理副本校验不符，请核查工作站目录。")
                    names.append(safe)
                if total != job["bytes"]:
                    raise ValueError("任务缓存不完整。")
        return names

    def _publish(self, job, root, output):
        output = Path(output)
        rel = output.relative_to(root)
        if not rel.parts or ".." in rel.parts:
            raise ValueError("处理结果不在本次任务目录内。")
        with fs.directory(output.parent) as srcdir, self.open_directory(job["rule_id"],"outbox") as out:
            before = fs.inspect(srcdir,output.name)
            if before[2] > engine.MAX_OUTPUT:
                raise ValueError("结果超过 500 MiB，无法发布。")
            digest = fs.read_verified(srcdir,output.name,before)
            base = engine.safe_name(output.name,set())
            result = f"{job['id'][:10]}-{base}"
            for _ in range(10):
                try:
                    os.stat(result,dir_fd=out,follow_symlinks=False)
                except FileNotFoundError:
                    break
                result = f"{_id()[:10]}-{base}"
            else:
                raise ValueError("结果文件名重复，请检查输出目录。")
            # Commit the intended final path and hash first. On restart a valid
            # published result is recovered even if the success commit was lost.
            with self._lock, self._db:
                self._db.execute("UPDATE jobs SET result=?,output_hash=?,output_sig='' WHERE id=?",
                                 (result,digest,job["id"]))
            with fs.regular(srcdir,output.name,before) as (src,_):
                fs.publish(out,src,result)
            check = fs.inspect(out,result)
            if fs.read_verified(out,result,check) != digest:
                raise ValueError("输出结果校验失败。")
            with self.open_directory(job["rule_id"],"outbox") as current:
                if fs.identity(current) != fs.identity(out) or fs.inspect(current,result) != check:
                    raise ValueError("发布时输出目录或文件发生变化。")
            self._succeeded(job,check)

    def _succeeded(self, job, sig):
        with self._lock, self._db:
            self._db.execute("""UPDATE jobs SET output_sig=?,status='succeeded',updated=?,error=''
                               WHERE id=?""", (rules.encode(sig),_time(),job["id"]))
            self._log(f"「{job['rule_name']}」任务 {job['id'][:8]} 处理完成，已写入结果目录。")

    def _fail(self, job, reason):
        remaining = job["max_attempts"]-job["attempts"]
        delay = self.delays[2-remaining] if remaining in (1,2) else 0
        status = "queued" if remaining > 0 else "failed"
        tail = f"{delay:g} 秒后重试" if remaining > 0 else "已停止自动重试"
        with self._lock, self._db:
            self._db.execute("""UPDATE jobs SET status=?,updated=?,error=?,retry_at=? WHERE id=?""",
                             (status,_time(),reason[:450],time.time()+delay,job["id"]))
            self._log(f"「{job['rule_name']}」任务 {job['id'][:8]} 未成功，{tail}。{reason[:250]}")

    def _finish_if_present(self, job):
        if not job["result"] or not job["output_hash"]:
            return False
        try:
            with self.open_directory(job["rule_id"],"outbox") as fd:
                signature = fs.inspect(fd,job["result"])
                if signature[2] > engine.MAX_OUTPUT:
                    return False
                if fs.read_verified(fd,job["result"],signature) != job["output_hash"]:
                    return False
        except (OSError, ValueError):
            return False
        self._succeeded(job,signature)
        return True

    def _recover(self):
        """Resume an interrupted process, including the publish/commit crash window."""
        db = self._db
        interrupted = db.execute("SELECT * FROM jobs WHERE status='running'").fetchall()
        for row in interrupted:
            if self._finish_if_present(row):
                continue
            with db:
                db.execute("""UPDATE jobs SET status='queued',retry_at=0,updated=?,error='上次退出时中断，已重新排队',
                              max_attempts=MAX(max_attempts,attempts+1) WHERE id=?""", (_time(),row["id"]))
                self._log(f"已恢复上次中断的任务 {row['id'][:8]}。")
        self._prune()
        # Only remove caches whose identity we recorded. Never infer ownership
        # from a UUID-shaped directory name supplied by the local filesystem.
        for item in db.execute("SELECT id,directory FROM staging").fetchall():
            self._discard(item["id"],item["directory"])

    @_public
    def open_result(self, job_id):
        """Return (open stream, suggested basename); caller owns the stream."""
        with self._lock:
            job = self._job(job_id)
        if job["status"] != "succeeded" or not job["result"] or not job["output_sig"]:
            raise ValueError("这项任务尚未生成可用结果。")
        name = fs.leaf(job["result"])
        try:
            with self.open_directory(job["rule_id"],"outbox") as fd:
                with fs.regular(fd,name,json.loads(job["output_sig"])) as (source,signature):
                    if fs.inspect(fd,name) != signature:
                        raise ValueError("结果文件已变化。")
                    return os.fdopen(os.dup(source.fileno()),"rb"),name
        except (ValueError,OSError) as exc:
            raise ValueError("结果已移除、被修改或变成链接，请检查本机结果目录。") from exc

    @_public
    def result(self, job_id):
        """Validated path for local use. Prefer open_result for HTTP downloads."""
        stream,name = self.open_result(job_id)
        stream.close()
        with self._lock:
            rid = self._job(job_id)["rule_id"]
        return self.root / rid / "outbox" / name
