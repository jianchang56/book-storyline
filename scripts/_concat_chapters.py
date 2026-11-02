#!/usr/bin/env python3
"""把连续若干章拼成一个临时文件，便于一次读取多章原文。

用法：python scripts/_concat_chapters.py output/yswy 1 5 [输出路径]
章号从 1 开始，含首尾。
"""
from __future__ import annotations

import os
import sys


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    work, start, end = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    chap_dir = os.path.join(work, "chapters")
    files = sorted(os.listdir(chap_dir))
    out = sys.argv[4] if len(sys.argv) > 4 else os.path.join(work, "_batch.txt")
    parts = []
    for i in range(start, end + 1):
        name = f"{i:04d}.md"
        if name not in files:
            print(f"[WARN] 缺章 {name}")
            continue
        with open(os.path.join(chap_dir, name), encoding="utf-8") as f:
            parts.append(f"\n\n===== {name} =====\n\n" + f.read().strip())
    with open(out, "w", encoding="utf-8") as f:
        f.write("".join(parts))
    print(f"已拼接 {start}-{end} 章 -> {out}  共 {sum(len(p) for p in parts)} 字符")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
