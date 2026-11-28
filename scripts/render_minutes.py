#!/usr/bin/env python3
"""渲染会议纪要：将校验通过的纪要 JSON 渲染为 Markdown 纪要、待办 CSV 与批量索引。

用法:
  python3 render_minutes.py --input minutes.json --output-dir out [--formats md,csv] [--overwrite]
  python3 render_minutes.py --input minutes_dir --output-dir out --formats md,csv,index
退出码: 0 成功; 1 校验或渲染失败; 2 参数或文件错误
stdout: JSON 状态（含生成文件列表）
"""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_minutes import validate_document

MISSING = "待确认"
UNASSIGNED = "未指派"
UNSPECIFIED = "未标注"
CSV_COLUMNS = ["meeting_title", "id", "content", "owner", "due_date", "priority", "status", "source_ref"]

def load_documents(input_path):
    p = Path(input_path)
    if p.is_file():
        paths = [p]
    elif p.is_dir():
        paths = sorted(f for f in p.glob("*.json") if f.name != "manifest.json")
        if not paths:
            raise ValueError(f"目录中没有 .json 纪要文件: {p}")
    else:
        raise ValueError(f"输入不存在: {p}")
    docs = []
    for f in paths:
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise ValueError(f"{f} 不是合法的 JSON: {e}")
        errors, _ = validate_document(doc)
        if errors:
            raise ValueError(f"{f} 未通过校验（请先运行 validate_minutes.py 修复）: {'; '.join(errors)}")
        title = (doc.get("meeting") or {}).get("title") or f"meeting-{f.stem}"
        docs.append({"file": str(f), "doc": doc, "title": title})
    return docs

def safe_stem(title, date, used):
    base = f"{date or UNSPECIFIED}_{title}"
    for ch in ' /\\:*?"<>|\n\t\r':
        base = base.replace(ch, "-")
    base = base.strip("-. ") or "meeting"
    stem = base
    n = 2
    while stem in used:
        stem = f"{base}-{n}"
        n += 1
    used.add(stem)
    return stem

def fmt(v, fallback):
    return v if v else fallback

