"""Génère des relevés PDF 100 % fictifs imitant les mises en page bancaires (tests uniquement)."""
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def _num(v: float) -> str:
    s = f"{v:,.2f}".replace(",", " ").replace(".", ",")
    return s


def make(path, header_text, columns, rows, year_line="Relevé du 01/03/2026 au 31/03/2026", per_page=50):
    """columns: liste (titre, x, align) ; rows: liste de dict {col_titre: texte} ou ('cont', texte)."""
    c = canvas.Canvas(str(path), pagesize=A4)
    def page_head():
        c.setFont("Helvetica", 9)
        c.drawString(40, 800, header_text)
        c.drawString(40, 785, year_line)
        for title, x, align in columns:
            (c.drawRightString if align == "r" else c.drawString)(x, 760, title)
        return 745
    y = page_head()
    n = 0
    for r in rows:
        if n and n % per_page == 0:
            c.showPage(); y = page_head()
        if isinstance(r, tuple):
            c.drawString(columns[2][1] if len(columns) > 4 else columns[1][1], y, r[1])
        else:
            for title, x, align in columns:
                v = r.get(title)
                if v is None:
                    continue
                v = _num(v) if isinstance(v, float) else v
                (c.drawRightString if align == "r" else c.drawString)(x, y, v)
        y -= 14; n += 1
    c.save()
