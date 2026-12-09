#!/usr/bin/env python3
"""Compile ChinaComx translation introductions (content/*/_index.md) into academic PDFs via Typst."""

from __future__ import annotations

import datetime
import hashlib
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

import segno
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content"
STATIC_DIR = ROOT / "static"
OUT_DIR = STATIC_DIR / "pdfs"
IMG_CACHE_DIR = ROOT / "scripts" / ".img_cache"
BASE_URL = "https://chinacomx.github.io/translations"

MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def split_front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        return {}, text
    meta = yaml.safe_load(m.group(1)) or {}
    return meta, m.group(2)


def format_date(val) -> str:
    if not val:
        return ""
    if isinstance(val, (datetime.date, datetime.datetime)):
        return f"{val.day} {val.strftime('%B %Y')}"
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%B %d, %Y"):
        try:
            d = datetime.datetime.strptime(s, fmt)
            return f"{d.day} {d.strftime('%B %Y')}"
        except ValueError:
            pass
    return s


def typst_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def escape_typst_text(s: str) -> str:
    s = re.sub(r"\\([\[\]\(\)\*\_\#\.\-\!\`\\])", r"\1", s)
    for ch in ("\\", "#", "$", "@", "<", ">", "*", "_", "`", "[", "]"):
        s = s.replace(ch, "\\" + ch)
    return s


def resolve_image_path(src: str, slug: str) -> str | None:
    """Resolve local or remote image URL to a ROOT-relative path Typst can embed."""
    src = src.strip()
    if not src:
        return None

    # Remote image -> download & cache in scripts/.img_cache/
    if src.startswith(("http://", "https://")):
        IMG_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        parsed = urllib.parse.urlparse(src)
        ext = Path(parsed.path).suffix.lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
            ext = ".jpg"
        digest = hashlib.sha1(src.encode("utf-8")).hexdigest()[:16]
        cached = IMG_CACHE_DIR / f"{digest}{ext}"
        if not cached.exists():
            try:
                req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0 ChinaComxPDF/1.0"})
                with urllib.request.urlopen(req, timeout=12) as resp:
                    cached.write_bytes(resp.read())
            except Exception as exc:
                print(f"  [warn] Could not fetch image {src}: {exc}", file=sys.stderr)
                return None
        return "/" + cached.relative_to(ROOT).as_posix()

    # Local image (e.g., /images/..., /translations/images/..., or relative)
    rel = src.lstrip("/")
    if rel.startswith("translations/"):
        rel = rel[len("translations/"):]

    candidates = [
        STATIC_DIR / rel,
        CONTENT_DIR / slug / rel,
        ROOT / rel,
    ]
    for cand in candidates:
        if cand.is_file():
            return "/" + cand.relative_to(ROOT).as_posix()

    print(f"  [warn] Local image not found: {src}", file=sys.stderr)
    return None


def make_image_typst(src: str, slug: str, max_height: str = "78mm") -> str:
    resolved = resolve_image_path(src, slug)
    if not resolved:
        return ""
    return f'#align(center)[#box(stroke: 0.4pt + rgb("#d8d0c2"), inset: 2pt)[#image({typst_str(resolved)}, height: auto, width: auto, fit: "contain")]]'


def make_figure_image_typst(src: str, slug: str, max_h: str = "78mm") -> str:
    resolved = resolve_image_path(src, slug)
    if not resolved:
        return ""
    return f'#align(center)[#block(breakable: false)[#box(stroke: 0.4pt + rgb("#d8d0c2"), inset: 2pt)[#image({typst_str(resolved)}, height: {max_h}, fit: "contain")]]]'


