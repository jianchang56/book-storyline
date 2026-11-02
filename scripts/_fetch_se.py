#!/usr/bin/env python3
"""从 Standard Ebooks 的 /text/single-page 抓取全文，按章节切分为带 第N章 标题的 Markdown，
再调用 prepare_book.py 生成标准 chapters/manifest/state。复用入口。"""
from __future__ import annotations
import argparse, json, re, sys, subprocess, shutil
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

SE_BASE = "https://standardebooks.org/ebooks/{slug}/text/single-page"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
BLOCK = {"p", "div", "section", "article", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}

class ChapterExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.chapters = []          # list of [text parts]
        self.cur = None             # current chapter buffer list
        self.section_stack = []     # stack of epub:type strings
        self.skip_heading = False   # skip the ordinal h2 inside a chapter
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        attrs_d = dict(attrs)
        etype = (attrs_d.get("epub:type", "") or "").lower()
        if tag == "section":
            self.section_stack.append(etype)
            if "chapter" in etype and "frontmatter" not in etype:
                self.cur = []
                self.chapters.append(self.cur)
                self.skip_heading = True
        if self.cur is not None:
            if tag in BLOCK:
                self.cur.append("\n")
            if tag in ("h1", "h2", "h3", "h4"):
                self.in_heading = True

    def handle_endtag(self, tag):
        if self.cur is not None and tag in BLOCK:
            self.cur.append("\n")
        if tag in ("h1", "h2", "h3", "h4"):
            self.in_heading = False
        if tag == "section" and self.section_stack:
            etype = self.section_stack.pop()
            if "chapter" in etype and "frontmatter" not in etype:
                self.cur = None

    def handle_data(self, data):
        if self.cur is not None and not self.in_heading:
            if self.skip_heading:
                self.skip_heading = False
                return
            if data.strip():
                self.cur.append(data)

def fetch(slug: str) -> str:
    # 先抓书籍页，提取真实的 single-page 文本链接（译本带译者段）
    page_url = f"https://standardebooks.org/ebooks/{slug}"
    req = Request(page_url, headers={"User-Agent": UA})
    with urlopen(req, timeout=120) as r:
        page = r.read().decode("utf-8", "replace")
    m = re.search(r'href="([^"]*text/single-page[^"]*)"', page)
    if not m:
        # 兜底：直接拼
        text_url = SE_BASE.format(slug=slug)
    else:
        text_url = m.group(1)
        if text_url.startswith("/"):
            text_url = "https://standardebooks.org" + text_url
    req2 = Request(text_url, headers={"User-Agent": UA})
    with urlopen(req2, timeout=180) as r:
        return r.read().decode("utf-8", "replace")

def extract_chapters(html: str) -> list[str]:
    p = ChapterExtractor()
    p.feed(html)
    out = []
    for buf in p.chapters:
        text = "".join(buf)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
        if text:
            out.append(text)
    return out

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("output")  # output/<slug> prepare dir
    ap.add_argument("--prepare-script", default="skills/book-storyline/scripts/prepare_book.py")
    ap.add_argument("--title", default="")
    args = ap.parse_args()

    html = fetch(args.slug)
    chapters = extract_chapters(html)
    if not chapters:
        print("错误: 未切出任何章节", file=sys.stderr); return 1
    title = args.title or args.slug.split("/")[-1]
    md = f"# {title}\n\n"
    for i, body in enumerate(chapters, 1):
        md += f"## 第{i}章\n\n{body}\n\n"
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir.parent / (out_dir.name + ".src.md")
    md_path.write_text(md, encoding="utf-8", newline="\n")
    print(f"切出 {len(chapters)} 章，已写入 {md_path}")
    # 调用 prepare_book
    cmd = [sys.executable, args.prepare_script, str(md_path), str(out_dir), "--force"]
    print("运行 prepare_book ...")
    rc = subprocess.run(cmd).returncode
    return rc

if __name__ == "__main__":
    raise SystemExit(main())
