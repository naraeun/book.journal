#!/usr/bin/env python3
"""
독서 기록 분석 스크립트
사용법: python scripts/analyze.py
결과:  analysis/stats.md, README.md의 통계 섹션 자동 갱신
"""

import re
import os
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime
from zoneinfo import ZoneInfo


def now_kst() -> datetime:
    """GitHub Actions(UTC)에서도 한국 시간 기준으로 연도/월을 판단한다."""
    return datetime.now(ZoneInfo("Asia/Seoul"))

try:
    from .author_utils import split_authors
except ImportError:
    from author_utils import split_authors

ROOT_DIR = Path(__file__).parent.parent
BOOKS_DIR = ROOT_DIR / "books"
ANALYSIS_DIR = ROOT_DIR / "analysis"
README_PATH = ROOT_DIR / "README.md"

ANALYSIS_DIR.mkdir(exist_ok=True)

# 책 외 콘텐츠: (README 표시 라벨, 목록 파일 경로) — 표에서 데이터 행 수를 센다
CONTENT_TABLE_SOURCES = [
    ("📺 드라마", "drama/drama.md"),
    ("📻 라디오 극장", "drama/radio_theater.md"),
    ("🎬 영화", "movie/movie.md"),
    ("🎭 연극/뮤지컬", "theater/theater.md"),
    ("🖼️ 전시회", "exhibition/exhibition.md"),
    ("☕ 차와 커피", "food/tea_coffee.md"),
    ("📖 웹툰", "webtoon/webtoon.md"),
    ("🎓 위대한 수업", "greatminds/greatminds.md"),
    ("🎙️ 팟캐스트", "podcast/podcast.md"),
    ("🎞️ 영상", "video/video.md"),
    ("🎼 음악 앨범", "music/albums.md"),
    ("🎵 음악회", "music/concerts.md"),
]

# 책 외 콘텐츠: (README 표시 라벨, 디렉터리 경로) — md 파일 개수를 센다
CONTENT_DIR_SOURCES = [
    ("✍️ 작가별 페이지", "authors"),
    ("📂 주제별 페이지", "topics"),
    ("⭐ 기억에 남는 책 (연도별)", "picks"),
]


def parse_table_rows(md_text: str) -> list[dict]:
    """마크다운 테이블에서 행 데이터 파싱"""
    rows = []
    lines = md_text.splitlines()

    header = None
    for line in lines:
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]

        # 헤더 행 감지 (반복 헤더 포함)
        if any(k in cells for k in ["제목", "번호", "월"]):
            header = cells
            continue
        # 구분선 건너뛰기
        if header and all(re.fullmatch(r"[-: ]+", c) for c in cells):
            continue
        if header and len(cells) >= 4:
            rows.append(dict(zip(header, cells)))

    return rows


def count_table_rows(md_text: str) -> int:
    """단일 표 마크다운에서 데이터 행 수를 센다 (첫 표만, 헤더/구분선 제외)"""
    count = 0
    header_seen = False
    for line in md_text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not header_seen:
            header_seen = True
            continue
        if all(re.fullmatch(r"[-: ]+", c) for c in cells):
            continue
        if any(cells):
            count += 1
    return count


def count_content_stats() -> list[tuple[str, int]]:
    """책 외 콘텐츠(드라마/영화/웹툰 등)의 항목 개수 집계"""
    results = []
    for label, rel_path in CONTENT_TABLE_SOURCES:
        path = ROOT_DIR / rel_path
        if path.exists():
            results.append((label, count_table_rows(path.read_text(encoding="utf-8"))))
    for label, rel_dir in CONTENT_DIR_SOURCES:
        dir_path = ROOT_DIR / rel_dir
        if dir_path.exists():
            results.append((label, len(list(dir_path.glob("*.md")))))
    return results


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_reread(row: dict) -> bool:
    """재독 행 여부 — 재독 날짜 컬럼이 있거나 연번호가 날짜 형식이면 재독"""
    return "재독 날짜" in row or bool(_DATE_RE.match(row.get("연번호", "")))


