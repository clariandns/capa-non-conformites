import sqlite3
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import capa
import demo

OPERATEUR = capa.Acteur("Léa", "Opérateur")
RESPONSABLE = capa.Acteur("Hugo", "Responsable d'action")
QUALITE = capa.Acteur("Karim", "Qualité")


@pytest.fixture
def conn():
    return capa.ouvrir(":memory:")


def statut(conn, nc_id):
    return conn.execute("SELECT statut FROM nc WHERE id = ?", (nc_id,)).fetchone()[0]


def test_parcours_complet_et_journal(conn):
    nc = capa.declarer(conn, OPERATEUR, "L1", "Fuite", "Majeure")
    capa.analyser(conn, QUALITE, nc, ["Joint usé", ""], "Joint hors gamme")
    action = capa.ajouter_action(conn, QUALITE, nc, "Changer le joint", "Hugo", date(2026, 12, 31))
    capa.terminer_action(conn, RESPONSABLE, action)
    capa.cloturer(conn, QUALITE, nc)
    assert statut(conn, nc) == "Clôturée"
    journal = conn.execute("SELECT evenement, utilisateur, role FROM journal ORDER BY id").fetchall()
    assert [tuple(ligne) for ligne in journal] == [
        ("Déclaration", "Léa", "Opérateur"), ("Analyse", "Karim", "Qualité"),
        ("Action ajoutée", "Karim", "Qualité"), ("Action terminée", "Hugo", "Responsable d'action"),
        ("Clôture", "Karim", "Qualité")]


def test_un_operateur_ne_peut_ni_analyser_ni_cloturer(conn):
    nc = capa.declarer(conn, OPERATEUR, "L1", "Fuite", "Mineure")
    with pytest.raises(capa.Refus):
        capa.analyser(conn, OPERATEUR, nc, ["Joint usé"], "Joint hors gamme")
    with pytest.raises(capa.Refus):
        capa.cloturer(conn, OPERATEUR, nc)
    assert statut(conn, nc) == "Ouverte"


def test_pas_d_action_avant_l_analyse(conn):
    nc = capa.declarer(conn, OPERATEUR, "L1", "Fuite", "Mineure")
    with pytest.raises(capa.Refus):
        capa.ajouter_action(conn, QUALITE, nc, "Changer le joint", "Hugo", date(2026, 12, 31))


def test_cloture_refusee_sans_action_ou_avec_action_en_cours(conn):
    nc = capa.declarer(conn, OPERATEUR, "L1", "Fuite", "Mineure")
    capa.analyser(conn, QUALITE, nc, ["Joint usé"], "Joint hors gamme")
    with pytest.raises(capa.Refus, match="aucune action"):
        capa.cloturer(conn, QUALITE, nc)
    capa.ajouter_action(conn, QUALITE, nc, "Changer le joint", "Hugo", date(2026, 12, 31))
    with pytest.raises(capa.Refus, match="restent à terminer"):
        capa.cloturer(conn, QUALITE, nc)
    assert statut(conn, nc) == "Analysée"


def test_un_refus_n_ecrit_rien_au_journal(conn):
    with pytest.raises(capa.Refus):
        capa.declarer(conn, capa.Acteur(" ", "Opérateur"), "L1", "Fuite", "Mineure")
    with pytest.raises(capa.Refus):
        capa.declarer(conn, OPERATEUR, "L1", "", "Mineure")
    assert conn.execute("SELECT COUNT(*) FROM journal").fetchone()[0] == 0


def test_le_journal_ne_se_modifie_pas_et_ne_se_supprime_pas(conn):
    capa.declarer(conn, OPERATEUR, "L1", "Fuite", "Mineure")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE journal SET utilisateur = 'Autre'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM journal")
    assert conn.execute("SELECT utilisateur FROM journal").fetchone()[0] == "Léa"


def test_l_application_se_lance_et_charge_la_demonstration(tmp_path, monkeypatch):
    monkeypatch.setenv("CAPA_DB", str(tmp_path / "test.db"))
    app = AppTest.from_file(str(Path(__file__).parent / "app.py")).run(timeout=60)
    assert not app.exception
    app.button[0].click().run(timeout=60)
    assert not app.exception
    assert app.metric[2].label == "Actions en retard" and app.metric[2].value == "1"


def test_la_demonstration_respecte_le_processus(conn):
    demo.charger(conn)
    par_statut = dict(conn.execute("SELECT statut, COUNT(*) FROM nc GROUP BY statut").fetchall())
    assert par_statut == {"Analysée": 1, "Clôturée": 1, "Ouverte": 2}
