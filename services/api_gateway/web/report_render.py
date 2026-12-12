"""Safe Markdown-to-HTML rendering for research reports.

Reports contain titles, URLs and excerpts that come from third-party web pages,
so they are treated as untrusted. This renderer supports only the subset the
report writer produces (headings, paragraphs, bullet lists, reference lines,
links, bold and inline code), escapes everything else, and only links to
http(s) URLs.
"""
import html
import re

_LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)\s]+)\)')
_BOLD_RE = re.compile(r'\*\*(.+?)\*\*')
_CODE_RE = re.compile(r'`([^`]+)`')
_HEADING_RE = re.compile(r'^(#{1,6})\s+(.*)$')
_BULLET_RE = re.compile(r'^\s*[-*]\s+(.*)$')
_REFERENCE_RE = re.compile(r'^\[S\d+\]\s')
_CITATION_RE = re.compile(r'\[(S\d+(?:,\s*S\d+)*)\]')
_LABEL_RE = re.compile(r'S\d+')


def _slug(text: str, used: set[str]) -> str:
    base = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-') or 'section'
    slug, n = base, 2
    while slug in used:
        slug, n = f'{base}-{n}', n + 1
    used.add(slug)
    return slug


def _citations(match: re.Match, cite_href: str | None) -> str:
    labels = _LABEL_RE.findall(match.group(1))
    if cite_href is None:
        chips = ''.join(f'<span class="cite">{label}</span>' for label in labels)
    else:
        chips = ''.join(
            f'<a class="cite" href="{html.escape(cite_href)}{label}" '
            f'aria-label="Source {label}">{label}</a>'
            for label in labels
        )
    return f'<span class="cites">{chips}</span>'


def _inline(text: str, cite_href: str | None = None) -> str:
    """Render inline Markdown in one line of text, escaping everything else."""
    placeholders: list[str] = []

    def keep(fragment: str) -> str:
        placeholders.append(fragment)
        return f'\x00{len(placeholders) - 1}\x00'

    def link(match: re.Match) -> str:
        label, url = match.group(1), match.group(2)
        if not url.lower().startswith(('http://', 'https://')):
            return keep(html.escape(match.group(0)))
        return keep(
            f'<a href="{html.escape(url, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer nofollow">{html.escape(label)}</a>'
        )

    text = _CODE_RE.sub(lambda m: keep(f'<code>{html.escape(m.group(1))}</code>'), text)
    text = _LINK_RE.sub(link, text)
    text = _CITATION_RE.sub(lambda m: keep(_citations(m, cite_href)), text)
    text = html.escape(text, quote=False)
    text = _BOLD_RE.sub(r'<strong>\1</strong>', text)
    return re.sub('\x00(\\d+)\x00', lambda m: placeholders[int(m.group(1))], text)


def render_markdown(
    markdown: str,
    *,
    skip_title: bool = False,
    toc: list | None = None,
    cite_href: str | None = None,
) -> str:
    """Convert report Markdown to HTML.

    skip_title drops a leading H1. If toc is a list, (id, text) pairs for each
    H2 are appended to it. If cite_href is given, citations such as [S1] link
    to cite_href + label (for example '?tab=sources#S1').
    """
    out: list[str] = []
    paragraph: list[str] = []
    open_list = ''
    title_skipped = not skip_title
    used_ids: set[str] = set()

    def flush_paragraph() -> None:
        if paragraph:
            out.append('<p>' + ' '.join(_inline(line, cite_href) for line in paragraph) + '</p>')
            paragraph.clear()

    def close_list() -> None:
        nonlocal open_list
        if open_list:
            out.append('</ul>')
            open_list = ''

    def list_item(kind: str, content: str) -> None:
        nonlocal open_list
        if open_list != kind:
            close_list()
            out.append('<ul>' if kind == 'bullets' else '<ul class="references">')
            open_list = kind
        out.append(f'<li>{_inline(content, cite_href)}</li>')

    for raw_line in (markdown or '').splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            flush_paragraph()
            continue

        heading = _HEADING_RE.match(line)
        if heading:
            flush_paragraph()
            close_list()
            level, text = len(heading.group(1)), heading.group(2).strip()
            if level == 1 and not title_skipped:
                title_skipped = True
                continue
            if level == 2:
                anchor = _slug(text, used_ids)
                if toc is not None:
                    toc.append((anchor, text))
                out.append(f'<h2 id="{anchor}">{_inline(text)}</h2>')
            else:
                out.append(f'<h{level}>{_inline(text)}</h{level}>')
            continue

        bullet = _BULLET_RE.match(line)
        if bullet:
            flush_paragraph()
            list_item('bullets', bullet.group(1))
            continue

        if _REFERENCE_RE.match(line):
            flush_paragraph()
            list_item('references', line.strip())
            continue

        close_list()
        paragraph.append(line.strip())

    flush_paragraph()
    close_list()
    return '\n'.join(out)
