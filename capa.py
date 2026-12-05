"""Non-conformités et actions correctives (CAPA) : règles du processus et stockage SQLite.

Chaque opération vérifie le rôle de l'acteur, applique la règle du processus et écrit une ligne
dans le journal d'audit, le tout dans la même transaction.
"""
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

ROLES = ["Opérateur", "Responsable d'action", "Qualité"]
GRAVITES = ["Mineure", "Majeure", "Critique"]
DROITS = {
    "declarer": set(ROLES),
    "analyser": {"Qualité"},
    "ajouter_action": {"Qualité"},
    "terminer_action": {"Responsable d'action", "Qualité"},
    "cloturer": {"Qualité"},
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS nc (
    id INTEGER PRIMARY KEY, creee_le TEXT NOT NULL, declarant TEXT NOT NULL, zone TEXT NOT NULL,
    description TEXT NOT NULL, gravite TEXT NOT NULL CHECK (gravite IN ('Mineure', 'Majeure', 'Critique')),
    statut TEXT NOT NULL DEFAULT 'Ouverte' CHECK (statut IN ('Ouverte', 'Analysée', 'Clôturée')),
    pourquoi TEXT, cause_racine TEXT, cloturee_le TEXT);
CREATE TABLE IF NOT EXISTS action (
    id INTEGER PRIMARY KEY, nc_id INTEGER NOT NULL REFERENCES nc(id), description TEXT NOT NULL,
    responsable TEXT NOT NULL, echeance TEXT NOT NULL, faite_le TEXT);
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY, horodatage TEXT NOT NULL, utilisateur TEXT NOT NULL, role TEXT NOT NULL,
    evenement TEXT NOT NULL, nc_id INTEGER NOT NULL REFERENCES nc(id), detail TEXT NOT NULL);
