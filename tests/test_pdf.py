import pytest

pytest.importorskip("reportlab")
from situation.pdf_import import parse_pdf  # noqa: E402
from tests.make_pdf import make  # noqa: E402


def test_societe_generale(tmp_path):
    cols = [("Date", 40, "l"), ("Valeur", 95, "l"), ("Nature de l'opération", 150, "l"), ("Débit", 470, "r"), ("Crédit", 550, "r")]
    rows = [
        {"Nature de l'opération": "SOLDE PRECEDENT AU 28/02/2026", "Crédit": 1500.0},
        {"Date": "02/03/2026", "Valeur": "02/03/2026", "Nature de l'opération": "PRELEVEMENT EUROPEEN 1234", "Débit": 13.49},
        ("cont", "DE: NETFLIX INTERNATIONAL"),
        {"Date": "05/03/2026", "Valeur": "05/03/2026", "Nature de l'opération": "VIR RECU SUMUP HONORAIRES", "Crédit": 1234.56},
        {"Date": "10/03/2026", "Valeur": "11/03/2026", "Nature de l'opération": "CARTE X1234 CARREFOUR", "Débit": 45.2},
        {"Nature de l'opération": "TOTAL DES MOUVEMENTS", "Débit": 58.69, "Crédit": 1234.56},
    ]
    p = tmp_path / "sg.pdf"
    make(p, "Société Générale - relevé de compte fictif", cols, rows)
    df, prof = parse_pdf(p.read_bytes())
    assert prof == "Société Générale"
    assert df.amount.tolist() == [-13.49, 1234.56, -45.2]
    assert "NETFLIX" in df.label.iat[0]
    assert df.date.iat[2] == "2026-03-10"


def test_boursorama_multipage(tmp_path):
    cols = [("Date opération", 40, "l"), ("Libellé", 120, "l"), ("Valeur", 380, "l"), ("Débit", 480, "r"), ("Crédit", 550, "r")]
    rows = [{"Date opération": f"{d:02d}/03/2026", "Libellé": f"CB BOULANGERIE {d}", "Valeur": f"{d:02d}/03/2026", "Débit": 3.5}
            for d in range(1, 29)]
    rows.append({"Date opération": "28/03/2026", "Libellé": "VIR SALAIRE", "Valeur": "28/03/2026", "Crédit": 3800.0})
    p = tmp_path / "bourso.pdf"
    make(p, "BoursoBank - Boursorama fictif", cols, rows, per_page=10)
    df, prof = parse_pdf(p.read_bytes())
    assert prof == "Boursorama"
    assert len(df) == 29 and df.amount.sum() == pytest.approx(3800 - 28 * 3.5)
    assert not df.label.str.contains("2026").any()


def test_generic_no_year(tmp_path):
    cols = [("Date", 40, "l"), ("Libellé", 100, "l"), ("Débit", 470, "r"), ("Crédit", 550, "r")]
    rows = [{"Date": "03/03", "Libellé": "PRLV URSSAF", "Débit": 820.0}, {"Date": "04/03", "Libellé": "REMISE CHEQUE", "Crédit": 60.0}]
    p = tmp_path / "autre.pdf"
    make(p, "Banque fictive", cols, rows)
    df, prof = parse_pdf(p.read_bytes())
    assert prof == "Générique"
    assert df.amount.tolist() == [-820.0, 60.0] and df.date.iat[0] == "2026-03-03"
