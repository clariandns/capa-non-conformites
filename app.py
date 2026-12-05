"""Suivi des non-conformités et des actions correctives. Lancement : streamlit run app.py"""
import os
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import capa
import demo

st.set_page_config(page_title="Non-conformités et CAPA", layout="wide")
conn = capa.ouvrir(os.environ.get("CAPA_DB", Path(__file__).parent / "capa.db"))

with st.sidebar:
    st.header("Qui êtes-vous ?")
    nom = st.text_input("Nom", "Camille Martin")
    role = st.selectbox("Rôle", capa.ROLES)
    # shortcut: le rôle est déclaratif, sans authentification ; à brancher sur un annuaire avant tout usage réel
    st.caption("Démonstration : le rôle se choisit librement, il n'y a pas d'authentification.")
acteur = capa.Acteur(nom, role)


def tenter(operation, *arguments) -> None:
    """Lance l'opération ; un refus s'affiche, un succès recharge la page avec l'état à jour."""
    try:
        operation(conn, acteur, *arguments)
    except capa.Refus as refus:
        st.error(str(refus))
    else:
        st.rerun()


st.title("Non-conformités et actions correctives")
ncs = pd.read_sql_query("SELECT * FROM nc ORDER BY id DESC", conn)
actions = pd.read_sql_query("SELECT * FROM action ORDER BY id", conn)
if ncs.empty and st.button("Charger les données de démonstration"):
    demo.charger(conn)
    st.rerun()

onglet_declarer, onglet_traiter, onglet_indicateurs, onglet_journal = st.tabs(
    ["Déclarer", "Traiter", "Indicateurs", "Journal d'audit"])

with onglet_declarer:
    with st.form("declaration", clear_on_submit=True):
        zone = st.text_input("Zone ou équipement")
        gravite = st.radio("Gravité", capa.GRAVITES, horizontal=True)
        description = st.text_area("Ce qui a été constaté")
        if st.form_submit_button("Déclarer la non-conformité"):
            tenter(capa.declarer, zone, description, gravite)

with onglet_traiter:
    if ncs.empty:
        st.info("Aucune non-conformité déclarée.")
    else:
        libelles = {n.id: f"N° {n.id} · {n.statut} · {n.gravite} · {n.zone}" for n in ncs.itertuples()}
        nc = ncs.set_index("id").loc[st.selectbox("Non-conformité", libelles, format_func=libelles.get)]
        st.write(f"**{nc['description']}**")
        st.caption(f"Déclarée le {nc['creee_le']} par {nc['declarant']}")

        if nc["statut"] == "Ouverte":
            st.subheader("Analyse des causes : les 5 pourquoi")
            with st.form("analyse"):
                pourquoi = [st.text_input(f"Pourquoi n° {i} ?") for i in range(1, 6)]
                cause = st.text_input("Cause racine retenue")
                if st.form_submit_button("Enregistrer l'analyse"):
                    tenter(capa.analyser, int(nc.name), pourquoi, cause)
        else:
            st.subheader("Analyse des causes")
            for i, ligne in enumerate(nc["pourquoi"].split("\n"), 1):
                st.write(f"{i}. {ligne}")
            st.write(f"**Cause racine :** {nc['cause_racine']}")

            st.subheader("Actions correctives")
            for a in actions[actions["nc_id"] == nc.name].itertuples():
                gauche, droite = st.columns([4, 1])
                etat = f"faite le {a.faite_le}" if a.faite_le else f"à faire avant le {a.echeance}"
                gauche.write(f"{a.description} ({a.responsable}, {etat})")
                if not a.faite_le and droite.button("Marquer faite", key=f"faite{a.id}"):
                    tenter(capa.terminer_action, a.id)

        if nc["statut"] == "Analysée":
            with st.form("action", clear_on_submit=True):
                description = st.text_input("Nouvelle action")
                responsable = st.text_input("Responsable")
                echeance = st.date_input("Échéance", date.today())
                if st.form_submit_button("Ajouter l'action"):
                    tenter(capa.ajouter_action, int(nc.name), description, responsable, echeance)
            if st.button("Clôturer la non-conformité"):
                tenter(capa.cloturer, int(nc.name))

with onglet_indicateurs:
    en_retard = actions[actions["faite_le"].isna() & (actions["echeance"] < date.today().isoformat())]
    c1, c2, c3 = st.columns(3)
    c1.metric("Non-conformités ouvertes ou en cours", int((ncs["statut"] != "Clôturée").sum()))
    c2.metric("Actions à faire", int(actions["faite_le"].isna().sum()))
    c3.metric("Actions en retard", len(en_retard))
    if not ncs.empty:
        fig = px.histogram(ncs, x="gravite", color="statut", title="Non-conformités par gravité et par statut",
                           category_orders={"gravite": capa.GRAVITES, "statut": ["Ouverte", "Analysée", "Clôturée"]},
                           labels={"gravite": "Gravité", "statut": "Statut"})
        fig.update_yaxes(title="Nombre", dtick=1)
        st.plotly_chart(fig, width="stretch")
    if len(en_retard):
        st.write("Actions en retard :")
        st.dataframe(en_retard[["nc_id", "description", "responsable", "echeance"]], hide_index=True)

with onglet_journal:
    st.write("Chaque opération laisse une ligne : qui, avec quel rôle, quand, sur quelle non-conformité. "
             "La base de données refuse toute modification ou suppression de ces lignes.")
    st.dataframe(pd.read_sql_query("SELECT * FROM journal ORDER BY id DESC", conn), hide_index=True)
