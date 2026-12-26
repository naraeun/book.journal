#!/usr/bin/env python3
"""
picks/YYYY.md 파일들을 읽어 picks/index.md 를 생성한다.
사용법: python scripts/generate_picks_index.py
"""
import re
from pathlib import Path

PICKS = Path(__file__).resolve().parent.parent / "picks"


def parse(path):
    text = path.read_text(encoding="utf-8")
    blog = re.search(r"\*\*블로그\*\*: (\[Link\]\([^)]*\))", text)
    items = re.findall(
        r"^## (.+?) — (.+?)\n\s*(\[#\d+\]\([^)]*\)|\\#\d+)", text, re.M
    )
    return (blog.group(1) if blog else None), items


def main():
    out = [
        "# 연도별 기억에 남는 책",
        "",
        "연도별 picks 페이지 모음. 연도를 누르면 해당 연도 글로, 책 제목을 누르면 리뷰로 이동한다.",
        "",
    ]
    for f in sorted(PICKS.glob("[0-9][0-9][0-9][0-9].md"), reverse=True):
        blog, items = parse(f)
        out += [f"## [{f.stem}]({f.name}) ({len(items)}권)", ""]
        if blog:
            out.append(f"- 블로그: {blog}")
        for title, author, ref in items:
            m = re.match(r"\[#\d+\]\(([^)]*)\)", ref)
            out.append(f"- [{title}]({m.group(1)}) — {author}" if m else f"- {title} — {author}")
        out.append("")
    (PICKS / "index.md").write_text("\n".join(out), encoding="utf-8")
    print(f"생성: {PICKS / 'index.md'}")


if __name__ == "__main__":
    main()