def md_inline_to_typst(
    text: str,
    footnotes: dict[str, str],
    slug: str = "",
    allow_footnotes: bool = True,
    tokens: list[str] | None = None,
) -> str:
    """Convert inline Markdown (bold, italic, links, images, footnotes, <br>) to Typst markup."""
    is_root = tokens is None
    if tokens is None:
        tokens = []

    def stash(typst_frag: str) -> str:
        idx = len(tokens)
        tokens.append(typst_frag)
        return f"\x00TOK{idx}\x00"

    # 1. Footnote refs [^1]
    if allow_footnotes:
        def repl_fn(m: re.Match) -> str:
            key = m.group(1)
            fn_raw = footnotes.get(key, "")
            if not fn_raw:
                return ""
            fn_typ = md_inline_to_typst(fn_raw, footnotes, slug=slug, allow_footnotes=False, tokens=tokens)
            return stash(f"#footnote[{fn_typ}]")
        text = re.sub(r"\[\^([^\]]+)\]", repl_fn, text)

    # 2. Inline images ![alt](src) — MUST run before link regex
    def repl_img(m: re.Match) -> str:
        img_typ = make_figure_image_typst(m.group(2), slug, max_h="72mm")
        return stash(img_typ) if img_typ else ""
    text = MD_IMG_RE.sub(repl_img, text)

    # 3. Markdown links [label](url)
    def repl_link(m: re.Match) -> str:
        label = md_inline_to_typst(m.group(1), footnotes, slug=slug, allow_footnotes=False, tokens=tokens)
        url = m.group(2).strip()
        return stash(f"#link({typst_str(url)})[{label}]")
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", repl_link, text)

    # 4. Autolinks <https://...>
    def repl_auto(m: re.Match) -> str:
        url = m.group(1).strip()
        return stash(f"#link({typst_str(url)})[{escape_typst_text(url)}]")
    text = re.sub(r"<(https?://[^>]+)>", repl_auto, text)

    # 5. Inline HTML (<br>, <i>, <em>, <b>, <strong>, <img>)
    def repl_html_img(m: re.Match) -> str:
        sm = re.search(r'src=["\']([^"\']+)["\']', m.group(0), re.I)
        if not sm:
            return ""
        img_typ = make_figure_image_typst(sm.group(1), slug, max_h="72mm")
        return stash(img_typ) if img_typ else ""
    text = re.sub(r"<img\b[^>]*>", repl_html_img, text, flags=re.I)
    text = re.sub(r"<br\s*/?>", lambda _: stash("#linebreak()"), text, flags=re.I)
    text = re.sub(r"</?(?:i|em)>", "*", text, flags=re.I)
    text = re.sub(r"</?(?:b|strong)>", "**", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)

    # 6. Bold (**...** and __...__)
    def repl_bold(m: re.Match) -> str:
        inner = md_inline_to_typst(m.group(1), footnotes, slug=slug, allow_footnotes=allow_footnotes, tokens=tokens)
        return stash(f"#strong[{inner}]")
    text = re.sub(r"\*\*([^\*\n]+?)\*\*", repl_bold, text)
    text = re.sub(r"(?<![A-Za-z0-9_])__([^_\n]+?)__(?![A-Za-z0-9_])", repl_bold, text)

    # 7. Italic (*...* and _..._)
    def repl_emph(m: re.Match) -> str:
        inner = md_inline_to_typst(m.group(1), footnotes, slug=slug, allow_footnotes=allow_footnotes, tokens=tokens)
        return stash(f"#emph[{inner}]")
    text = re.sub(r"(?<!\*)\*([^\*\n]+?)\*(?!\*)", repl_emph, text)
    text = re.sub(r"(?<![A-Za-z0-9_])_([^_\n]+?)_(?![A-Za-z0-9_])", repl_emph, text)

    # 8. Escape remaining plain text
    escaped = escape_typst_text(text)

    # 9. Restore stashed tokens in reverse order at root
    if is_root:
        for i in range(len(tokens) - 1, -1, -1):
            escaped = escaped.replace(f"\x00TOK{i}\x00", tokens[i])
    return escaped


def extract_footnotes(body: str) -> tuple[str, dict[str, str]]:
    footnotes: dict[str, str] = {}
    lines = body.splitlines()
    kept: list[str] = []
    i = 0
    while i < len(lines):
        m = re.match(r"^\[\^([^\]]+)\]:\s*(.*)$", lines[i])
        if m:
            key = m.group(1)
            parts = [m.group(2).strip()]
            i += 1
            while i < len(lines) and (lines[i].startswith("    ") or lines[i].startswith("\t")):
                parts.append(lines[i].strip())
                i += 1
            footnotes[key] = " ".join(parts)
        else:
            kept.append(lines[i])
            i += 1
    return "\n".join(kept), footnotes