def load_all_books() -> list[dict]:
    """모든 연도 md 파일 로드 (재독 제외)"""
    all_books = []
    for md_file in sorted(BOOKS_DIR.glob("*.md")):
        year = md_file.stem
        if not year.isdigit():
            continue
        text = md_file.read_text(encoding="utf-8")
        rows = parse_table_rows(text)
        for row in rows:
            if is_reread(row):
                continue
            row["연도"] = int(year)
            all_books.append(row)
    return all_books


def analyze(books: list[dict]) -> dict:
    stats = {}

    # 연도별 독서량
    by_year = Counter(b["연도"] for b in books)
    stats["by_year"] = dict(sorted(by_year.items()))

    # 월별 독서량
    months = []
    for b in books:
        try:
            months.append(int(b.get("월", 0)))
        except ValueError:
            pass
    stats["by_month"] = {m: c for m, c in sorted(Counter(months).items()) if m > 0}

    # 카테고리 분포 (대분류만)
    categories = []
    for b in books:
        cat = b.get("카테고리", "")
        top = cat.split(">")[0].strip() if cat else "미분류"
        categories.append(top)
    stats["by_category"] = Counter(categories).most_common(15)

    # 카테고리 세부 분류 (대분류>중분류, 상위 20)
    sub_categories = []
    for b in books:
        cat = b.get("카테고리", "").strip()
        sub_categories.append(cat if cat else "미분류")
    stats["by_sub_category"] = Counter(sub_categories).most_common(20)

    # 연도별 카테고리 변화 추이
    year_cat = defaultdict(Counter)
    for b in books:
        cat = b.get("카테고리", "")
        top = cat.split(">")[0].strip() if cat else "미분류"
        year_cat[b["연도"]][top] += 1
    stats["year_category"] = {y: cat.most_common(5) for y, cat in sorted(year_cat.items())}

    # 작가별 권수 (상위 20) — 공저자는 개별 작가로 분리
    author_counter = Counter()
    for book in books:
        author_counter.update(split_authors(book.get("작가", "")))
    stats["by_author"] = author_counter.most_common(20)

    # 평균 독서 속도 (월 평균 권수)
    year_count = len(stats["by_year"])
    stats["avg_per_year"] = round(len(books) / year_count, 1) if year_count else 0
    stats["avg_per_month"] = round(len(books) / (year_count * 12), 1) if year_count else 0

    # 블로그·리뷰 연동률
    total = len(books)
    blog_linked = sum(1 for b in books if b.get("블로그", "").strip() not in ("", "-"))
    review_linked = sum(1 for b in books if b.get("리뷰", "").strip() not in ("", "-"))
    stats["blog_link_rate"] = (blog_linked, total)
    stats["review_link_rate"] = (review_linked, total)

    # 올해 월별 독서량
    current_year = now_kst().year
    current_year_books = [b for b in books if b["연도"] == current_year]
    monthly_current = Counter()
    for b in current_year_books:
        try:
            m = int(b.get("월", 0))
            if m > 0:
                monthly_current[m] += 1
        except ValueError:
            pass
    stats["current_year"] = current_year
    stats["current_year_monthly"] = dict(sorted(monthly_current.items()))

    # 총 독서량
    stats["total"] = total

    return stats


def render_bar(value: int, max_value: int, width: int = 20) -> str:
    filled = round(value / max_value * width) if max_value else 0
    return "█" * filled + "░" * (width - filled)


