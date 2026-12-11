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
from markdown_it import MarkdownIt
from markdown_it.token import Token

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content"
STATIC_DIR = ROOT / "static"
OUT_DIR = STATIC_DIR / "pdfs"
IMG_CACHE_DIR = ROOT / "scripts" / ".img_cache"
BASE_URL = "https://chinacomx.github.io/translations"

MD = MarkdownIt("commonmark", {"html": True, "breaks": False}).enable("table").enable("strikethrough")

REF_HEADING_RE = re.compile(
    r"\b(?:references?|bibliography|further readings?|works cited|literatur|literaturverzeichnis)\b",
    re.I,
)
NON_REF_NOTE_RE = re.compile(
    r"^(?:Die vorliegenden Übersetzungen|We have taken much effort|Wir haben uns sehr bemüht|Please note)\b",
    re.I,
)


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
    for ch in ("\\", "#", "$", "@", "<", ">", "*", "_", "`", "[", "]"):
        s = s.replace(ch, "\\" + ch)
    return s


def normalize_name(s: str) -> str:
    return re.sub(r"\W+", "", re.sub(r"\b(?:and|und)\b|&", "and", s.lower()))


def resolve_image_path(src: str, slug: str) -> str | None:
    """Resolve local or remote image URL to a ROOT-relative path Typst can embed."""
    src = src.strip()
    if not src:
        return None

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
                req = urllib.request.Request(
                    src,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                        "Referer": "https://chinacomx.github.io/",
                    },
                )
                with urllib.request.urlopen(req, timeout=12) as resp:
                    cached.write_bytes(resp.read())
            except Exception as exc:
                print(f"  [warn] Could not fetch image {src}: {exc}", file=sys.stderr)
                return None
        return "/" + cached.relative_to(ROOT).as_posix()

    rel = src.lstrip("/")
    if rel.startswith("translations/"):
        rel = rel[len("translations/"):]

    for cand in (STATIC_DIR / rel, CONTENT_DIR / slug / rel, ROOT / rel):
        if cand.is_file():
            return "/" + cand.relative_to(ROOT).as_posix()

    print(f"  [warn] Local image not found: {src}", file=sys.stderr)
    return None


def make_image_typst(src: str, slug: str, max_h: str = "76mm") -> str:
    resolved = resolve_image_path(src, slug)
    if not resolved:
        return ""
    return (
        f'#align(center)[#block(breakable: false)['
        f'#box(stroke: 0.4pt + rgb("#d8d0c2"), inset: 2pt)['
        f'#image({typst_str(resolved)}, height: {max_h}, fit: "contain")]]]'
    )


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
    def repl_figure_sc(m: re.Match) -> str:
        attrs = m.group(1)
        src_m = re.search(r'src=["\']([^"\']+)["\']', attrs)
        cap_m = re.search(r'(?:caption|title)=["\']([^"\']+)["\']', attrs)
        parts = []
        if src_m:
            parts.append(f"![]({src_m.group(1)})")
        if cap_m:
            parts.append(f"*{cap_m.group(1)}*")
        return "\n\n".join(parts)

    body = re.sub(r"\{\{[<%]\s*figure\b([^}%>]*)[>%]\}\}", repl_figure_sc, body, flags=re.I)
    body = re.sub(r"\{\{[<%]\s*/?(?:columns|tabs?|section|hint|details|expand)\b[^}%>]*[>%]\}\}", "\n\n", body, flags=re.I)
    body = re.sub(r"^\s*<--->\s*$", "\n\n", body, flags=re.M)
    body = re.sub(r'<p\s+style="text-align:\s*right;?">.*?</p>', "", body, flags=re.I | re.S)
    body = re.sub(r"^##+\s*(?:Read the translated|Lese die übersetzten)[^\n]*\n?", "", body, flags=re.I | re.M)
    body = re.sub(r"^\s*#\s+[^\n]+\n+", "", body, count=1)
    body = re.sub(r"^\s*(?:_{3,}|-{3,}|\*(?:\s*\*)*)\s*$", "", body, flags=re.M)
    body = body.replace("\\'", "'").replace('\\"', '"')
    body = re.sub(r"^(#{2,6})\s+(.+)$", r"\n\1 \2\n", body, flags=re.M)
    return body.strip()


