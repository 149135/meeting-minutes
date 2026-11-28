#!/usr/bin/env python3
"""校验会议纪要 JSON 是否符合 references/output-schema.md 规范。

用法:
  python3 validate_minutes.py --input minutes.json [--strict]
退出码: 0 通过（可有警告）; 1 存在错误; 2 参数或文件错误
stdout: {"status":"pass|fail","errors":[...],"warnings":[...]}
"""
import argparse
import json
import re
import sys
from pathlib import Path

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^A-\d{3,}$")
PRIORITIES = {"high", "medium", "low"}
STATUSES = {"open", "in_progress", "done", "blocked"}
TOP_KEYS = {"schema_version", "meeting", "topics", "decisions", "action_items", "other_notes", "unresolved"}

def validate_document(doc, strict=False):
    errors = []
    warnings = []

    def err(path, msg):
        errors.append(f"{path}: {msg}")

    if not isinstance(doc, dict):
        err("root", "必须是 JSON 对象")
        return errors, warnings

    unknown = set(doc) - TOP_KEYS
    if unknown:
        warnings.append(f"未知顶层字段: {sorted(unknown)}")

    meeting = doc.get("meeting")
    if not isinstance(meeting, dict):
        err("meeting", "缺少 meeting 对象")
    else:
        title = meeting.get("title")
        if not isinstance(title, str) or not title.strip():
            err("meeting.title", "必填且为非空字符串")
        date = meeting.get("date")
        if date is not None and (not isinstance(date, str) or not DATE_RE.match(date)):
            err("meeting.date", "格式必须为 YYYY-MM-DD 或 null")
        for field in ("time", "location"):
            v = meeting.get(field)
            if v is not None and not isinstance(v, str):
                err(f"meeting.{field}", "必须为字符串或 null")
        attendees = meeting.get("attendees", [])
        if not isinstance(attendees, list) or not all(isinstance(a, str) for a in attendees):
            err("meeting.attendees", "必须为字符串数组")
        source_files = meeting.get("source_files", [])
        if not isinstance(source_files, list) or not all(isinstance(s, str) for s in source_files):
            err("meeting.source_files", "必须为字符串数组")

    topics = doc.get("topics", [])
    if not isinstance(topics, list):
        err("topics", "必须为数组")
    else:
        for i, t in enumerate(topics):
            if not isinstance(t, dict):
                err(f"topics[{i}]", "必须为对象")
                continue
            if not isinstance(t.get("title"), str) or not t["title"].strip():
                err(f"topics[{i}].title", "必填且为非空字符串")
            for field in ("discussion", "conclusions"):
                v = t.get(field, [])
                if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                    err(f"topics[{i}].{field}", "必须为字符串数组")

    decisions = doc.get("decisions", [])
    if not isinstance(decisions, list):
        err("decisions", "必须为数组")
    else:
        for i, d in enumerate(decisions):
            if not isinstance(d, dict):
                err(f"decisions[{i}]", "必须为对象")
                continue
            if not isinstance(d.get("content"), str) or not d["content"].strip():
                err(f"decisions[{i}].content", "必填且为非空字符串")
            for field in ("topic", "owner"):
                v = d.get(field)
                if v is not None and not isinstance(v, str):
                    err(f"decisions[{i}].{field}", "必须为字符串或 null")

    actions = doc.get("action_items", [])
    if not isinstance(actions, list):
        err("action_items", "必须为数组")
    else:
        seen_ids = set()
        for i, a in enumerate(actions):
            path = f"action_items[{i}]"
            if not isinstance(a, dict):
                err(path, "必须为对象")
                continue
            aid = a.get("id")
            if not isinstance(aid, str) or not ID_RE.match(aid):
                err(f"{path}.id", "必须为 A-001 形式（A- 加至少三位数字）")
            elif aid in seen_ids:
                err(f"{path}.id", f"重复的待办 ID: {aid}")
            else:
                seen_ids.add(aid)
            content = a.get("content")
            if not isinstance(content, str) or not content.strip():
                err(f"{path}.content", "必填且为非空字符串")
            owner = a.get("owner")
            if owner is not None and not isinstance(owner, str):
                err(f"{path}.owner", "必须为字符串或 null")
            if owner is None:
                warnings.append(f"{path}.owner: 未指派负责人，需人工确认后补充")
            due = a.get("due_date")
            if due is not None and (not isinstance(due, str) or not DATE_RE.match(due)):
                err(f"{path}.due_date", "格式必须为 YYYY-MM-DD 或 null")
            confident = a.get("due_date_confident", True)
            if not isinstance(confident, bool):
                err(f"{path}.due_date_confident", "必须为布尔值")
            elif due and not confident:
                warnings.append(f"{path}.due_date: {due} 为推断值，置信度低，需人工确认")
            if due is None:
                warnings.append(f"{path}.due_date: 缺少截止时间，需人工确认")
            pr = a.get("priority")
            if pr is not None and pr not in PRIORITIES:
                err(f"{path}.priority", f"必须为 {sorted(PRIORITIES)} 之一或 null")
            st = a.get("status", "open")
            if st not in STATUSES:
                err(f"{path}.status", f"必须为 {sorted(STATUSES)} 之一")

    for field in ("other_notes", "unresolved"):
        v = doc.get(field, [])
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            err(field, "必须为字符串数组")

    if not doc.get("action_items") and not doc.get("decisions"):
        warnings.append("未提取到任何决策或待办，请检查输入材料是否完整或提取是否遗漏")

    if strict and warnings:
        errors = errors + [f"[strict] {w}" for w in warnings]
        warnings = []
    return errors, warnings

def main():
    ap = argparse.ArgumentParser(description="校验会议纪要 JSON 格式")
    ap.add_argument("--input", required=True, help="minutes.json 路径")
    ap.add_argument("--strict", action="store_true", help="警告也视为错误")
    args = ap.parse_args()

    path = Path(args.input)
    if not path.is_file():
        print(json.dumps({"status": "fail", "errors": [f"文件不存在: {path}"], "warnings": []}, ensure_ascii=False))
        sys.exit(2)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        print(json.dumps({"status": "fail", "errors": [f"JSON 解析失败: {e}"], "warnings": []}, ensure_ascii=False))
        sys.exit(1)

    errors, warnings = validate_document(doc, strict=args.strict)
    status = "fail" if errors else "pass"
    print(json.dumps({"status": status, "errors": errors, "warnings": warnings}, ensure_ascii=False))
    sys.exit(1 if errors else 0)

if __name__ == "__main__":
    main()