def generate_stats_md(stats: dict) -> str:
    now = now_kst().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# 📊 독서 통계",
        f"\n> 마지막 갱신: {now}\n",
        f"## 총 독서량: **{stats['total']}권**\n",
    ]

    # 연도별 독서량
    lines.append("## 연도별 독서량\n")
    lines.append("| 연도 | 권수 | 월평균 | 그래프 |")
    lines.append("|------|-----:|-------:|--------|")
    max_year_count = max(stats["by_year"].values()) if stats["by_year"] else 1
    current_year = now_kst().year
    current_month = now_kst().month
    for year, count in stats["by_year"].items():
        months = current_month if year == current_year else 12
        monthly_avg = round(count / months, 1)
        bar = render_bar(count, max_year_count)
        lines.append(f"| {year} | {count} | {monthly_avg} | `{bar}` |")

    # 월별 독서량
    lines.append("\n## 월별 독서량\n")
    lines.append("| 월 | 권수 | 그래프 |")
    lines.append("|---:|-----:|--------|")
    max_month_count = max(stats["by_month"].values()) if stats["by_month"] else 1
    for month, count in stats["by_month"].items():
        bar = render_bar(count, max_month_count)
        lines.append(f"| {month}월 | {count} | `{bar}` |")

    # 올해 월별 독서량
    current_year = stats["current_year"]
    current_monthly = stats["current_year_monthly"]
    if current_monthly:
        year_total = sum(current_monthly.values())
        lines.append(f"\n## {current_year}년 월별 독서량 (총 {year_total}권)\n")
        lines.append("| 월 | 권수 | 그래프 |")
        lines.append("|---:|-----:|--------|")
        max_cm = max(current_monthly.values())
        for month, count in current_monthly.items():
            bar = render_bar(count, max_cm)
            lines.append(f"| {month}월 | {count} | `{bar}` |")

    # 평균 독서 속도
    lines.append(f"\n## 평균 독서량\n")
    lines.append(f"- 연 평균: **{stats['avg_per_year']}권**")
    lines.append(f"- 월 평균: **{stats['avg_per_month']}권**")

    # 카테고리 분포
    lines.append("\n## 카테고리 분포 (상위 15)\n")
    lines.append("| 카테고리 | 권수 |")
    lines.append("|----------|-----:|")
    for cat, count in stats["by_category"]:
        lines.append(f"| {cat} | {count} |")

    # 카테고리 세부 분류
    lines.append("\n## 카테고리 세부 분류 (상위 20)\n")
    lines.append("| 카테고리 | 권수 |")
    lines.append("|----------|-----:|")
    for cat, count in stats["by_sub_category"]:
        lines.append(f"| {cat} | {count} |")

    # 연도별 카테고리 변화 추이
    lines.append("\n## 연도별 카테고리 변화 (상위 5)\n")
    for year, cats in stats["year_category"].items():
        year_total = sum(n for _, n in cats)
        cat_str = ", ".join(f"{c}({n}, {n/stats['by_year'][year]*100:.1f}%)" for c, n in cats)
        lines.append(f"- **{year}**: {cat_str}")

    # 작가별
    lines.append("\n## 많이 읽은 작가 (상위 20)\n")
    lines.append("| 작가 | 권수 | 작가 페이지 |")
    lines.append("|------|-----:|:-----------:|")
    authors_dir = Path(__file__).parent.parent / "authors"
    for author, count in stats["by_author"]:
        if author:
            # 작가 파일명: 공백 → _
            author_filename = author.replace(" ", "_") + ".md"
            author_path = authors_dir / author_filename
            if author_path.exists():
                link = f"[📖](../authors/{author_filename})"
            else:
                link = ""
            lines.append(f"| {author} | {count} | {link} |")

    # 블로그·리뷰 연동률
    blog_linked, total = stats["blog_link_rate"]
    review_linked, _ = stats["review_link_rate"]
    blog_rate = f"{blog_linked/total*100:.1f}%" if total else "0%"
    review_rate = f"{review_linked/total*100:.1f}%" if total else "0%"
    lines.append("\n## 블로그·리뷰 연동률\n")
    lines.append(f"| | 연동 권수 | 비율 |")
    lines.append(f"|---|---:|---:|")
    lines.append(f"| 네이버 블로그 | {blog_linked} | {blog_rate} |")
    lines.append(f"| 리뷰 | {review_linked} | {review_rate} |")
    lines.append(f"| 전체 | {total} | — |")

    return "\n".join(lines)


