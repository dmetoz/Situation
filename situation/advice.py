"""Diagnostic d'allocation + principes publics sourcés.

Informatif uniquement : ce n'est pas un conseil en investissement personnalisé au sens
réglementaire (CIF / AMF). Les taux ci-dessous sont à mettre à jour (PARAMS).
"""
from __future__ import annotations

import pandas as pd

# À vérifier régulièrement (sources officielles : economie.gouv.fr, Banque de France).
PARAMS = {
    "taux_livret_a": 1.7,       # %, à mettre à jour à chaque révision (1er février / 1er août)
    "inflation": 1.5,           # %, glissement annuel estimé
    "seuil_endettement": 35.0,  # %, norme HCSF
}

# Principes publics, avec leur source. Chaque règle de diagnostic renvoie à une de ces clés.
PRINCIPLES = {
    "permanent": {
        "titre": "Portefeuille permanent (actions / obligations / or / cash)",
        "resume": "Répartir en blocs décorrélés pour traverser croissance, inflation, déflation et récession. "
                  "Charles Gave en défend une variante et insiste sur l'or comme assurance contre la dette publique.",
        "sources": ["Harry Browne, Fail-Safe Investing (1999)", "Charles Gave, Institut des Libertés (institutdeslibertes.org)"],
    },
    "frais": {
        "titre": "Les frais sont le seul rendement garanti",
        "resume": "Sur 20 ans, 1,5 % de frais annuels en plus coûtent environ un quart du capital final. Privilégier ETF et "
                  "contrats d'assurance-vie en ligne à frais bas.",
        "sources": ["La Martingale (Matthieu Stefani), épisodes ETF et assurance-vie", "AMF, guides épargnants"],
    },
    "etf_monde": {
        "titre": "Cœur de portefeuille en ETF diversifié, logé dans le PEA",
        "resume": "Un ETF actions monde éligible PEA, alimenté régulièrement, avec une fiscalité allégée après 5 ans.",
        "sources": ["La Martingale, épisodes « investir en bourse »", "service-public.fr : PEA"],
    },
    "precaution": {
        "titre": "Épargne de précaution avant tout investissement risqué",
        "resume": "3 à 6 mois de dépenses en livrets disponibles. Pour un indépendant, plutôt 6 mois ou plus.",
        "sources": ["AMF / Banque de France, éducation financière"],
    },
    "dette": {
        "titre": "Dette : rembourser ce qui coûte plus que ce que rapporte le placement sans risque",
        "resume": "Un crédit consommation à 5 %+ se rembourse avant d'investir. Un crédit immo ancien à taux bas se garde.",
        "sources": ["Principe d'arbitrage coût de la dette / rendement sans risque"],
    },
    "per_independant": {
        "titre": "PER pour un indépendant à TMI élevée",
        "resume": "Les versements sont déductibles du revenu imposable. Intéressant si la TMI est ≥ 30 %, avec une sortie à anticiper.",
        "sources": ["service-public.fr : Plan d'épargne retraite", "La Martingale, épisodes retraite"],
    },
}


def allocation(accounts: pd.DataFrame) -> pd.DataFrame:
    a = accounts[accounts.kind != "credit"]
    g = a.groupby("kind").balance.sum().sort_values(ascending=False).to_frame("montant")
    g["part"] = (g.montant / g.montant.sum()).round(3)
    return g.reset_index()


def diagnose(accounts: pd.DataFrame, sheet: dict, monthly_spend: float, monthly_income: float) -> list[dict]:
    out = []
    alloc = allocation(accounts).set_index("kind")
    total = alloc.montant.sum() or 1
    share = lambda *k: sum(alloc.montant.get(x, 0) for x in k) / total
    if monthly_spend and sheet["liquidites"] < 3 * monthly_spend:
        out.append({"niveau": "prioritaire", "constat": "Épargne de précaution insuffisante.", "principe": "precaution"})
    if share("courant", "epargne") > 0.5 and sheet["liquidites"] > 6 * max(monthly_spend, 1):
        out.append({"niveau": "important",
                    "constat": f"{share('courant', 'epargne'):.0%} de tes actifs sont sur des comptes/livrets "
                               f"(Livret A {PARAMS['taux_livret_a']} % vs inflation {PARAMS['inflation']} %).",
                    "principe": "etf_monde"})
    if share("pea", "cto", "assurance_vie", "per") > 0 and "pea" not in alloc.index:
        out.append({"niveau": "important", "constat": "Investissements en bourse sans PEA : enveloppe fiscale non exploitée.",
                    "principe": "etf_monde"})
    if "per" not in alloc.index:
        out.append({"niveau": "à étudier", "constat": "Pas de PER : à évaluer selon ta TMI (activité libérale).",
                    "principe": "per_independant"})
    credits = accounts[accounts.kind == "credit"]
    if (credits.rate.fillna(0) > 4).any():
        out.append({"niveau": "important", "constat": "Crédit(s) à plus de 4 % : remboursement anticipé à comparer.",
                    "principe": "dette"})
    if monthly_income and sheet["mensualites"] / monthly_income * 100 > PARAMS["seuil_endettement"]:
        out.append({"niveau": "prioritaire", "constat": f"Taux d'endettement > {PARAMS['seuil_endettement']} %.",
                    "principe": "dette"})
    out.append({"niveau": "à étudier", "constat": "Vérifier la diversification par classe d'actifs (or, obligations, actions).",
                "principe": "permanent"})
    out.append({"niveau": "à étudier", "constat": "Auditer les frais de chaque enveloppe (gestion, UC, courtage).",
                "principe": "frais"})
    return out
