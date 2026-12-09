from pathlib import Path

import pandas as pd
import pytest

from situation import advice, analysis, auth
from situation.categorize import categorize, categorize_label, detect_subscriptions
from situation.db import Store
from situation.importers import read_statement

FX = Path(__file__).parent / "fixtures"


def test_csv_debit_credit():
    df = read_statement("x.csv", (FX / "banque_fictive.csv").read_bytes())
    assert len(df) == 5
    assert df.amount.tolist() == [-13.49, -13.49, -13.49, 60.0, -45.2]
    assert df.date.iloc[0] == "2026-01-02"


def test_ofx():
    df = read_statement("x.ofx", (FX / "fictif.ofx").read_bytes())
    assert df.amount.tolist() == [-19.99, 3800.0]


def test_rules():
    assert categorize_label("PRLV URSSAF", -800) == "Impôts & URSSAF"
    assert categorize_label("CB CARREFOUR", -40) == "Courses"
    assert categorize_label("VIR SUMUP HONORAIRES", 60) == "Revenus pro"


def test_subscriptions():
    df = categorize(read_statement("x.csv", (FX / "banque_fictive.csv").read_bytes()))
    df["date"] = pd.to_datetime(df.date)
    subs = detect_subscriptions(df)
    assert len(subs) == 1 and subs.cout_annuel.iat[0] == pytest.approx(161.88)


def test_store_encrypted_and_dedup(tmp_path):
    p = tmp_path / "t.db"
    s = Store("secret", p)
    aid = s.upsert_account("CC", "courant", balance=100)
    df = categorize(read_statement("x.csv", (FX / "banque_fictive.csv").read_bytes()))
    assert s.add_transactions(aid, df) == 5
    assert s.add_transactions(aid, df) == 0  # réimport ignoré
    s.con.close()
    assert b"NETFLIX" not in p.read_bytes()  # chiffré sur disque
    with pytest.raises(Exception):
        Store("mauvaise", p)


def test_balance_and_advice():
    acc = pd.DataFrame([
        {"kind": "courant", "balance": 1000, "monthly_payment": None, "rate": None},
        {"kind": "credit", "balance": -5000, "monthly_payment": 300, "rate": 6.0},
    ])
    s = analysis.balance_sheet(acc)
    assert s["patrimoine_net"] == -4000
    d = advice.diagnose(acc, s, monthly_spend=2000, monthly_income=3000)
    assert {x["principe"] for x in d} >= {"precaution", "dette"}


def test_auth():
    h = auth.hash_password("pw")
    assert auth.verify("pw", h) and not auth.verify("x", h)