def clean_body_markdown(body: str) -> str:
    # Convert Hugo {{< figure src="..." caption="..." >}} to Markdown image + caption
    def repl_figure_sc(m: re.Match) -> str:
        attrs = m.group(1)
        src_m = re.search(r'src=["\']([^"\']+)["\']', attrs)
        cap_m = re.search(r'(?:caption|title)=["\']([^"\']+)["\']', attrs)
        out_parts = []
        if src_m:
            out_parts.append(f"![]({src_m.group(1)})")
        if cap_m:
            out_parts.append(f"*{cap_m.group(1)}*")
        return "\n\n".join(out_parts)

    body = re.sub(r"\{\{[<%]\s*figure\b([^}%>]*)[>%]\}\}", repl_figure_sc, body, flags=re.I)

    # Strip Hugo layout/structural shortcodes ({{< columns >}}, {{< tabs >}}, {{< section >}}, <--->)
    body = re.sub(r"\{\{[<%]\s*/?(?:columns|tabs?|section|hint|details|expand)\b[^}%>]*[>%]\}\}", "\n", body, flags=re.I)
    body = re.sub(r"^\s*<--->\s*$", "\n", body, flags=re.M)

    # Remove right-aligned HTML date line
    body = re.sub(r'<p\s+style="text-align:\s*right;?">.*?</p>', "", body, flags=re.I | re.S)
    # Remove "Read the translated lianhuanhua" heading
    body = re.sub(r"^##+\s*Read the translated[^\n]*\n?", "", body, flags=re.I | re.M)
    # Remove leading H1 title (rendered in Typst title block)
    body = re.sub(r"^\s*#\s+[^\n]+\n+", "", body, count=1)
    # Remove standalone horizontal rules (___ or --- or ***)
    body = re.sub(r"^\s*(?:_{3,}|-{3,}|\*{3,})\s*$", "", body, flags=re.M)
    return body.strip()


def is_table_sep(line: str) -> bool:
    s = line.strip()
    return bool(re.match(r"^\|?[\s:]*-{2,}[\s:]*(?:\|[\s:]*-{2,}[\s:]*)+\|?$", s))


def split_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def render_md_table(lines: list[str], footnotes: dict[str, str], slug: str) -> str:
    rows = [split_table_row(ln) for ln in lines if not is_table_sep(ln)]
    if not rows:
        return ""
    ncols = max(len(r) for r in rows)
    cells: list[str] = []
    for r_idx, row in enumerate(rows):
        padded = row + [""] * (ncols - len(row))
        for cell in padded:
            rendered = md_inline_to_typst(cell, footnotes, slug=slug)
            if r_idx == 0:
                cells.append(f"table.cell(fill: rgb(\"#faf8f4\"))[#strong[{rendered}]]")
            else:
                cells.append(f"[{rendered}]")
    col_spec = ", ".join(["1fr"] * ncols)
    body_cells = ",\n  ".join(cells)
    return (
        "#block(breakable: true, above: 0.6em, below: 0.6em)[\n"
        "#set text(size: 8.8pt)\n"
        "#set par(first-line-indent: 0pt, justify: false, leading: 0.58em)\n"
        f"#table(\n  columns: ({col_spec}),\n  stroke: 0.4pt + rgb(\"#d8d0c2\"),\n  inset: 6pt,\n  {body_cells}\n)\n"
        "]"
    )