def render_inline_text(text: str, footnotes: dict[str, str], slug: str, allow_footnotes: bool = True) -> str:
    if not allow_footnotes or "[^" not in text:
        return escape_typst_text(text)

    parts: list[str] = []
    pos = 0
    for m in re.finditer(r"\[\^([^\]]+)\]", text):
        if m.start() > pos:
            parts.append(escape_typst_text(text[pos:m.start()]))
        key = m.group(1)
        fn_raw = footnotes.get(key, "")
        if fn_raw:
            fn_tokens = MD.parseInline(fn_raw, {})
            fn_typ = render_inline_children(fn_tokens[0].children or [], footnotes, slug, allow_footnotes=False)
            parts.append(f"#footnote[{fn_typ}]")
        pos = m.end()
    if pos < len(text):
        parts.append(escape_typst_text(text[pos:]))
    return "".join(parts)


def render_inline_children(
    children: list[Token],
    footnotes: dict[str, str],
    slug: str,
    allow_footnotes: bool = True,
) -> str:
    out: list[str] = []
    for tok in children:
        t = tok.type
        if t == "text":
            out.append(render_inline_text(tok.content, footnotes, slug, allow_footnotes))
        elif t == "code_inline":
            out.append(f"#raw({typst_str(tok.content)})")
        elif t == "softbreak":
            out.append(" ")
        elif t == "hardbreak":
            out.append("#linebreak();")
        elif t == "em_open":
            out.append("#emph[")
        elif t == "em_close":
            out.append("];")
        elif t == "strong_open":
            out.append("#strong[")
        elif t == "strong_close":
            out.append("];")
        elif t == "s_open":
            out.append("#strike[")
        elif t == "s_close":
            out.append("];")
        elif t == "link_open":
            href = tok.attrGet("href") or ""
            out.append(f"#link({typst_str(href)})[")
        elif t == "link_close":
            out.append("];")
        elif t == "image":
            src = tok.attrGet("src") or ""
            img_typ = make_image_typst(src, slug, max_h="74mm")
            if img_typ:
                out.append(img_typ)
        elif t == "html_inline":
            raw = tok.content.strip()
            if re.match(r"^<br\s*/?>$", raw, re.I):
                out.append("#linebreak();")
            elif re.match(r"^<(?:i|em)>$", raw, re.I):
                out.append("#emph[")
            elif re.match(r"^</(?:i|em)>$", raw, re.I):
                out.append("];")
            elif re.match(r"^<(?:b|strong)>$", raw, re.I):
                out.append("#strong[")
            elif re.match(r"^</(?:b|strong)>$", raw, re.I):
                out.append("];")
            elif re.match(r"^<img\b", raw, re.I):
                sm = re.search(r'src=["\']([^"\']+)["\']', raw, re.I)
                if sm:
                    img_typ = make_image_typst(sm.group(1), slug, max_h="74mm")
                    if img_typ:
                        out.append(img_typ)
    return "".join(out)


def find_close(tokens: list[Token], start: int, open_type: str, close_type: str) -> int:
    depth = 0
    for j in range(start, len(tokens)):
        if tokens[j].type == open_type:
            depth += 1
        elif tokens[j].type == close_type:
            depth -= 1
            if depth == 0:
                return j
    return len(tokens) - 1


