#!/usr/bin/env python3
"""把 output/<dir>/summaries/*.md 按序拼接为 content/<slug>/20-full.md，
并复制 manifest.json 到 content/<slug>/source/manifest.json。
机械拼接部分，避免占用子代理做无意义的重复劳动。"""
from __future__ import annotations
import argparse, json, shutil
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")   # output/<dir>
    ap.add_argument("slug")      # content/<slug>
    ap.add_argument("title")     # 书名，如 巴黎圣母院
    args = ap.parse_args()

    summ = Path(args.out_dir) / "summaries"
    files = sorted(summ.glob("*.md"))
    if not files:
        print("错误: 没有摘要文件", flush=True)
        return 1

    manifest = json.loads((Path(args.out_dir) / "manifest.json").read_text(encoding="utf-8"))
    chapters = manifest["chapters"]
    if len(chapters) != len(files):
        print(f"错误: 摘要数({len(files)}) 与 manifest 章节数({len(chapters)}) 不一致", flush=True)
        return 1

    book_dir = Path("content") / args.slug
    book_dir.mkdir(parents=True, exist_ok=True)

    parts = [f"# 《{args.title}》：完整梗概", ""]
    for ch, f in zip(chapters, files):
        body = f.read_text(encoding="utf-8").strip()
        if not body:
            print(f"错误: {f} 为空", flush=True)
            return 1
        parts.append(f"## {ch['title']}")
        parts.append("")
        parts.append(body)
        parts.append("")
    (book_dir / "20-full.md").write_text("\n".join(parts).rstrip() + "\n",
                                         encoding="utf-8", newline="\n")

    src = book_dir / "source"
    src.mkdir(exist_ok=True)
    shutil.copyfile(Path(args.out_dir) / "manifest.json", src / "manifest.json")

    total = sum(len(f.read_text(encoding="utf-8")) for f in files)
    print(f"OK: {book_dir}/20-full.md  {len(files)} 章  摘要总字数 {total}  预计 {max(1,-(-total//400))} 分钟")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