-- Le journal d'audit n'accepte que des ajouts : la base refuse elle-même toute modification
CREATE TRIGGER IF NOT EXISTS journal_sans_modification BEFORE UPDATE ON journal
BEGIN SELECT RAISE(ABORT, 'le journal d''audit ne se modifie pas'); END;
CREATE TRIGGER IF NOT EXISTS journal_sans_suppression BEFORE DELETE ON journal
BEGIN SELECT RAISE(ABORT, 'le journal d''audit ne se supprime pas'); END;
"""


class Refus(Exception):
    """Opération interdite par les droits du rôle ou par une règle du processus."""


@dataclass(frozen=True)
class Acteur:
    nom: str
    role: str


def ouvrir(chemin) -> sqlite3.Connection:
    conn = sqlite3.connect(chemin)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def _autoriser(acteur: Acteur, operation: str) -> None:
    if not acteur.nom.strip():
        raise Refus("Le nom de l'utilisateur est obligatoire : il est écrit dans le journal d'audit.")
    if acteur.role not in DROITS[operation]:
        raise Refus(f"Le rôle « {acteur.role} » n'a pas le droit de faire cette opération.")


def _tracer(conn, acteur: Acteur, evenement: str, nc_id: int, detail: str) -> None:
    conn.execute("INSERT INTO journal (horodatage, utilisateur, role, evenement, nc_id, detail) "
                 "VALUES (?, ?, ?, ?, ?, ?)",
                 (datetime.now().isoformat(timespec="seconds"), acteur.nom.strip(), acteur.role,
                  evenement, nc_id, detail))


def _nc(conn, nc_id: int, statut_attendu: str) -> sqlite3.Row:
    nc = conn.execute("SELECT * FROM nc WHERE id = ?", (nc_id,)).fetchone()
    if nc is None:
        raise Refus(f"La non-conformité {nc_id} n'existe pas.")
    if nc["statut"] != statut_attendu:
        raise Refus(f"La non-conformité {nc_id} est « {nc['statut']} » : il faut qu'elle soit "
                    f"« {statut_attendu} » pour cette opération.")
    return nc


def declarer(conn, acteur: Acteur, zone: str, description: str, gravite: str) -> int:
    _autoriser(acteur, "declarer")
    if not zone.strip() or not description.strip():
        raise Refus("La zone et la description sont obligatoires.")
    if gravite not in GRAVITES:
        raise Refus(f"Gravité inconnue : {gravite}.")
    with conn:
        nc_id = conn.execute(
            "INSERT INTO nc (creee_le, declarant, zone, description, gravite) VALUES (?, ?, ?, ?, ?)",
            (date.today().isoformat(), acteur.nom.strip(), zone.strip(), description.strip(), gravite)).lastrowid
        _tracer(conn, acteur, "Déclaration", nc_id, f"{gravite} · {zone.strip()}")
    return nc_id


def analyser(conn, acteur: Acteur, nc_id: int, pourquoi: list[str], cause_racine: str) -> None:
    """Enregistre les « pourquoi » successifs et la cause racine ; la NC devient « Analysée »."""
    _autoriser(acteur, "analyser")
    pourquoi = [p.strip() for p in pourquoi if p.strip()]
    if not pourquoi or not cause_racine.strip():
        raise Refus("Il faut au moins un « pourquoi » et une cause racine.")
    with conn:
        _nc(conn, nc_id, "Ouverte")
        conn.execute("UPDATE nc SET statut = 'Analysée', pourquoi = ?, cause_racine = ? WHERE id = ?",
                     ("\n".join(pourquoi), cause_racine.strip(), nc_id))
        _tracer(conn, acteur, "Analyse", nc_id, f"Cause racine : {cause_racine.strip()}")


def ajouter_action(conn, acteur: Acteur, nc_id: int, description: str, responsable: str, echeance: date) -> int:
    """Une action se décide sur une cause connue : la NC doit être « Analysée »."""
    _autoriser(acteur, "ajouter_action")
    if not description.strip() or not responsable.strip():
        raise Refus("La description et le responsable de l'action sont obligatoires.")
    with conn:
        _nc(conn, nc_id, "Analysée")
        action_id = conn.execute(
            "INSERT INTO action (nc_id, description, responsable, echeance) VALUES (?, ?, ?, ?)",
            (nc_id, description.strip(), responsable.strip(), echeance.isoformat())).lastrowid
        _tracer(conn, acteur, "Action ajoutée", nc_id,
                f"{description.strip()} · {responsable.strip()} · échéance {echeance.isoformat()}")
    return action_id


def terminer_action(conn, acteur: Acteur, action_id: int) -> None:
    _autoriser(acteur, "terminer_action")
    with conn:
        action = conn.execute("SELECT * FROM action WHERE id = ?", (action_id,)).fetchone()
        if action is None:
            raise Refus(f"L'action {action_id} n'existe pas.")
        if action["faite_le"]:
            raise Refus(f"L'action {action_id} est déjà terminée.")
        _nc(conn, action["nc_id"], "Analysée")
        conn.execute("UPDATE action SET faite_le = ? WHERE id = ?", (date.today().isoformat(), action_id))
        _tracer(conn, acteur, "Action terminée", action["nc_id"], action["description"])


def cloturer(conn, acteur: Acteur, nc_id: int) -> None:
    """Clôture refusée tant qu'il n'y a pas d'action ou qu'une action reste à faire."""
    _autoriser(acteur, "cloturer")
    with conn:
        _nc(conn, nc_id, "Analysée")
        total, restantes = conn.execute(
            "SELECT COUNT(*), COUNT(*) - COUNT(faite_le) FROM action WHERE nc_id = ?", (nc_id,)).fetchone()
        if total == 0:
            raise Refus("Clôture refusée : aucune action corrective n'a été définie.")
        if restantes:
            raise Refus(f"Clôture refusée : {restantes} action(s) restent à terminer.")
        conn.execute("UPDATE nc SET statut = 'Clôturée', cloturee_le = ? WHERE id = ?",
                     (date.today().isoformat(), nc_id))
        _tracer(conn, acteur, "Clôture", nc_id, f"{total} action(s) terminée(s)")
