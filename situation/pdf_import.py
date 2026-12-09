"""Import des relevés PDF, 100 % local (pdfplumber).

Principe générique : on repère l'en-tête du tableau (mots « Débit » et « Crédit »),
puis chaque ligne qui commence par une date devient une opération. Le sens du montant
est déduit de sa position horizontale (sous la colonne Débit ou Crédit). Les lignes
sans date qui suivent sont rattachées au libellé (libellés multi-lignes).

Profils : Société Générale, Boursorama ; repli générique pour les autres banques.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass

import pandas as pd
import pdfplumber

from .importers import _finalize

AMOUNT_RX = re.compile(r"^-?\d{1,3}(?:[ . ]\d{3})*,\d{2}$|^-?\d+,\d{2}$")
DATE_RX = re.compile(r"^(\d{2})[/.](\d{2})(?:[/.](\d{2,4}))?$")
SKIP_RX = re.compile(r"solde|total des mouvements|nouveau solde|ancien solde|report|sous[- ]total", re.I)


@dataclass
class Profile:
    name: str
    detect: re.Pattern
    debit_header: re.Pattern = re.compile(r"^d[ée]bit", re.I)
    credit_header: re.Pattern = re.compile(r"^cr[ée]dit", re.I)
    value_date_col: bool = True  # 2e date (date de valeur) à ignorer dans le libellé


PROFILES = [
    Profile("Société Générale", re.compile(r"soci[ée]t[ée] g[ée]n[ée]rale|sg\.fr|SOGEFRPP", re.I)),
    Profile("Boursorama", re.compile(r"boursorama|BOUSFRPP|boursobank", re.I)),
]
GENERIC = Profile("Générique", re.compile(r"$^"))


def _amount(tok: str) -> float:
    return float(tok.replace(" ", "").replace(" ", "").replace(".", "").replace(",", "."))


def _lines(page) -> list[list[dict]]:
    """Regroupe les mots par ligne (tolérance verticale 3 pt)."""
    words = page.extract_words(keep_blank_chars=False, use_text_flow=False, x_tolerance=1.5)
    words.sort(key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) <= 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(l, key=lambda w: w["x0"]) for l in lines]


def _merge_amount_tokens(line: list[dict]) -> list[dict]:
    """« 1 234,56 » est souvent découpé en deux mots : on les recolle."""
    out: list[dict] = []
    for w in line:
        if out and re.fullmatch(r"\d{3},\d{2}", w["text"]) and re.fullmatch(r"-?\d{1,3}", out[-1]["text"]) \
                and w["x0"] - out[-1]["x1"] < 6:
            prev = out.pop()
            w = {**w, "text": prev["text"] + " " + w["text"], "x0": prev["x0"]}
        out.append(w)
    return out


def _year_hint(text: str) -> int:
    years = re.findall(r"\b(20\d{2})\b", text)
    return int(max(set(years), key=years.count)) if years else pd.Timestamp.today().year


def detect_profile(text: str) -> Profile:
    return next((p for p in PROFILES if p.detect.search(text)), GENERIC)


def parse_pdf(data: bytes) -> tuple[pd.DataFrame, str]:
    rows = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        full = "\n".join(p.extract_text() or "" for p in pdf.pages)
        if not full.strip():
            raise ValueError("PDF sans texte (scanné ?) : OCR non géré, exporte plutôt en CSV/OFX.")
        prof = detect_profile(full)
        year = _year_hint(full)
        cols = None  # (x_centre_debit, x_centre_credit), conservé d'une page à l'autre
        for page in pdf.pages:
            current = None
            for line in _lines(page):
                line = _merge_amount_tokens(line)
                texts = [w["text"] for w in line]
                deb = next((w for w in line if prof.debit_header.match(w["text"])), None)
                cre = next((w for w in line if prof.credit_header.match(w["text"])), None)
                if deb and cre:
                    cols = ((deb["x0"] + deb["x1"]) / 2, (cre["x0"] + cre["x1"]) / 2)
                    current = None
                    continue
                if cols is None:
                    continue
                m = DATE_RX.match(texts[0])
                if m:
                    amounts = [w for w in line if AMOUNT_RX.match(w["text"])]
                    if not amounts:
                        current = None
                        continue
                    a = amounts[-1]
                    xc = (a["x0"] + a["x1"]) / 2
                    val = abs(_amount(a["text"]))
                    sign = -1 if abs(xc - cols[0]) < abs(xc - cols[1]) else 1
                    d, mo, y = m.groups()
                    y = int(y) + (2000 if y and len(y) == 2 else 0) if y else year
                    label_words = [w["text"] for w in line[1:] if w is not a and not AMOUNT_RX.match(w["text"])]
                    if prof.value_date_col and label_words and DATE_RX.match(label_words[0]):
                        label_words = label_words[1:]
                    if label_words and DATE_RX.match(label_words[-1]):  # date de valeur en fin de ligne
                        label_words = label_words[:-1]
                    label = " ".join(label_words)
                    if SKIP_RX.search(label):
                        current = None
                        continue
                    current = {"date": pd.Timestamp(int(y), int(mo), int(d)), "label": label, "amount": sign * val}
                    rows.append(current)
                elif current is not None:
                    extra = " ".join(t for t in texts if not AMOUNT_RX.match(t))
                    if SKIP_RX.search(extra) or len(extra) > 120:
                        current = None
                    elif extra:
                        current["label"] += " " + extra
    if cols is None:
        raise ValueError("En-tête Débit/Crédit introuvable : format non reconnu.")
    if not rows:
        raise ValueError("Aucune opération trouvée dans le PDF.")
    return _finalize(pd.DataFrame(rows)), prof.name
