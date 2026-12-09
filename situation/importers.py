"""Lecture locale des relevés (CSV des banques françaises, OFX). Aucun appel réseau."""
from __future__ import annotations

import hashlib
import io
import re

import pandas as pd

DATE_COLS = ["date", "date opération", "date operation", "date de l'opération", "date comptable", "dateop"]
LABEL_COLS = ["libellé", "libelle", "label", "description", "libellé simplifié", "libelle simplifie", "intitulé"]
AMOUNT_COLS = ["montant", "amount", "montant(euros)", "montant (eur)"]
DEBIT_COLS = ["débit", "debit", "débit euros"]
CREDIT_COLS = ["crédit", "credit", "crédit euros"]


def _pick(cols, candidates):
    low = {c.lower().strip(): c for c in cols}
    for cand in candidates:
        if cand in low:
            return low[cand]
    return None


def _to_float(s: pd.Series) -> pd.Series:
    s = s.astype(str).str.replace(" ", "").str.replace(" ", "").str.replace("€", "")
    s = s.str.replace(",", ".", regex=False).replace({"": "0", "nan": "0", "None": "0"})
    return pd.to_numeric(s, errors="coerce").fillna(0.0)


def _finalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna(subset=["date"]).copy()
    df["label"] = df["label"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    # Hash stable : même ligne importée deux fois = ignorée. Le rang départage les doublons légitimes.
    df["rank"] = df.groupby(["date", "label", "amount"]).cumcount()
    df["hash"] = [
        hashlib.sha256(f"{d}|{l}|{a:.2f}|{r}".encode()).hexdigest()
        for d, l, a, r in zip(df["date"], df["label"], df["amount"], df["rank"])
    ]
    df["category"] = None
    return df[["date", "label", "amount", "category", "hash"]].reset_index(drop=True)


def read_csv(data: bytes) -> pd.DataFrame:
    text = None
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    # Saute les lignes d'en-tête bancaire avant le vrai tableau.
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines)
                  if re.search(r"date", l, re.I) and re.search(r"libell|label|description", l, re.I)), 0)
    body = "\n".join(lines[start:])
    sep = ";" if body.count(";") >= body.count(",") else ","
    raw = pd.read_csv(io.StringIO(body), sep=sep, dtype=str)
    dc, lc = _pick(raw.columns, DATE_COLS), _pick(raw.columns, LABEL_COLS)
    if not dc or not lc:
        raise ValueError(f"Colonnes date/libellé introuvables : {list(raw.columns)}")
    ac = _pick(raw.columns, AMOUNT_COLS)
    if ac:
        amount = _to_float(raw[ac])
    else:
        deb, cre = _pick(raw.columns, DEBIT_COLS), _pick(raw.columns, CREDIT_COLS)
        if not (deb or cre):
            raise ValueError("Colonne montant ou débit/crédit introuvable")
        amount = (_to_float(raw[cre]) if cre else 0) - (_to_float(raw[deb]).abs() if deb else 0)
    df = pd.DataFrame({
        "date": pd.to_datetime(raw[dc], dayfirst=True, errors="coerce"),
        "label": raw[lc],
        "amount": amount,
    })
    return _finalize(df)


def read_ofx(data: bytes) -> pd.DataFrame:
    text = data.decode("latin-1")
    rows = []
    for block in re.findall(r"<STMTTRN>(.*?)(?:</STMTTRN>|(?=<STMTTRN>)|(?=</BANKTRANLIST>))", text, re.S):
        def tag(t):
            m = re.search(rf"<{t}>([^<\r\n]*)", block)
            return m.group(1).strip() if m else ""
        rows.append({
            "date": pd.to_datetime(tag("DTPOSTED")[:8], format="%Y%m%d", errors="coerce"),
            "label": " ".join(x for x in (tag("NAME"), tag("MEMO")) if x),
            "amount": float(tag("TRNAMT").replace(",", ".") or 0),
        })
    if not rows:
        raise ValueError("Aucune transaction OFX trouvée")
    return _finalize(pd.DataFrame(rows))


def read_statement(filename: str, data: bytes) -> pd.DataFrame:
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext in ("ofx", "qfx"):
        return read_ofx(data)
    if ext in ("csv", "txt"):
        return read_csv(data)
    if ext == "pdf":
        from .pdf_import import parse_pdf
        return parse_pdf(data)[0]
    raise ValueError(f"Format non géré : .{ext}")