def render_blockquote(raw_lines: list[str], footnotes: dict[str, str], slug: str) -> str:
    stripped = [re.sub(r"^\s*>\s?", "", ln) for ln in raw_lines]
    joined = "\n".join(stripped).strip()

    # GitHub/Hugo callouts like [!CAUTION], [!NOTE], [!WARNING]
    cm = re.match(r"^\[!(CAUTION|WARNING|NOTE|IMPORTANT|TIP)\]!?\s*(.*)$", joined, re.S | re.I)
    if cm:
        label = cm.group(1).upper()
        rest = cm.group(2).strip()
        rest_typ = md_inline_to_typst(" ".join(rest.splitlines()), footnotes, slug=slug)
        return (
            "#block(breakable: false, width: 100%, inset: (x: 11pt, y: 9pt), "
            "stroke: (left: 2pt + rgb(\"#c61826\"), rest: 0.4pt + rgb(\"#e3ddd2\")), "
            "fill: rgb(\"#faf8f4\"))[\n"
            "  #set par(first-line-indent: 0pt, justify: false, leading: 0.62em)\n"
            f"  #text(size: 8.5pt, weight: \"bold\", fill: rgb(\"#590d08\"))[{label}: ]#text(size: 9.2pt)[{rest_typ}]\n"
            "]"
        )

    # Figure/table showcase inside blockquote (used in houxiyouji & lichangkuan)
    has_media = bool(MD_IMG_RE.search(joined)) or any(is_table_sep(ln) for ln in stripped)
    if has_media:
        inner = md_lines_to_typst(stripped, footnotes, slug=slug, inside_box=True)
        return (
            "#block(breakable: false, width: 100%, inset: (x: 10pt, y: 9pt), "
            "stroke: 0.5pt + rgb(\"#e3ddd2\"), fill: rgb(\"#fdfcfa\"))[\n"
            "  #set par(first-line-indent: 0pt, justify: false, leading: 0.6em, spacing: 0.75em)\n"
            "  #set text(size: 9pt, fill: luma(50))\n"
            f"  {inner}\n"
            "]"
        )

    # Standard literary blockquote
    inner = md_lines_to_typst(stripped, footnotes, slug=slug, inside_box=True)
    return f"#quote(block: true)[\n{inner}\n]"


def md_lines_to_typst(
    lines: list[str],
    footnotes: dict[str, str],
    slug: str = "",
    cite_author: str = "",
    inside_box: bool = False,
) -> str:
    out: list[str] = []
    has_h2 = (not inside_box) and any(re.match(r"^##\s+", ln.strip()) for ln in lines)
    seen_heading = inside_box
    in_references = False
    just_saw_intro_heading = False
    headnote_count = 0

    norm_cite = re.sub(r"\W+", "", cite_author.lower())

    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        s = ln.strip()

        if not s:
            i += 1
            continue

        # 1. Heading (always its own block, even without trailing blank line)
        hm = re.match(r"^(#{2,6})\s+(.*)$", s)
        if hm and not inside_box:
            seen_heading = True
            level = min(len(hm.group(1)), 5)
            raw_heading = hm.group(2).strip()
            in_references = level == 2 and bool(
                re.match(r"^(references|bibliography|further reading|literatur|literaturverzeichnis)\b", raw_heading, re.I)
            )
            just_saw_intro_heading = bool(
                re.match(r"^(introductory note|introduction|translators?'?\s+introduction|zur einführung|einführung|einleitung)\b", raw_heading, re.I)
            )
            heading_txt = md_inline_to_typst(raw_heading, footnotes, slug=slug)
            out.append("=" * level + " " + heading_txt)
            i += 1
            continue

        # 2. Blockquote block
        if s.startswith(">"):
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i])
                i += 1
            out.append(render_blockquote(q_lines, footnotes, slug))
            continue

        # 3. Markdown pipe table
        if "|" in s and i + 1 < n and is_table_sep(lines[i + 1]):
            t_lines = [lines[i], lines[i + 1]]
            i += 2
            while i < n and "|" in lines[i].strip() and lines[i].strip():
                t_lines.append(lines[i])
                i += 1
            out.append(render_md_table(t_lines, footnotes, slug))
            continue

        # 4. Bullet list
        if re.match(r"^[-*]\s+", s):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                item_txt = re.sub(r"^\s*[-*]\s+", "", lines[i])
                items.append("- " + md_inline_to_typst(item_txt, footnotes, slug=slug))
                i += 1
            out.append("\n".join(items))
            continue

        # 5. Standalone image line (optionally followed by an italic caption on the next line)
        if MD_IMG_RE.fullmatch(s):
            m_img = MD_IMG_RE.fullmatch(s)
            img_typ = make_figure_image_typst(m_img.group(2), slug, max_h="82mm")
            if img_typ:
                out.append(img_typ)
            i += 1
            continue

        # 6. Regular paragraph (stop at blank line, heading, blockquote, list, table, or standalone image)
        p_lines = []
        while i < n:
            cur = lines[i].strip()
            if not cur:
                break
            if re.match(r"^#{2,6}\s+", cur) and not inside_box:
                break
            if cur.startswith(">") or re.match(r"^[-*]\s+", cur):
                break
            if "|" in cur and i + 1 < n and is_table_sep(lines[i + 1]):
                break
            if MD_IMG_RE.fullmatch(cur):
                break
            p_lines.append(cur)
            i += 1

        para = " ".join(p_lines)

        # Strip redundant byline directly under intro heading ONLY if it matches the displayed intro author
        if just_saw_intro_heading:
            just_saw_intro_heading = False
            norm_para = re.sub(r"\W+", "", para.lower())
            if norm_cite and norm_para == norm_cite:
                continue

        rendered = md_inline_to_typst(para, footnotes, slug=slug)

        if not seen_heading and has_h2 and headnote_count < 2:
            headnote_count += 1
            out.append(
                f'#block(inset: (left: 10pt, y: 2pt), stroke: (left: 1.5pt + rgb("#c61826")))['
                f'#set text(size: 9.5pt, fill: luma(55)); '
                f'#set par(first-line-indent: 0pt, leading: 0.65em); '
                f'{rendered}]'
            )
        elif in_references:
            out.append(f"#par(hanging-indent: 1.5em, first-line-indent: 0pt, justify: false)[{rendered}]")
        elif para.startswith("**") or para.startswith("__"):
            out.append(f"#par(first-line-indent: 0pt)[{rendered}]")
        else:
            out.append(rendered)

    return "\n\n".join(out)


