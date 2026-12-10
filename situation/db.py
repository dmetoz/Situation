"""Stockage local chiffré (SQLCipher). La clé n'est jamais écrite sur disque."""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import sqlcipher3

# SITUATION_DATA_DIR : dossier de la base (ex. ~/Library/Application Support/Situation/data sur Mac).
DEFAULT_PATH = Path(os.environ.get("SITUATION_DATA_DIR") or Path(__file__).resolve().parent.parent / "data") / "situation.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    bank TEXT,
    kind TEXT NOT NULL,          -- courant | epargne | pea | assurance_vie | cto | per | credit | crypto | immo
    balance REAL NOT NULL DEFAULT 0,
    balance_date TEXT,
    rate REAL,                   -- taux (crédit ou rendement), en %
    monthly_payment REAL,        -- mensualité si crédit
    holder TEXT                  -- perso | cabinet | ingenierie
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    date TEXT NOT NULL,
    label TEXT NOT NULL,
    amount REAL NOT NULL,
    category TEXT,
    hash TEXT UNIQUE NOT NULL    -- dédoublonnage des imports
);
"""


class Store:
    def __init__(self, key: str, path: Path = DEFAULT_PATH):
        if not key:
            raise ValueError("Clé de chiffrement requise")
        path.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlcipher3.connect(str(path), check_same_thread=False)
        # PRAGMA n'accepte pas de paramètre lié : on échappe les apostrophes.
        self.con.execute("PRAGMA key = '" + key.replace("'", "''") + "'")
        self.con.execute("SELECT count(*) FROM sqlite_master")  # échoue si mauvaise clé
        self.con.executescript(SCHEMA)

    # --- comptes ---
    def upsert_account(self, name, kind, bank=None, balance=0.0, balance_date=None,
                       rate=None, monthly_payment=None, holder="perso") -> int:
        self.con.execute(
            """INSERT INTO accounts(name, bank, kind, balance, balance_date, rate, monthly_payment, holder)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(name) DO UPDATE SET bank=excluded.bank, kind=excluded.kind,
                 balance=excluded.balance, balance_date=excluded.balance_date, rate=excluded.rate,
                 monthly_payment=excluded.monthly_payment, holder=excluded.holder""",
            (name, bank, kind, balance, balance_date, rate, monthly_payment, holder),
        )
        self.con.commit()
        return self.con.execute("SELECT id FROM accounts WHERE name=?", (name,)).fetchone()[0]

    def _df(self, sql: str) -> pd.DataFrame:
        cur = self.con.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])

    def accounts(self) -> pd.DataFrame:
        return self._df("SELECT * FROM accounts ORDER BY kind, name")

    # --- transactions ---
    def add_transactions(self, account_id: int, df: pd.DataFrame) -> int:
        before = self.con.total_changes
        self.con.executemany(
            "INSERT OR IGNORE INTO transactions(account_id, date, label, amount, category, hash) VALUES (?,?,?,?,?,?)",
            [(account_id, r.date, r.label, float(r.amount), r.category, r.hash) for r in df.itertuples()],
        )
        self.con.commit()
        return self.con.total_changes - before

    def transactions(self) -> pd.DataFrame:
        df = self._df("""SELECT t.*, a.name AS account, a.holder FROM transactions t
               JOIN accounts a ON a.id = t.account_id ORDER BY date""")
        df["date"] = pd.to_datetime(df["date"])
        return df

    def set_category(self, tx_id: int, category: str):
        self.con.execute("UPDATE transactions SET category=? WHERE id=?", (category, tx_id))
        self.con.commit()
