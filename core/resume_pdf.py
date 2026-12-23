"""Resume PDF generated from saved database data.

No extra dependency: builds a valid multi-page PDF (Helvetica) directly.
If reportlab happens to be installed it is used for nicer wrapping;
otherwise the built-in writer is used. Either way the content comes
only from published database records passed in by the view.
"""
import textwrap


def resume_lines(settings_obj, skills, projects, education, experiences):
    lines = [settings_obj.name, settings_obj.title, settings_obj.tagline, '']
    if settings_obj.intro:
        lines += textwrap.wrap(settings_obj.intro, 95) + ['']
    if skills:
        lines += ['SKILLS', ', '.join(skills), '']
    if projects:
        lines.append('PROJECTS')
        for p in projects:
            lines.append(f"- {p.name} ({p.get_status_display()})")
            if p.description:
                lines += ['  ' + w for w in textwrap.wrap(p.description, 92)]
            if p.technologies:
                lines.append(f"  Technologies: {p.technologies}")
        lines.append('')
    if experiences:
        lines.append('EXPERIENCE')
        for e in experiences:
            lines.append(f"- {e.position}, {e.company}")
            if e.responsibilities:
                lines += ['  ' + w for w in textwrap.wrap(e.responsibilities, 92)]
        lines.append('')
    if education:
        lines.append('EDUCATION')
        lines += [f"- {e.degree}, {e.institution}" for e in education]
        lines.append('')
    if settings_obj.resume_text:
        lines += textwrap.wrap(settings_obj.resume_text, 95) + ['']
    lines += [f"GitHub: {settings_obj.github_url}",
              f"LinkedIn: {settings_obj.linkedin_url}",
              f"Fiverr: {settings_obj.fiverr_url}"]
    return lines


def _escape(text):
    return (text.replace('\\', r'\\').replace('(', r'\(').replace(')', r'\)')
                .encode('latin-1', 'replace').decode('latin-1'))


def build_pdf(lines):
    """Return bytes of a valid PDF with `lines` of text (paginated)."""
    try:
        return _build_with_reportlab(lines)
    except Exception:
        pass
    per_page = 46
    pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)] or [[]]
    # Object ids: 1=Catalog, 2=Pages, 3=Font, then (content, page) pairs.
    objects = {}
    objects[3] = b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'
    kids = []
    next_id = 4
    for page_no, page_lines in enumerate(pages):
        stream = ['BT /F1 11 Tf 50 800 Td 14 TL']
        for idx, line in enumerate(page_lines):
            size = 16 if idx == 0 and page_no == 0 else 11
            stream.append(f'/F1 {size} Tf ({_escape(line)}) Tj T*')
        stream.append('ET')
        data = '\n'.join(stream).encode('latin-1')
        content_id = next_id; next_id += 1
        page_id = next_id; next_id += 1
        objects[content_id] = b'<< /Length %d >>\nstream\n%s\nendstream' % (len(data), data)
        objects[page_id] = (f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] '
                            f'/Contents {content_id} 0 R '
                            f'/Resources << /Font << /F1 3 0 R >> >> >>').encode('latin-1')
        kids.append(page_id)
    objects[2] = (f'<< /Type /Pages /Kids [{" ".join(f"{k} 0 R" for k in kids)}] '
                  f'/Count {len(kids)} >>').encode('latin-1')
    objects[1] = b'<< /Type /Catalog /Pages 2 0 R >>'
    out = bytearray(b'%PDF-1.4\n')
    offsets = {}
    for idx in sorted(objects):
        offsets[idx] = len(out)
        out += f'{idx} 0 obj\n'.encode() + objects[idx] + b'\nendobj\n'
    xref = len(out)
    total = max(objects) + 1
    out += f'xref\n0 {total}\n'.encode()
    out += b'0000000000 65535 f \n'
    for idx in range(1, total):
        out += f'{offsets[idx]:010d} 00000 n \n'.encode()
    out += (f'trailer\n<< /Size {total} /Root 1 0 R >>\n'
            f'startxref\n{xref}\n%%EOF\n').encode()
    return bytes(out)


def _build_with_reportlab(lines):
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for idx, line in enumerate(lines):
        if y < 50:
            c.showPage(); y = 800
        c.setFont('Helvetica-Bold' if idx == 0 else 'Helvetica', 16 if idx == 0 else 11)
        c.drawString(50, y, line[:110])
        y -= 16 if idx == 0 else 14
    c.showPage(); c.save()
    return buf.getvalue()
