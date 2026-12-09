"""Génère une base de démonstration 100 % fictive : python scripts/demo_data.py <clé>"""
import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from situation.categorize import categorize  # noqa: E402
from situation.db import Store  # noqa: E402
from situation.importers import _finalize  # noqa: E402

random.seed(1)
s = Store(sys.argv[1] if len(sys.argv) > 1 else "demo")
cc = s.upsert_account("Compte courant (démo)", "courant", "Banque A", 4200, holder="perso")
pro = s.upsert_account("Compte pro cabinet (démo)", "courant", "Banque B", 9800, holder="cabinet")
s.upsert_account("Livret A (démo)", "epargne", "Banque A", 22950, rate=1.7)
s.upsert_account("Assurance-vie (démo)", "assurance_vie", "Assureur C", 35000)
s.upsert_account("Résidence principale (démo)", "immo", None, 320000)
s.upsert_account("Prêt immo (démo)", "credit", "Banque A", -180000, rate=1.4, monthly_payment=1100)
s.upsert_account("Crédit auto (démo)", "credit", "Banque D", -9000, rate=5.9, monthly_payment=320)

rows_p, rows_c = [], []
for m in pd.period_range("2026-01", "2026-11", freq="M"):
    d = lambda day: pd.Timestamp(m.year, m.month, day)
    rows_p += [(d(1), "VIR SALAIRE SOCIETE INGENIERIE", 3800), (d(5), "PRLV ECH PRET IMMO", -1100),
               (d(6), "PRLV CREDIT AUTO", -320), (d(8), "PRLV EDF", -95), (d(9), "PRLV FREE MOBILE", -19.99),
               (d(10), "PRLV NETFLIX", -13.49), (d(10), "PRLV SPOTIFY", -10.99), (d(11), "PRLV MAIF ASSURANCE", -87),
               (d(12), "FRAIS COTISATION CARTE", -12.5), (d(3), "PRLV SALLE DE SPORT FITNESS", -39.9)]
    for _ in range(8):
        rows_p.append((d(random.randint(1, 28)), random.choice(["CB CARREFOUR", "CB LECLERC", "CB BIOCOOP"]),
                       -round(random.uniform(20, 140), 2)))
    for _ in range(5):
        rows_p.append((d(random.randint(1, 28)), random.choice(["CB RESTAURANT LE ZINC", "CB UBER EATS", "CB BOULANGERIE"]),
                       -round(random.uniform(8, 70), 2)))
    rows_p.append((d(random.randint(1, 28)), "CB TOTAL STATION", -round(random.uniform(50, 90), 2)))
    for _ in range(random.randint(25, 40)):
        rows_c.append((d(random.randint(1, 28)), "VIR SUMUP HONORAIRES", 60))
    rows_c += [(d(15), "PRLV URSSAF", -820), (d(4), "PRLV DOCTOLIB", -139), (d(20), "CB AMAZON MATERIEL", -45)]

for aid, rows in ((cc, rows_p), (pro, rows_c)):
    df = pd.DataFrame(rows, columns=["date", "label", "amount"])
    print(s.add_transactions(aid, categorize(_finalize(df))), "transactions ajoutées")
