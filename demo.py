"""Jeu de démonstration : quatre non-conformités fictives, créées en passant par les règles du processus."""
from datetime import date, timedelta

import capa

OPERATEUR = capa.Acteur("Léa Bernard", "Opérateur")
QUALITE = capa.Acteur("Karim Haddad", "Qualité")
MAINTENANCE = capa.Acteur("Hugo Lefèvre", "Responsable d'action")


def charger(conn) -> None:
    aujourdhui = date.today()

    nc = capa.declarer(conn, OPERATEUR, "Remplisseuse L1", "Volume sous la tolérance sur 3 flacons du lot 2411", "Majeure")
    capa.analyser(conn, QUALITE, nc, [
        "Le volume dosé est trop faible",
        "La buse n°4 délivre moins que les autres",
        "Le joint de la buse est usé",
        "Le joint n'a pas été changé à la dernière maintenance préventive",
        "La gamme de maintenance ne mentionne pas ce joint",
    ], "La gamme de maintenance préventive ne prévoit pas le remplacement du joint de buse")
    a1 = capa.ajouter_action(conn, QUALITE, nc, "Remplacer les joints des 8 buses", MAINTENANCE.nom, aujourdhui)
    a2 = capa.ajouter_action(conn, QUALITE, nc, "Ajouter le joint de buse à la gamme préventive", MAINTENANCE.nom,
                             aujourdhui + timedelta(days=7))
    capa.terminer_action(conn, MAINTENANCE, a1)
    capa.terminer_action(conn, MAINTENANCE, a2)
    capa.cloturer(conn, QUALITE, nc)

    nc = capa.declarer(conn, OPERATEUR, "Étiqueteuse L1", "Étiquettes décalées de 4 mm après le changement de format", "Mineure")
    capa.analyser(conn, QUALITE, nc, [
        "Le guide n'est pas à la bonne cote",
        "Le réglage se fait à l'œil",
        "La fiche de réglage du format 500 mL n'existe pas",
    ], "Pas de fiche de réglage pour le format 500 mL")
    capa.ajouter_action(conn, QUALITE, nc, "Rédiger la fiche de réglage du format 500 mL", MAINTENANCE.nom,
                        aujourdhui - timedelta(days=3))  # échéance dépassée : visible dans les indicateurs

    capa.declarer(conn, OPERATEUR, "Palettiseur", "Palette filmée sans étiquette de traçabilité", "Critique")
    capa.declarer(conn, QUALITE, "Réception matières", "Certificat matière manquant sur une livraison de bouchons", "Majeure")