def update_author_pages(books: list[dict]):
    """authors/ 디렉토리의 작가별 파일을 갱신 (책 수, 목록 테이블)"""
    authors_dir = ROOT_DIR / "authors"
    if not authors_dir.exists():
        return

    # 작가별 책 목록 집계 — 작가 필드에 이름이 포함되면 매칭 (공저 포함)
    author_books: dict[str, list[dict]] = defaultdict(list)
    # 먼저 갱신 대상 작가명 목록 수집
    author_names = [f.stem.replace("_", " ") for f in authors_dir.glob("*.md")]
    for b in books:
        raw_author = b.get("작가", "").strip()
        if not raw_author:
            continue
        for name in author_names:
            if name in raw_author:
                author_books[name].append(b)

    # 기존 작가 파일만 갱신 (새 파일은 만들지 않음)
    for author_file in authors_dir.glob("*.md"):
        # 파일명에서 작가명 복원: _ → 공백
        author_name = author_file.stem.replace("_", " ")
        book_list = author_books.get(author_name, [])
        if not book_list:
            continue

        # 번호 내림차순 정렬
        book_list.sort(key=lambda b: int(b.get("번호", b.get("연번호", "0")) or "0"), reverse=True)

        total = len(book_list)
        lines = [
            f"# {author_name}",
            "",
            f"총 {total}권",
            "",
            "| 번호 | 제목 | 연도 | 카테고리 | 리뷰 |",
            "|:----:|------|:----:|----------|:----:|",
        ]
        for b in book_list:
            num = b.get("번호", b.get("연번호", ""))
            title = b.get("제목", "")
            year = b.get("연도", "")
            category = b.get("카테고리", "")
            review = b.get("리뷰", "").strip()
            # 리뷰 링크가 있으면 그대로 유지, 없으면 빈 칸
            review_cell = review if review and review != "-" else ""
            lines.append(f"| {num} | {title} | {year} | {category} | {review_cell} |")

        lines.append("")
        author_file.write_text("\n".join(lines), encoding="utf-8")

    print(f"✅ authors/ 작가 파일 갱신 완료 ({len(list(authors_dir.glob('*.md')))}개)")


def update_readme_block(marker_name: str, block_content: str, heading: str = ""):
    """README.md의 <!-- {marker_name}_START/END --> 블록 갱신 (없으면 새로 추가)"""
    marker_start = f"<!-- {marker_name}_START -->"
    marker_end = f"<!-- {marker_name}_END -->"

    if not README_PATH.exists():
        return

    content = README_PATH.read_text(encoding="utf-8")
    new_block = f"{marker_start}\n{block_content}\n{marker_end}"

    if marker_start in content:
        content = re.sub(
            rf"{re.escape(marker_start)}.*?{re.escape(marker_end)}",
            new_block,
            content,
            flags=re.DOTALL,
        )
    else:
        content = content.rstrip("\n")
        prefix = f"\n\n{heading}\n" if heading else "\n\n"
        content += f"{prefix}{new_block}\n"

    README_PATH.write_text(content, encoding="utf-8")
    print(f"✅ README.md {marker_name} 섹션 갱신 완료")


def main():
    print("📚 독서 기록 로딩 중...")
    books = load_all_books()
    print(f"   → {len(books)}권 로드됨 ({len(set(b['연도'] for b in books))}개 연도)")

    print("📊 분석 중...")
    stats = analyze(books)

    stats_md = generate_stats_md(stats)
    out_path = ANALYSIS_DIR / "stats.md"
    out_path.write_text(stats_md, encoding="utf-8")
    print(f"✅ {out_path} 생성 완료")

    # README 요약 (연도별 독서량만)
    summary_lines = [f"**총 {stats['total']}권** (2011–현재)\n"]
    summary_lines.append("| 연도 | 권수 |")
    summary_lines.append("|------|-----:|")
    for year, count in stats["by_year"].items():
        summary_lines.append(f"| {year} | {count} |")
    summary_lines.append("\n자세한 통계 → [analysis/stats.md](analysis/stats.md)")

    update_readme_block("STATS", "\n".join(summary_lines))

    # 작가 파일 갱신
    print("✍️ 작가 파일 갱신 중...")
    update_author_pages(books)

    # 콘텐츠 통계 (책 외 항목별 개수)
    print("📊 콘텐츠 통계 집계 중...")
    content_counts = count_content_stats()
    content_lines = ["| 콘텐츠 | 개수 |", "|--------|-----:|"]
    for label, count in content_counts:
        content_lines.append(f"| {label} | {count} |")
    update_readme_block(
        "CONTENT_STATS",
        "\n".join(content_lines),
        heading="## 콘텐츠 통계",
    )


if __name__ == "__main__":
    main()
