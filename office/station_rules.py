"""Validation, deterministic pairing, and calendar semantics for the offline queue."""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
import re
import unicodedata

import engine


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(encode(obj).encode("utf-8")).hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value):
        raise ValueError("无效的工作站记录编号。")
    return value


def text(value, label, limit):
    if not isinstance(value, str):
        raise ValueError(f"请填写{label}。")
    value = value.strip()
    if not value or len(value) > limit or any(unicodedata.category(c) in ("Cc", "Cs") for c in value):
        raise ValueError(f"{label}请填写 1 至 {limit} 个有效字符。")
    return value


def pattern(value):
    value = text(value, "文件匹配规则", 160)
    if (value.count("*") != 1 or ".." in value or value.startswith(".")
            or any(c in value for c in "/\\?[]")):
        raise ValueError("匹配规则须包含一个 *，不能含目录、隐藏前缀、..、? 或方括号。")
    return value


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("请填写完整的工作站规则。")
    name = text(data.get("name"), "名称", 80)
    enabled = data.get("enabled", True)
    if type(enabled) is not bool:
        raise ValueError("请确认规则的启用状态。")
    mode, trigger = data.get("mode", "single"), data.get("trigger", "manual")
    if mode not in ("single", "pair", "batch"):
        raise ValueError("处理方式须为逐个、配对或整批。")
    if trigger not in ("manual", "watch", "daily", "weekly"):
        raise ValueError("请选择有效的触发条件。")
    at, weekday = data.get("time", "09:00"), data.get("weekday", 0)
    if not isinstance(at, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", at):
        raise ValueError("定时时间请使用 24 小时制，例如 09:00。")
    if type(weekday) is not int or not 0 <= weekday < 7:
        raise ValueError("请选星期一至星期日。")
    left = pattern(data.get("pattern", "*"))
    right = pattern(data.get("right_pattern")) if mode == "pair" else ""
    if left == right:
        raise ValueError("左右表的文件名匹配规则须不同。")
    steps = engine.validate_steps(data.get("steps"))
    if len(encode(steps).encode()) > 65536:
        raise ValueError("工作流参数过多，请减少到 64 KiB 以内。")
    tool = engine.TOOLS[steps[0]["id"]]
    count = {"single": 1, "pair": 2}.get(mode)
    if count and not tool["min"] <= count <= tool["max"]:
        raise ValueError(f"首步「{tool['name']}」需要 {tool['min']} 到 {tool['max']} 个文件，请更换处理方式。")
    return dict(name=name, enabled=enabled, mode=mode, pattern=left, right_pattern=right,
                trigger=trigger, time=at, weekday=weekday, steps=steps)


def flow_hash(config):
    # A new schedule/name must not cause a replay. Step order and options matter.
    return digest([config["mode"], config["steps"]])


def slot(config, now):
    if not config["enabled"] or config["trigger"] not in ("daily", "weekly"):
        return ""
    if config["trigger"] == "weekly" and config["weekday"] != now.weekday():
        return ""
    if now.strftime("%H:%M") < config["time"]:
        return ""
    return now.date().isoformat()


def key_for(name, wildcard):
    prefix, suffix = wildcard.split("*", 1)
    if not name.startswith(prefix) or not name.endswith(suffix) or len(name) < len(prefix) + len(suffix):
        return None
    return name[len(prefix):len(name) - len(suffix)]


def relevant(name, rule):
    """Return side and exact wildcard key; 2 signals ambiguous names."""
    if (name.startswith((".", "~$", "~lock.")) or name.endswith("~")
            or name.lower().endswith((".part", ".partial", ".tmp", ".download", ".crdownload", ".swp"))
            or any(unicodedata.category(c) in ("Cc", "Cs") for c in name)):
        return None
    left = key_for(name, rule["pattern"])
    if rule["mode"] != "pair":
        return (0, left) if left is not None else None
    right = key_for(name, rule["right_pattern"])
    if left is not None and right is not None:
        return (2, left)
    if left is not None:
        return 0, left
    if right is not None:
        return 1, right
    return None


@dataclass
class Observation:
    signature: tuple
    first: float
    stable: bool = False
    digest: str = ""


def batches(rule, entries):
    """entries maps basename to (side, key, stable); never cross-match batch keys."""
    files = sorted(entries)
    if rule["mode"] == "batch":
        if files and all(entries[n][2] for n in files):
            yield files
    elif rule["mode"] == "single":
        for name in files:
            if entries[name][2]:
                yield [name]
    else:
        groups = defaultdict(dict)
        for name in files:
            side, key, stable = entries[name]
            if side in (0, 1) and key and stable:
                groups[key][side] = name
        for key in sorted(groups):
            pair = groups[key]
            if len(pair) == 2:
                yield [pair[0], pair[1]]