def render_table_tokens(tokens: list[Token], footnotes: dict[str, str], slug: str) -> str:
    rows: list[tuple[bool, list[str]]] = []
    in_head = False
    cur_row: list[str] = []

    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.type == "thead_open":
            in_head = True
        elif tok.type == "thead_close":
            in_head = False
        elif tok.type == "tr_open":
            cur_row = []
        elif tok.type == "tr_close":
            rows.append((in_head, cur_row))
        elif tok.type in ("th_open", "td_open"):
            close_t = "th_close" if tok.type == "th_open" else "td_close"
            end_c = find_close(tokens, i, tok.type, close_t)
            cell_parts = []
            for k in range(i + 1, end_c):
                if tokens[k].type == "inline":
                    cell_parts.append(render_inline_children(tokens[k].children or [], footnotes, slug))
            cur_row.append(" ".join(cell_parts))
            i = end_c
        i += 1

    if not rows:
        return ""
    ncols = max(len(r[1]) for r in rows)
    cells: list[str] = []
    for is_hdr, row in rows:
        padded = row + [""] * (ncols - len(row))
        for cell in padded:
            if is_hdr:
                cells.append(f'table.cell(fill: rgb("#faf8f4"))[#strong[{cell}]]')
            else:
                cells.append(f"[{cell}]")

    col_spec = ", ".join(["1fr"] * ncols)
    body_cells = ",\n  ".join(cells)
    return (
        "#block(breakable: true, above: 0.6em, below: 0.6em)[\n"
        "#set text(size: 8.8pt)\n"
        "#set par(first-line-indent: 0pt, justify: false, leading: 0.58em)\n"
        f"#table(\n  columns: ({col_spec}),\n  stroke: 0.4pt + rgb(\"#d8d0c2\"),\n  inset: 6pt,\n  {body_cells}\n)\n"
        "]"
    )


def render_bib_lines(raw_text: str, footnotes: dict[str, str], slug: str) -> tuple[list[str], bool]:
    """Split a reference paragraph on single newlines / <br> and render each entry with #bib-entry."""
    cleaned = re.sub(r"<br\s*/?>", "\n", raw_text, flags=re.I)
    entries = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    out_blocks: list[str] = []
    still_in_refs = True
    for ent in entries:
        ent_in = MD.parseInline(ent, {})
        ent_typ = render_inline_children(ent_in[0].children or [], footnotes, slug)
        if not ent_typ.strip():
            continue
        if NON_REF_NOTE_RE.match(ent):
            still_in_refs = False
            out_blocks.append(ent_typ)
        else:
            out_blocks.append(f"#bib-entry[{ent_typ}]")
    return out_blocks, still_in_refs


