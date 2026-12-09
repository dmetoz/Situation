"""Catégorisation par règles locales + détection d'abonnements."""
from __future__ import annotations

import re

import pandas as pd

# (catégorie, motif regex insensible à la casse). L'ordre compte : première règle gagnante.
RULES: list[tuple[str, str]] = [
    ("Revenus pro", r"\bvir(ement)? .*(honoraires|client|stripe|sumup|doctolib)|remise cheque|\bcb sumup"),
    ("Salaire", r"salaire|paie\b|payfit"),
    ("Impôts & URSSAF", r"urssaf|dgfip|impot|tresor public|carmf|cipav|cfe\b"),
    ("Crédit immo", r"ech(eance)? pret|remboursement pret|pret immo"),
    ("Crédits conso & auto", r"credit (auto|conso|renouvelable)|cofidis|sofinco|cetelem|franfinance"),
    ("Logement", r"loyer|edf|engie|total ?energies|veolia|suez|syndic|foncia"),
    ("Assurances", r"assurance|maif|macif|axa|allianz|groupama|mutuelle|harmonie|alan\b"),
    ("Télécom & Internet", r"orange|sfr|bouygues|free mobile|free telecom|sosh|red by"),
    ("Abonnements numériques", r"netflix|spotify|disney|canal|amazon prime|apple\.com|google \*|youtube|deezer|adobe|microsoft|openai|anthropic|notion|dropbox|doctolib"),
    ("Courses", r"carrefour|leclerc|auchan|intermarche|lidl|aldi|monoprix|franprix|super u|biocoop|naturalia|casino"),
    ("Restaurants", r"restaurant|resto|mcdo|mcdonald|burger|uber ?eats|deliveroo|boulangerie|cafe\b|brasserie"),
    ("Transport", r"sncf|ratp|uber\b|bolt|blablacar|total\b|esso|shell|bp\b|station|peage|autoroute|parking"),
    ("Loisirs & sport", r"fitness|salle de sport|basic fit|decathlon|cinema|ugc|pathe|fnac spectacles"),
    ("Santé", r"pharmacie|medecin|docteur|dentiste|kine|osteo|laboratoire|hopital"),
    ("Formation", r"formation|ecole|universite|cours\b|mtc"),
    ("Matériel pro", r"leroy merlin|castorama|ikea|fnac|darty|boulanger|ldlc|amazon"),
    ("Banque & frais", r"frais|commission|cotisation carte|agios|tenue de compte|interets debiteurs"),
    ("Épargne & placements", r"vir(ement)? .*(livret|pea|assurance vie|per\b|epargne)|boursorama|trade republic|degiro|linxea|yomoni"),
    ("Retraits", r"retrait|dab\b"),
    ("Virements internes", r"vir(ement)? (interne|permanent|de compte a compte)"),
]

_COMPILED = [(c, re.compile(p, re.I)) for c, p in RULES]


def categorize_label(label: str, amount: float) -> str:
    for cat, rx in _COMPILED:
        if rx.search(label):
            return cat
    return "Autres revenus" if amount > 0 else "Non catégorisé"


def categorize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    mask = df["category"].isna() | (df["category"] == "Non catégorisé")
    df.loc[mask, "category"] = [categorize_label(l, a) for l, a in zip(df.loc[mask, "label"], df.loc[mask, "amount"])]
    return df


def _merchant_key(label: str) -> str:
    s = re.sub(r"\d+", "", label.lower())
    s = re.sub(r"\b(prlv|sepa|cb|carte|paiement|du|le|x+)\b", " ", s)
    return " ".join(s.split()[:3])


def detect_subscriptions(tx: pd.DataFrame, min_months: int = 3, tolerance: float = 0.15) -> pd.DataFrame:
    """Dépenses récurrentes : même marchand, ≥ min_months mois distincts, montant stable."""
    dep = tx[tx["amount"] < 0].copy()
    if dep.empty:
        return pd.DataFrame(columns=["marchand", "montant_mensuel", "mois", "cout_annuel", "categorie"])
    dep["key"] = dep["label"].map(_merchant_key)
    dep["month"] = dep["date"].dt.to_period("M")
    out = []
    for key, g in dep.groupby("key"):
        months = g["month"].nunique()
        med = g["amount"].abs().median()
        if months >= min_months and med > 0 and (g["amount"].abs().sub(med).abs() / med).le(tolerance).mean() >= 0.8:
            per_month = g.groupby("month")["amount"].sum().abs().median()
            out.append({"marchand": key, "montant_mensuel": round(per_month, 2), "mois": months,
                        "cout_annuel": round(per_month * 12, 2), "categorie": g["category"].mode().iat[0]})
    return pd.DataFrame(out).sort_values("cout_annuel", ascending=False).reset_index(drop=True) if out else \
        pd.DataFrame(columns=["marchand", "montant_mensuel", "mois", "cout_annuel", "categorie"])
