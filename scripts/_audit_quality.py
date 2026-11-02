#!/usr/bin/env python3
"""全库内容质量审计：找出结构错误、过度压缩与元数据缺失。

只读，不修改 content/。用法：
    python scripts/_audit_quality.py [content 目录]
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter

CN_NUM = "0-9一二三四五六七八九十百零〇两廿"
STD_TITLE = re.compile(rf"^第[{CN_NUM}]+[章回节篇卷部幕场]")
REQUIRED = ["README.md", "00-overview.md", "10-route.md", "20-full.md", "metadata.json"]


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def h2_titles(text: str) -> list[str]:
    return [ln[3:].strip() for ln in text.splitlines() if ln.startswith("## ")]


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "content"
    rows = []
    for slug in sorted(os.listdir(root)):
        d = os.path.join(root, slug)
        if not os.path.isdir(d):
            continue
        missing = [f for f in REQUIRED if not os.path.exists(os.path.join(d, f))]
        meta = {}
        mp = os.path.join(d, "metadata.json")
        if os.path.exists(mp):
            try:
                meta = json.loads(read(mp))
            except Exception:
                meta = {}
        full = os.path.join(d, "20-full.md")
        text = read(full) if os.path.exists(full) else ""
        titles = h2_titles(text)
        ch = meta.get("chapterCount") or 0
        std = sum(1 for t in titles if STD_TITLE.match(t))
        rows.append(
            {
                "slug": slug,
                "title": meta.get("title", slug),
                "author": meta.get("author", ""),
                "chapterCount": ch,
                "h2": len(titles),
                "chars": len(text),
                "per_chapter": (len(text) / ch) if ch else 0,
                "title_std_ratio": (std / len(titles)) if titles else 1.0,
                "missing": missing,
                "has_tagline": bool(meta.get("subtitle") or meta.get("tagline")),
                "genres": meta.get("genres", []),
                "first_titles": titles[:3],
            }
        )

    manifest_mismatch = []
    for r in rows:
        man = os.path.join("output", r["slug"], "manifest.json")
        if not os.path.exists(man):
            continue
        try:
            mc = json.loads(read(man)).get("chapter_count")
        except Exception:
            continue
        if mc is not None and mc != r["chapterCount"]:
            manifest_mismatch.append((r["slug"], r["title"], r["chapterCount"], mc))

    def bucket(lo, hi):
        return [r for r in rows if lo <= r["per_chapter"] < hi]

    print(f"审计目录: {root}")
    print(f"书籍总数: {len(rows)}  总章数: {sum(r['chapterCount'] for r in rows)}")
    print(f"总字数: {sum(r['chars'] for r in rows):,}")

    print("\n=== A. 章节数 / H2 不一致（结构错误）===")
    a = [r for r in rows if r["chapterCount"] != r["h2"]]
    for r in a:
        print(f"  {r['slug']:22} metadata={r['chapterCount']:4} h2={r['h2']:4}")
    print(f"  合计 {len(a)} 本")

    print("\n=== B. 章节数与预处理 manifest 不符 ===")
    for slug, title, c, m in manifest_mismatch:
        print(f"  {slug:22} {title[:12]:14} content={c:4} manifest={m:4}")
    print(f"  合计 {len(manifest_mismatch)} 本")

    print("\n=== C. 章节标题规范率 < 50%（疑似自造标题）===")
    c = [r for r in rows if r["title_std_ratio"] < 0.5]
    for r in c:
        print(f"  {r['slug']:22} {r['title'][:12]:14} {r['h2']:4}章 规范率{r['title_std_ratio']:.0%} 例:{r['first_titles']}")
    print(f"  合计 {len(c)} 本")

    print("\n=== D. 字/章 < 200（过度压缩，需重做）===")
    d = sorted([r for r in rows if r["per_chapter"] < 200], key=lambda x: x["per_chapter"])
    for r in d:
        print(f"  {r['slug']:22} {r['title'][:12]:14} ch={r['chapterCount']:4} {r['per_chapter']:6.0f} 字/章  共{r['chars']:6,}字")
    print(f"  合计 {len(d)} 本")

    print("\n=== E. 字/章 200-300（偏浅，观察）===")
    e = sorted(bucket(200, 300), key=lambda x: x["per_chapter"])
    print(f"  合计 {len(e)} 本: " + ", ".join(f"{r['slug']}({r['per_chapter']:.0f})" for r in e))

    print("\n=== F. 缺必需文件 ===")
    f = [r for r in rows if r["missing"]]
    for r in f:
        print(f"  {r['slug']:22} 缺: {r['missing']}")
    print(f"  合计 {len(f)} 本")

    print("\n=== G. 缺 subtitle/tagline ===")
    g = [r for r in rows if not r["has_tagline"]]
    print(f"  合计 {len(g)} 本（占 {len(g) / len(rows):.0%}）")
    if g:
        print("  " + ", ".join(r["slug"] for r in g))

    print("\n=== I. 章节数 <= 8 且总字数 < 6000（疑似整本压成几段，需人工核对）===")
    i = [r for r in rows if r["chapterCount"] <= 8 and r["chars"] < 6000]
    for r in i:
        print(f"  {r['slug']:22} {r['title'][:14]:16} ch={r['chapterCount']:3} 共{r['chars']:6,}字  例:{r['first_titles']}")
    print(f"  合计 {len(i)} 本")

    print("\n=== H. 疑似同一本书的多个 slug ===")
    by_title: dict[str, list[str]] = {}
    for r in rows:
        by_title.setdefault(r["title"], []).append(r["slug"])
    for t, slugs in by_title.items():
        if len(slugs) > 1:
            print(f"  {t}: {slugs}")
    norm: dict[str, list[str]] = {}
    for r in rows:
        key = re.sub(r"[·・\s《》]", "", r["title"])
        norm.setdefault(key, []).append(r["slug"])
    for k, slugs in norm.items():
        if len(slugs) > 1:
            print(f"  [近似] {k}: {slugs}")

    out = os.path.join("output", "_quality_audit.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "rows": rows,
                "manifest_mismatch": manifest_mismatch,
                "structural": [r["slug"] for r in a],
                "self_invented_titles": [r["slug"] for r in c],
                "over_compressed": [r["slug"] for r in d],
                "shallow": [r["slug"] for r in e],
                "missing_files": [r["slug"] for r in f],
                "no_tagline": [r["slug"] for r in g],
                "low_chapter_suspects": [r["slug"] for r in i],
            },
            fh,
            ensure_ascii=False,
            indent=1,
        )
    print(f"\n明细已写入 {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
