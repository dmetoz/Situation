"""Bilan patrimonial et analyse des dépenses."""
from __future__ import annotations

import pandas as pd

LIQUID = {"courant", "epargne"}
INVESTED = {"pea", "assurance_vie", "cto", "per", "crypto"}
ILLIQUID = {"immo"}
DEBT = {"credit"}
def _eur(x: float) -> str:
    return f"{x:,.0f} €".replace(",", "\u202f")


NON_SPENDING = {"Virements internes", "Épargne & placements"}


def balance_sheet(accounts: pd.DataFrame) -> dict:
    a = accounts
    liq = a[a.kind.isin(LIQUID)].balance.sum()
    inv = a[a.kind.isin(INVESTED)].balance.sum()
    immo = a[a.kind.isin(ILLIQUID)].balance.sum()
    debt = a[a.kind.isin(DEBT)].balance.abs().sum()
    gross = liq + inv + immo
    return {
        "liquidites": round(liq, 2), "placements": round(inv, 2), "immobilier": round(immo, 2),
        "actif_brut": round(gross, 2), "dettes": round(debt, 2), "patrimoine_net": round(gross - debt, 2),
        "mensualites": round(a[a.kind.isin(DEBT)].monthly_payment.fillna(0).sum(), 2),
    }


def monthly_flows(tx: pd.DataFrame) -> pd.DataFrame:
    t = tx[~tx.category.isin(NON_SPENDING)].copy()
    t["mois"] = t.date.dt.to_period("M").astype(str)
    g = t.groupby("mois").amount.agg(revenus=lambda s: s[s > 0].sum(), depenses=lambda s: -s[s < 0].sum())
    g["solde"] = g.revenus - g.depenses
    g["taux_epargne"] = (g.solde / g.revenus.where(g.revenus > 0)).round(3)
    return g.reset_index()


def spending_by_category(tx: pd.DataFrame, months: int | None = None) -> pd.DataFrame:
    t = tx[(tx.amount < 0) & ~tx.category.isin(NON_SPENDING)]
    if months:
        t = t[t.date >= t.date.max() - pd.DateOffset(months=months)]
    n = max(t.date.dt.to_period("M").nunique(), 1)
    g = (-t.groupby("category").amount.sum()).sort_values(ascending=False).to_frame("total")
    g["par_mois"] = (g.total / n).round(2)
    g["part"] = (g.total / g.total.sum()).round(3)
    return g.reset_index()


def optimisation_tips(tx: pd.DataFrame, subs: pd.DataFrame, sheet: dict, flows: pd.DataFrame) -> list[str]:
    tips = []
    cat = spending_by_category(tx, months=6).set_index("category")
    dep_mens = flows.depenses.tail(6).mean() if not flows.empty else 0
    fixed = {"Crédit immo", "Crédits conso & auto", "Impôts & URSSAF", "Logement"}
    opt = subs[~subs.categorie.isin(fixed)] if not subs.empty else subs
    if not opt.empty:
        tips.append(f"{len(opt)} abonnements/prélèvements compressibles détectés pour {_eur(opt.cout_annuel.sum())}/an. "
                    "Passe-les en revue : chaque abonnement inutile résilié est un gain net garanti.")
    for c, seuil, msg in [
        ("Banque & frais", 10, "Frais bancaires > 10 €/mois : une banque en ligne les ramène souvent à ~0."),
        ("Restaurants", 300, "Restaurants/livraison > 300 €/mois : poste discrétionnaire à fort levier."),
        ("Assurances", 250, "Assurances > 250 €/mois : remise en concurrence annuelle (loi Lemoine pour l'emprunteur)."),
        ("Télécom & Internet", 80, "Télécom > 80 €/mois : les offres box + mobile à bas coût divisent souvent la facture par 2."),
    ]:
        if c in cat.index and cat.loc[c, "par_mois"] > seuil:
            tips.append(f"{msg} (actuel : {_eur(cat.loc[c, 'par_mois'])}/mois)")
    if dep_mens:
        couverture = sheet["liquidites"] / dep_mens
        if couverture < 3:
            tips.append(f"Épargne de précaution = {couverture:.1f} mois de dépenses : vise 3 à 6 mois (indépendant : plutôt 6).")
        elif couverture > 12:
            tips.append(f"Liquidités = {couverture:.0f} mois de dépenses : au-delà de 6-12 mois, le surplus perd contre l'inflation.")
    if "Non catégorisé" in cat.index and cat.loc["Non catégorisé", "part"] > 0.15:
        tips.append("Plus de 15 % des dépenses non catégorisées : affine les règles pour fiabiliser l'analyse.")
    return tips