def make_short_title(title: str) -> str:
    short = re.sub(r"\s*\(\d{4}[^)]*\)\s*$", "", title).strip()
    return short if len(short) <= 52 else short[:49].rstrip() + "…"


def make_running_author(author: str) -> str:
    if not author:
        return ""
    if len(author) <= 40:
        return author
    first = re.split(r",|\band\b|\bund\b|&", author)[0].strip()
    return f"{first} et al." if first else author[:37] + "…"


def prevent_orphan_year(title: str) -> str:
    return re.sub(r"\s+(\(\d{4}[^)]*\))$", "\u00a0\\1", title)


def build_one(slug: str, md_path: Path) -> Path:
    raw = md_path.read_text(encoding="utf-8")
    meta, body = split_front_matter(raw)

    title = str(meta.get("title") or slug).strip()
    translator = str(meta.get("translator") or "").strip()
    intro_author = str(meta.get("intro_author") or meta.get("author") or "").strip()
    cite_author = intro_author or translator
    pub_date = format_date(meta.get("date"))
    url = f"{BASE_URL}/{slug}/"

    body, footnotes = extract_footnotes(body)
    body = clean_body_markdown(body)
    typst_body = md_lines_to_typst(body.splitlines(), footnotes, slug=slug, cite_author=cite_author)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_out = OUT_DIR / f"{slug}_introduction.pdf"

    with tempfile.TemporaryDirectory(dir=ROOT / "scripts") as tmpdir:
        tmp = Path(tmpdir)
        qr_svg = tmp / "qr.svg"
        segno.make(url, error="m").save(str(qr_svg), border=0, dark="#1a1a1a")

        typ_file = tmp / f"{slug}.typ"
        typ_src = f"""#import "/scripts/intro_template.typ": chinacomx-article

#show: chinacomx-article.with(
  title: {typst_str(prevent_orphan_year(title))},
  short-title: {typst_str(make_short_title(title))},
  intro-author: {typst_str(intro_author)},
  translator: {typst_str(translator)},
  running-author: {typst_str(make_running_author(cite_author))},
  pub-date: {typst_str(pub_date)},
  url: {typst_str(url)},
  qr-path: {typst_str("/" + qr_svg.relative_to(ROOT).as_posix())},
)

{typst_body}
"""
        typ_file.write_text(typ_src, encoding="utf-8")
        subprocess.run(
            ["typst", "compile", "--root", str(ROOT), str(typ_file), str(pdf_out)],
            check=True,
        )

    return pdf_out


def main() -> None:
    targets = sys.argv[1:]
    if targets:
        slugs = targets
    else:
        slugs = sorted(p.parent.name for p in CONTENT_DIR.glob("*/_index.md"))

    for slug in slugs:
        md_path = CONTENT_DIR / slug / "_index.md"
        if not md_path.exists():
            print(f"Skipping {slug}: {md_path} not found", file=sys.stderr)
            continue
        out = build_one(slug, md_path)
        print(f"Built {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
