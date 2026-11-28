#!/usr/bin/env python3
"""会议原始材料预处理脚本。

收集会议材料（txt/md 等文本文件、目录或 stdin 粘贴文本），清洗并按段落分块，
输出带来源标记的分块文件与 manifest.json，供语义提取阶段使用。

用法:
  python3 prepare_input.py --input meeting.txt --output-dir work
  python3 prepare_input.py --input ./transcripts --output-dir work --chunk-size 6000
  cat pasted.txt | python3 prepare_input.py --input - --output-dir work
退出码: 0 成功; 2 参数或输入错误
stdout: JSON 状态; 进度与警告写入 stderr
"""
import argparse
import json
import sys
from pathlib import Path

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".log", ".vtt", ".srt"}

def gather_files(inputs):
    if "-" in inputs:
        if len(inputs) > 1:
            raise ValueError("stdin (-) 不能与其他输入路径同时使用")
        text = sys.stdin.read()
        if not text.strip():
            raise ValueError("stdin 输入内容为空")
        return [("-", text)]
    files = []
    for item in inputs:
        p = Path(item)
        if p.is_file():
            if p.suffix.lower() not in TEXT_SUFFIXES:
                raise ValueError(f"不支持的文件类型: {p}（支持 {sorted(TEXT_SUFFIXES)}）")
            files.append(p)
        elif p.is_dir():
            found = [f for f in sorted(p.rglob("*")) if f.is_file() and f.suffix.lower() in TEXT_SUFFIXES]
            if not found:
                raise ValueError(f"目录中没有可用的文本文件: {p}")
            files.extend(found)
        else:
            raise ValueError(f"输入不存在: {p}")
    return files

def read_text(path):
    if isinstance(path, tuple):
        return path[1], "utf-8"
    raw = path.read_bytes()
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    print(f"警告: {path} 无法按 UTF-8/GB18030 解码，已用替换字符降级处理", file=sys.stderr)
    return raw.decode("utf-8", errors="replace"), "replace"

def clean_text(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    out = []
    blank = 0
    for ln in text.split("\n"):
        ln = ln.rstrip()
        if ln == "":
            blank += 1
            if blank <= 2:
                out.append(ln)
        else:
            blank = 0
            out.append(ln)
    return "\n".join(out).strip()

def split_long_block(block, max_chars):
    if len(block) <= max_chars:
        return [block]
    pieces = []
    buf = ""
    for ln in block.split("\n"):
        while len(ln) > max_chars:
            if buf:
                pieces.append(buf)
                buf = ""
            pieces.append(ln[:max_chars])
            ln = ln[max_chars:]
        if buf and len(buf) + 1 + len(ln) > max_chars:
            pieces.append(buf)
            buf = ln
        else:
            buf = f"{buf}\n{ln}" if buf else ln
    if buf:
        pieces.append(buf)
    return pieces

def make_chunks(text, chunk_size):
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    expanded = []
    for p in paragraphs:
        expanded.extend(split_long_block(p, chunk_size))
    chunks = []
    buf = ""
    for p in expanded:
        if buf and len(buf) + 2 + len(p) > chunk_size:
            chunks.append(buf)
            buf = p
        else:
            buf = f"{buf}\n\n{p}" if buf else p
    if buf:
        chunks.append(buf)
    return chunks

def main():
    ap = argparse.ArgumentParser(description="会议材料预处理：清洗、分块、生成 manifest")
    ap.add_argument("--input", nargs="+", required=True, help="文本文件、目录，或 - 表示 stdin")
    ap.add_argument("--output-dir", required=True, help="输出目录")
    ap.add_argument("--chunk-size", type=int, default=6000, help="每个分块最大字符数（默认 6000）")
    ap.add_argument("--force", action="store_true", help="允许写入非空输出目录")
    args = ap.parse_args()

    try:
        if args.chunk_size < 100 or args.chunk_size > 100000:
            raise ValueError("--chunk-size 必须在 100~100000 之间")
        sources = gather_files(args.input)
        out_dir = Path(args.output_dir)
        if out_dir.exists() and any(out_dir.iterdir()) and not args.force:
            raise ValueError(f"输出目录非空: {out_dir}（使用 --force 覆盖）")
        chunks_dir = out_dir / "chunks"
        chunks_dir.mkdir(parents=True, exist_ok=True)

        manifest_chunks = []
        all_files = []
        seq = 0
        total_chars = 0
        for entry in sources:
            if isinstance(entry, tuple):
                name = entry[0]
            else:
                name = entry.name
            text, enc = read_text(entry)
            cleaned = clean_text(text)
            if not cleaned:
                print(f"警告: {name} 清洗后为空，已跳过", file=sys.stderr)
                continue
            all_files.append(name)
            total_chars += len(cleaned)
            for piece in make_chunks(cleaned, args.chunk_size):
                seq += 1
                cid = f"chunk-{seq:03d}"
                cpath = chunks_dir / f"{cid}.md"
                cpath.write_text(f"<!-- chunk-id: {cid} | source: {name} -->\n\n{piece}\n", encoding="utf-8")
                manifest_chunks.append({"id": cid, "path": cpath.relative_to(out_dir).as_posix(), "source": name, "chars": len(piece)})
        if not manifest_chunks:
            raise ValueError("所有输入清洗后均为空，未生成分块")

        manifest = {
            "generated_by": "meeting-minutes/prepare_input.py",
            "chunk_size": args.chunk_size,
            "total_chars": total_chars,
            "files": all_files,
            "chunks": manifest_chunks,
        }
        manifest_path = out_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"status": "success", "output_dir": str(out_dir), "manifest": manifest_path.name, "total_chunks": len(manifest_chunks), "total_chars": total_chars}, ensure_ascii=False))
    except ValueError as e:
        print(json.dumps({"status": "error", "reason": str(e)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(2)

if __name__ == "__main__":
    main()