def render_blocks(
    tokens: list[Token],
    footnotes: dict[str, str],
    slug: str,
    cite_author: str = "",
    inside_box: bool = False,
) -> str:
    out: list[str] = []
    has_h2 = (not inside_box) and any(t.type == "heading_open" and t.tag == "h2" for t in tokens)
    seen_heading = inside_box
    in_references = False
    just_saw_h2 = False
    headnote_count = 0
    norm_cite = normalize_name(cite_author)

    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        t = tok.type

        if t == "heading_open":
            end_h = find_close(tokens, i, "heading_open", "heading_close")
            level = min(int(tok.tag[1]), 5)
            inline_tok = tokens[i + 1] if i + 1 < end_h and tokens[i + 1].type == "inline" else None
            raw_heading = inline_tok.content.strip() if inline_tok else ""
            if not inside_box:
                seen_heading = True
                if REF_HEADING_RE.search(raw_heading):
                    in_references = True
                elif level == 2:
                    in_references = False
                just_saw_h2 = (level == 2 and not in_references)
            heading_typ = render_inline_children(inline_tok.children or [], footnotes, slug) if inline_tok else ""
            out.append("=" * level + " " + heading_typ)
            i = end_h + 1
            continue

        if t == "table_open":
            end_t = find_close(tokens, i, "table_open", "table_close")
            tbl = render_table_tokens(tokens[i + 1 : end_t], footnotes, slug)
            if tbl:
                out.append(tbl)
            i = end_t + 1
            continue

        if t == "blockquote_open":
            end_q = find_close(tokens, i, "blockquote_open", "blockquote_close")
            inner_tokens = tokens[i + 1 : end_q]

            first_inline = next((x for x in inner_tokens if x.type == "inline"), None)
            callout_m = (
                re.match(r"^\[!(CAUTION|WARNING|NOTE|IMPORTANT|TIP)\][\s!]*(?:Note:\s*)?(.*)$", first_inline.content.strip(), re.I | re.S)
                if first_inline
                else None
            )
            if callout_m:
                label = callout_m.group(1).upper()
                rest_md = callout_m.group(2).strip()
                rest_inline = MD.parseInline(rest_md, {})
                rest_typ = render_inline_children(rest_inline[0].children or [], footnotes, slug)
                out.append(
                    '#block(breakable: false, width: 100%, inset: (x: 11pt, y: 9pt), '
                    'stroke: (left: 2pt + rgb("#c61826"), rest: 0.4pt + rgb("#e3ddd2")), '
                    'fill: rgb("#faf8f4"))[\n'
                    '  #set par(first-line-indent: 0pt, justify: false, leading: 0.62em)\n'
                    f'  #text(size: 8.5pt, weight: "bold", fill: rgb("#590d08"))[{label}: ]#text(size: 9.2pt)[{rest_typ}]\n'
                    ']'
                )
            else:
                has_media = any(
                    x.type == "table_open"
                    or (x.type == "inline" and any(c.type == "image" for c in (x.children or [])))
                    for x in inner_tokens
                )
                inner_typ = render_blocks(inner_tokens, footnotes, slug, inside_box=True)
                if has_media:
                    out.append(
                        '#block(breakable: false, width: 100%, inset: (x: 10pt, y: 9pt), '
                        'stroke: 0.5pt + rgb("#e3ddd2"), fill: rgb("#fdfcfa"))[\n'
                        '  #set par(first-line-indent: 0pt, justify: false, leading: 0.6em, spacing: 0.75em)\n'
                        '  #set text(size: 9pt, fill: luma(50))\n'
                        f'  {inner_typ}\n'
                        ']'
                    )
                else:
                    out.append(f"#quote(block: true)[\n{inner_typ}\n]")
            i = end_q + 1
            continue

        if t in ("bullet_list_open", "ordered_list_open"):
            close_t = "bullet_list_close" if t == "bullet_list_open" else "ordered_list_close"
            prefix = "- " if t == "bullet_list_open" else "+ "
            end_l = find_close(tokens, i, t, close_t)
            items: list[str] = []
            k = i + 1
            while k < end_l:
                if tokens[k].type == "list_item_open":
                    end_li = find_close(tokens, k, "list_item_open", "list_item_close")
                    li_typ = render_blocks(tokens[k + 1 : end_li], footnotes, slug, inside_box=True)
                    if in_references and not inside_box:
                        out.append(f"#bib-entry[{li_typ}]")
                    else:
                        items.append(prefix + li_typ.replace("\n\n", "\n  "))
                    k = end_li + 1
                else:
                    k += 1
            if items:
                out.append("\n".join(items))
            i = end_l + 1
            continue

        if t == "paragraph_open":
            end_p = find_close(tokens, i, "paragraph_open", "paragraph_close")
            inline_tok = tokens[i + 1] if i + 1 < end_p and tokens[i + 1].type == "inline" else None
            raw_text = inline_tok.content.strip() if inline_tok else ""
            children = inline_tok.children or [] if inline_tok else []

            if just_saw_h2 and not inside_box:
                just_saw_h2 = False
                if norm_cite and normalize_name(raw_text) == norm_cite:
                    i = end_p + 1
                    continue

            if in_references and not inside_box:
                bib_blocks, in_references = render_bib_lines(raw_text, footnotes, slug)
                out.extend(bib_blocks)
                i = end_p + 1
                continue

            rendered = render_inline_children(children, footnotes, slug)
            if not rendered.strip():
                i = end_p + 1
                continue

            # Keep image + immediately following short caption together
            is_only_img = len([c for c in children if c.type == "image"]) >= 1 and all(
                c.type in ("image", "softbreak", "hardbreak") or (c.type == "text" and not c.content.strip())
                for c in children
            )
            if is_only_img and not inside_box and end_p + 1 < n and tokens[end_p + 1].type == "paragraph_open":
                next_end = find_close(tokens, end_p + 1, "paragraph_open", "paragraph_close")
                next_in = tokens[end_p + 2] if end_p + 2 < next_end and tokens[end_p + 2].type == "inline" else None
                next_raw = next_in.content.strip() if next_in else ""
                if next_raw and (len(next_raw) <= 280 or next_raw.startswith(("*", "_", "Source:", "Fig.", "Abb."))):
                    cap_typ = render_inline_children(next_in.children or [], footnotes, slug)
                    out.append(
                        "#block(breakable: false, width: 100%)[\n"
                        f"  {rendered}\n"
                        "  #v(4pt)\n"
                        "  #set par(first-line-indent: 0pt, justify: false, leading: 0.58em)\n"
                        f"  #align(center)[#text(size: 8.8pt, fill: luma(65))[{cap_typ}]]\n"
                        "]"
                    )
                    i = next_end + 1
                    continue

            if not seen_heading and has_h2 and headnote_count < 2:
                headnote_count += 1
                out.append(
                    f'#block(inset: (left: 10pt, y: 2pt), stroke: (left: 1.5pt + rgb("#c61826")))['
                    f'#set text(size: 9.5pt, fill: luma(55)); '
                    f'#set par(first-line-indent: 0pt, leading: 0.65em); '
                    f'{rendered}]'
                )
            elif not inside_box and (raw_text.startswith("**") or raw_text.startswith("__")):
                out.append(f"#par(first-line-indent: 0pt)[{rendered}]")
            else:
                out.append(rendered)

            i = end_p + 1
            continue

        if t == "html_block":
            imgs = re.findall(r'<img\b[^>]*src=["\']([^"\']+)["\'][^>]*>', tok.content, re.I)
            for src in imgs:
                img_typ = make_image_typst(src, slug, max_h="76mm")
                if img_typ:
                    out.append(img_typ)
            if in_references and not inside_box:
                chunks = re.findall(r"<(?:p|li)\b[^>]*>(.*?)</(?:p|li)>", tok.content, re.I | re.S)
                if not chunks:
                    cleaned = re.sub(r"<br\s*/?>", "\n", tok.content, flags=re.I)
                    cleaned = re.sub(r"<[^>]+>", "", cleaned).strip()
                    chunks = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
                for ch in chunks:
                    ch_md = re.sub(r"<br\s*/?>", " ", ch, flags=re.I)
                    ch_md = re.sub(r"</?(?:i|em)>", "*", ch_md, flags=re.I)
                    ch_md = re.sub(r"</?(?:b|strong)>", "**", ch_md, flags=re.I)
                    ch_md = re.sub(r"<[^>]+>", "", ch_md).strip()
                    if not ch_md:
                        continue
                    ch_in = MD.parseInline(ch_md, {})
                    ch_typ = render_inline_children(ch_in[0].children or [], footnotes, slug)
                    if ch_typ.strip():
                        out.append(f"#bib-entry[{ch_typ}]")
            i += 1
            continue

        i += 1

    return "\n\n".join(out)



