"""Situation financière : interface navigateur (Streamlit)."""
from __future__ import annotations

import os
import signal

import pandas as pd
import plotly.express as px
import streamlit as st

from situation import advice, analysis, auth
from situation.categorize import categorize, detect_subscriptions
from situation.db import Store
from situation.importers import read_statement

st.set_page_config(page_title="Situation financière", page_icon="💶", layout="wide")
KINDS = ["courant", "epargne", "pea", "assurance_vie", "cto", "per", "crypto", "immo", "credit"]
HOLDERS = ["perso", "cabinet", "ingenierie"]
eur = lambda x: f"{x:,.0f} €".replace(",", " ")


# ---------- Accès ----------
def gate() -> Store:
    if "store" in st.session_state:
        return st.session_state.store
    st.title("🔒 Situation financière")
    pw_hash = os.environ.get("APP_PASSWORD_HASH")
    if not pw_hash:
        st.warning("APP_PASSWORD_HASH non défini : mode local sans mot de passe d'accès.")
    with st.form("login"):
        pw = st.text_input("Mot de passe", type="password") if pw_hash else None
        key = st.text_input("Clé de chiffrement de la base", type="password")
        if st.form_submit_button("Ouvrir"):
            if pw_hash and not auth.verify(pw or "", pw_hash):
                st.error("Mot de passe incorrect")
                st.stop()
            try:
                st.session_state.store = Store(key)
                st.rerun()
            except Exception:
                st.error("Clé incorrecte ou base illisible")
    st.stop()


store = gate()
acc = store.accounts()
tx = store.transactions()
if not tx.empty:
    tx = categorize(tx)

with st.sidebar:
    st.header("Filtres")
    holders = st.multiselect("Périmètre", HOLDERS, default=HOLDERS)
    if st.button("Verrouiller"):
        st.session_state.clear()
        st.rerun()
    if os.environ.get("SITUATION_DESKTOP") and st.button("Arrêter l'application"):
        st.info("Application arrêtée. Tu peux fermer cet onglet.")
        os.kill(os.getpid(), signal.SIGTERM)
    st.caption("Analyse informative, pas un conseil en investissement réglementé (CIF/AMF).")

acc_f = acc[acc.holder.isin(holders)]
tx_f = tx[tx.holder.isin(holders)] if not tx.empty else tx

t_bilan, t_dep, t_plac, t_import = st.tabs(["📊 Bilan", "🧾 Dépenses", "📈 Placements", "⚙️ Comptes & import"])

# ---------- Bilan ----------
with t_bilan:
    if acc_f.empty:
        st.info("Ajoute tes comptes dans l'onglet « Comptes & import ».")
    else:
        s = analysis.balance_sheet(acc_f)
        c = st.columns(5)
        for col, (lbl, k) in zip(c, [("Patrimoine net", "patrimoine_net"), ("Liquidités", "liquidites"),
                                     ("Placements", "placements"), ("Immobilier", "immobilier"), ("Dettes", "dettes")]):
            col.metric(lbl, eur(s[k]))
        left, right = st.columns(2)
        alloc = advice.allocation(acc_f)
        left.plotly_chart(px.pie(alloc, names="kind", values="montant", hole=0.5, title="Répartition des actifs"),
                          width="stretch")
        if not tx_f.empty:
            flows = analysis.monthly_flows(tx_f)
            right.plotly_chart(px.bar(flows, x="mois", y=["revenus", "depenses"], barmode="group",
                                      title="Revenus vs dépenses"), width="stretch")
        st.dataframe(acc_f[["name", "bank", "kind", "holder", "balance", "rate", "monthly_payment", "balance_date"]],
                     hide_index=True, width="stretch")

