#!/usr/bin/env python3
"""把 output/zyf 的单文件正文按「单独一行的中文数字」切成 41 章。

罪与罚原书结构：第一部 7 章、第二部 7 章、第三部 6 章、第四部 6 章、
第五部 5 章、第六部 8 章、尾声 2 章，共 41 章。

前置的「内容提要 / 作品赏析 / 译序」会被丢弃，只保留正文。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone

WORK = "output/zyf"
SRC = os.path.join(WORK, "chapters", "0001.md")
CHAP_DIR = os.path.join(WORK, "chapters")

CN = "零一二三四五六七八九十"
NUM_LINE = re.compile(rf"^[{CN}]+$")
DIVIDER = re.compile(r"^-{3,}$")

# 每部的章数，用于把重复出现的「一、二、三」还原成部内位置
PART_SIZES = [7, 7, 6, 6, 5, 8, 2]
PART_NAMES = ["第一部", "第二部", "第三部", "第四部", "第五部", "第六部", "尾声"]


def main() -> int:
    text = open(SRC, encoding="utf-8").read()
    lines = text.splitlines()

    marks = [(i, ln.strip()) for i, ln in enumerate(lines) if NUM_LINE.match(ln.strip())]
    if len(marks) != sum(PART_SIZES):
        raise SystemExit(f"分章标记数 {len(marks)} 与预期 {sum(PART_SIZES)} 不符，中止")

    shutil.copyfile(SRC, os.path.join(WORK, "_full_backup.md"))
    for f in os.listdir(CHAP_DIR):
        os.remove(os.path.join(CHAP_DIR, f))

    chapters = []
    for k, (start, _label) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else len(lines)
        body_lines = []
        for ln in lines[start + 1 : end]:
            s = ln.strip()
            if DIVIDER.match(s):
                continue
            body_lines.append(ln.rstrip())
        body = "\n".join(body_lines).strip()
        body = re.sub(r"\n{3,}", "\n\n", body)
        idx = k + 1
        chapters.append((idx, body, len(body)))

    total = 0
    manifest_chapters = []
    for idx, body, n in chapters:
        name = f"{idx:04d}.md"
        path = os.path.join(CHAP_DIR, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(body + "\n")
        total += n
        manifest_chapters.append(
            {
                "index": idx,
                "title": f"第{idx}章",
                "source": f"{WORK}/_full_backup.md",
                "output_file": f"chapters/{name}",
                "characters": n,
                "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            }
        )

    manifest = {
        "schema_version": 1,
        "source": f"{WORK}/_full_backup.md",
        "source_type": "txt",
        "chapter_detection": "text-headings",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "chapter_count": len(manifest_chapters),
        "chapters": manifest_chapters,
    }
    with open(os.path.join(WORK, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    print(f"切出 {len(chapters)} 章，正文合计 {total} 字符")
    print("章节字数：")
    for idx, _, n in chapters:
        print(f"  {idx:2d}: {n}", end="\n" if idx % 6 == 0 else "  ")
    print()
    # 部结构对照
    pos = 0
    for name, size in zip(PART_NAMES, PART_SIZES):
        print(f"{name}: 第 {pos + 1}-{pos + size} 章")
        pos += size
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