def natural_sort_key(path: Path) -> list:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", path.as_posix())]


def find_cover_image(slug: str, meta: dict) -> str | None:
    """Return the numeric-first image in static/images/<slug>/ (or an explicit front-matter override)."""
    for key in ("cover", "image"):
        val = meta.get(key)
        if val:
            resolved = resolve_image_path(str(val), slug)
            if resolved:
                return resolved

    img_dir = STATIC_DIR / "images" / slug
    if img_dir.is_dir():
        exts = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
        imgs = [f for f in img_dir.rglob("*") if f.is_file() and f.suffix.lower() in exts]
        if imgs:
            imgs.sort(key=natural_sort_key)
            return "/" + imgs[0].relative_to(ROOT).as_posix()

    return None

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
    tokens = MD.parse(body)
    typst_body = render_blocks(tokens, footnotes, slug=slug, cite_author=cite_author)

    cover_resolved = find_cover_image(slug, meta)
    cover_typ = typst_str(cover_resolved) if cover_resolved else "none"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf_out = OUT_DIR / f"{slug}_introduction.pdf"

    with tempfile.TemporaryDirectory(dir=ROOT / "scripts") as tmpdir:
        tmp = Path(tmpdir)
        qr_svg = tmp / "qr.svg"
        segno.make(url, error="m").save(str(qr_svg), border=0, dark="#1a1a1a")

        typ_file = tmp / f"{slug}.typ"
        typ_src = f"""#import "/scripts/intro_template.typ": chinacomx-article, bib-entry

#show: chinacomx-article.with(
  title: {typst_str(prevent_orphan_year(title))},
  short-title: {typst_str(make_short_title(title))},
  intro-author: {typst_str(intro_author)},
  translator: {typst_str(translator)},
  running-author: {typst_str(make_running_author(cite_author))},
  pub-date: {typst_str(pub_date)},
  url: {typst_str(url)},
  qr-path: {typst_str("/" + qr_svg.relative_to(ROOT).as_posix())},
  cover-path: {cover_typ},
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