# ---------- Dépenses ----------
with t_dep:
    if tx_f.empty:
        st.info("Importe des relevés pour analyser tes dépenses.")
    else:
        months = st.select_slider("Période", options=[3, 6, 12, 24], value=6, format_func=lambda m: f"{m} mois")
        cat = analysis.spending_by_category(tx_f, months)
        st.plotly_chart(px.bar(cat, x="par_mois", y="category", orientation="h", title="Dépenses mensuelles moyennes",
                               labels={"par_mois": "€/mois", "category": ""}).update_yaxes(autorange="reversed"),
                        width="stretch")
        subs = detect_subscriptions(tx_f)
        flows = analysis.monthly_flows(tx_f)
        st.subheader("💡 Pistes d'optimisation")
        for tip in analysis.optimisation_tips(tx_f, subs, analysis.balance_sheet(acc_f), flows):
            st.markdown(f"- {tip}")
        st.subheader("🔁 Prélèvements récurrents")
        st.dataframe(subs, hide_index=True, width="stretch")
        st.subheader("Transactions")
        st.dataframe(tx_f.sort_values("date", ascending=False)[["date", "account", "label", "amount", "category"]],
                     hide_index=True, width="stretch")

# ---------- Placements ----------
with t_plac:
    st.caption("Diagnostic informatif fondé sur des principes publics sourcés. Ce n'est pas un conseil en investissement "
               "personnalisé : pour une décision engageante, consulte un CIF enregistré à l'ORIAS.")
    if acc_f.empty:
        st.info("Ajoute tes comptes pour obtenir un diagnostic.")
    else:
        flows = analysis.monthly_flows(tx_f) if not tx_f.empty else pd.DataFrame()
        spend = flows.depenses.tail(6).mean() if not flows.empty else 0
        income = flows.revenus.tail(6).mean() if not flows.empty else 0
        icon = {"prioritaire": "🔴", "important": "🟠", "à étudier": "🔵"}
        for d in advice.diagnose(acc_f, analysis.balance_sheet(acc_f), spend, income):
            p = advice.PRINCIPLES[d["principe"]]
            with st.expander(f"{icon[d['niveau']]} {d['constat']}"):
                st.markdown(f"**{p['titre']}**\n\n{p['resume']}\n\n*Sources : {' ; '.join(p['sources'])}*")

# ---------- Comptes & import ----------
with t_import:
    st.subheader("Ajouter / mettre à jour un compte")
    with st.form("acc"):
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Nom du compte")
        bank = c2.text_input("Banque")
        kind = c3.selectbox("Type", KINDS)
        c4, c5, c6, c7 = st.columns(4)
        bal = c4.number_input("Solde (crédit : capital restant dû)", value=0.0, step=100.0)
        rate = c5.number_input("Taux %", value=0.0, step=0.1)
        mp = c6.number_input("Mensualité (crédit)", value=0.0, step=10.0)
        holder = c7.selectbox("Périmètre", HOLDERS)
        if st.form_submit_button("Enregistrer") and name:
            store.upsert_account(name, kind, bank, -abs(bal) if kind == "credit" else bal,
                                 pd.Timestamp.today().strftime("%Y-%m-%d"), rate or None, mp or None, holder)
            st.success("Compte enregistré")
            st.rerun()
    st.subheader("Importer des relevés (PDF / CSV / OFX)")
    st.caption("Les fichiers sont lus en mémoire et stockés uniquement dans la base chiffrée. Rien n'est envoyé à l'extérieur.")
    if acc.empty:
        st.info("Crée d'abord un compte.")
    else:
        target = st.selectbox("Compte", acc.name.tolist())
        st.caption("PDF : Société Générale et Boursorama reconnus, lecture générique pour les autres banques. "
                   "Vérifie le nombre d'opérations importées : si un PDF est mal lu, l'export CSV/OFX reste le plus fiable.")
        files = st.file_uploader("Relevés", type=["csv", "ofx", "qfx", "txt", "pdf"], accept_multiple_files=True)
        if files and st.button("Importer"):
            aid = int(acc.loc[acc.name == target, "id"].iat[0])
            for f in files:
                try:
                    n = store.add_transactions(aid, categorize(read_statement(f.name, f.getvalue())))
                    st.success(f"{f.name} : {n} nouvelles transactions")
                except Exception as e:
                    st.error(f"{f.name} : {e}")