def render_markdown(doc):
    m = doc.get("meeting") or {}
    lines = [f"# 会议纪要：{fmt(m.get('title'), '未命名会议')}", ""]
    lines.append(f"- 日期：{fmt(m.get('date'), MISSING)}")
    if m.get("time"):
        lines.append(f"- 时间：{m['time']}")
    if m.get("location"):
        lines.append(f"- 地点：{m['location']}")
    att = m.get("attendees") or []
    lines.append(f"- 参会人：{'、'.join(att) if att else MISSING}")
    src = m.get("source_files") or []
    lines.append(f"- 来源材料：{'、'.join(src) if src else MISSING}")
    lines.append("")
    topics = doc.get("topics") or []
    if topics:
        lines.append("## 议题与讨论")
        lines.append("")
        for t in topics:
            lines.append(f"### {t.get('title', '')}")
            lines.append("")
            for d in t.get("discussion") or []:
                lines.append(f"- {d}")
            concl = t.get("conclusions") or []
            if concl:
                lines.append("")
                lines.append("**结论**")
                lines.append("")
                for c in concl:
                    lines.append(f"- {c}")
            lines.append("")
    decisions = doc.get("decisions") or []
    if decisions:
        lines.append("## 决策汇总")
        lines.append("")
        lines.append("| # | 决策内容 | 相关议题 | 负责人 |")
        lines.append("| --- | --- | --- | --- |")
        for i, d in enumerate(decisions, 1):
            lines.append(f"| {i} | {d.get('content', '')} | {fmt(d.get('topic'), '—')} | {fmt(d.get('owner'), UNASSIGNED)} |")
        lines.append("")
    actions = doc.get("action_items") or []
    if actions:
        lines.append("## 待办事项")
        lines.append("")
        lines.append("| ID | 事项 | 负责人 | 截止时间 | 优先级 | 状态 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for a in actions:
            lines.append(f"| {a.get('id', '')} | {a.get('content', '')} | {fmt(a.get('owner'), UNASSIGNED)} | {fmt(a.get('due_date'), MISSING)} | {fmt(a.get('priority'), UNSPECIFIED)} | {a.get('status', 'open')} |")
        lines.append("")
        pending = [a.get("id", "") for a in actions if not a.get("owner") or not a.get("due_date")]
        if pending:
            lines.append(f"> 提示：以下待办缺少负责人或截止时间，需人工确认：{'、'.join(pending)}")
            lines.append("")
    notes = doc.get("other_notes") or []
    if notes:
        lines.append("## 其他事项")
        lines.append("")
        for n in notes:
            lines.append(f"- {n}")
        lines.append("")
    unresolved = doc.get("unresolved") or []
    if unresolved:
        lines.append("## 未决问题")
        lines.append("")
        for u in unresolved:
            lines.append(f"- {u}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"

def render_csv(docs):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(CSV_COLUMNS)
    for entry in docs:
        doc = entry["doc"]
        for a in doc.get("action_items") or []:
            writer.writerow([
                entry["title"],
                a.get("id", ""),
                a.get("content", ""),
                a.get("owner") or UNASSIGNED,
                a.get("due_date") or MISSING,
                a.get("priority") or UNSPECIFIED,
                a.get("status", "open"),
                a.get("source_ref") or "",
            ])
    return buf.getvalue()

def render_index(docs):
    lines = ["# 会议纪要索引", ""]
    total_actions = 0
    total_unassigned = 0
    for e in docs:
        acts = e["doc"].get("action_items") or []
        unassigned = sum(1 for a in acts if not a.get("owner"))
        total_actions += len(acts)
        total_unassigned += unassigned
        decisions = e["doc"].get("decisions") or []
        lines.append(f"- [{e['title']}]({e['stem']}.md) — 决策 {len(decisions)} 条，待办 {len(acts)} 条（未指派 {unassigned} 条）")
    lines.append("")
    lines.append(f"合计：{len(docs)} 场会议，待办 {total_actions} 条，其中未指派 {total_unassigned} 条。")
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser(description="渲染会议纪要 Markdown/CSV/索引")
    ap.add_argument("--input", required=True, help="单个 minutes.json 或包含多个 .json 的目录")
    ap.add_argument("--output-dir", required=True, help="输出目录")
    ap.add_argument("--formats", default="md,csv", help="逗号分隔: md,csv,index")
    ap.add_argument("--overwrite", action="store_true", help="允许写入非空输出目录")
    args = ap.parse_args()

    try:
        formats = {f.strip() for f in args.formats.split(",") if f.strip()}
        invalid = formats - {"md", "csv", "index"}
        if invalid:
            raise ValueError(f"不支持的格式: {sorted(invalid)}（可选 md,csv,index）")
        docs = load_documents(args.input)
        out_dir = Path(args.output_dir)
        if out_dir.exists() and any(out_dir.iterdir()) and not args.overwrite:
            raise ValueError(f"输出目录非空: {out_dir}（使用 --overwrite 覆盖）")
        out_dir.mkdir(parents=True, exist_ok=True)

        used = set()
        for e in docs:
            e["stem"] = safe_stem(e["title"], (e["doc"].get("meeting") or {}).get("date"), used)

        outputs = []
        if "md" in formats:
            for e in docs:
                path = out_dir / f"{e['stem']}.md"
                path.write_text(render_markdown(e["doc"]), encoding="utf-8")
                outputs.append(str(path))
        if "csv" in formats:
            path = out_dir / "action-items.csv"
            path.write_text(render_csv(docs), encoding="utf-8-sig", newline="")
            outputs.append(str(path))
        if "index" in formats:
            if len(docs) > 1:
                path = out_dir / "index.md"
                path.write_text(render_index(docs), encoding="utf-8")
                outputs.append(str(path))
            else:
                print("警告: 仅一场会议，跳过 index 输出", file=sys.stderr)

        print(json.dumps({"status": "success", "meetings": len(docs), "outputs": outputs}, ensure_ascii=False))
    except ValueError as e:
        print(json.dumps({"status": "error", "reason": str(e)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
