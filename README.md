# Non-conformités et actions correctives (CAPA)

[![tests](https://github.com/clariandns/capa-non-conformites/actions/workflows/tests.yml/badge.svg)](https://github.com/clariandns/capa-non-conformites/actions/workflows/tests.yml)

![Une non-conformité clôturée : les 5 pourquoi, la cause racine et les actions correctives](docs/capture.jpg)

Quand un défaut est constaté sur une ligne, la norme ISO 9001 demande de le traiter jusqu'au bout : chercher la cause, décider des actions, vérifier qu'elles sont faites, et garder la trace de tout. Cette application suit ce parcours et empêche de sauter une étape.

## Le parcours d'une non-conformité

| Étape | Qui peut le faire | Règle imposée |
|---|---|---|
| Déclarer | Tout le monde | Zone, gravité et description obligatoires |
| Analyser (5 pourquoi) | Qualité | Au moins un « pourquoi » et une cause racine |
| Ajouter une action | Qualité | Seulement après l'analyse : une action répond à une cause connue |
| Terminer une action | Responsable d'action, Qualité | Une action ne se termine qu'une fois |
| Clôturer | Qualité | Refusé sans action, ou s'il reste une action à faire |

## Ce qui relève de la gouvernance

- **Séparation des rôles.** Les droits de chaque rôle sont dans une seule table (`DROITS` dans `capa.py`). Un opérateur déclare, il ne clôture pas.
- **Journal d'audit non modifiable.** Chaque opération écrit qui, avec quel rôle, quand et sur quelle non-conformité. Deux déclencheurs SQLite refusent toute modification ou suppression de ces lignes : la règle est dans la base, pas seulement dans l'application.
- **Une opération, une transaction.** Le changement et sa ligne de journal sont enregistrés ensemble ou pas du tout. Un refus ne laisse aucune trace partielle.

## Ce que montre l'application

- **Déclarer** : le formulaire de déclaration.
- **Traiter** : l'analyse par les 5 pourquoi, les actions et la clôture d'une non-conformité.
- **Indicateurs** : non-conformités en cours, actions à faire, actions en retard.
- **Journal d'audit** : toutes les opérations, la plus récente d'abord.

Un bouton charge quatre non-conformités fictives d'une ligne de conditionnement.

## Lancer le projet

Avec [uv](https://docs.astral.sh/uv/) :

```bash
uv run streamlit run app.py
```

```bash
uv run pytest
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `capa.py` | Règles du processus, droits des rôles, schéma SQLite et journal d'audit |
| `app.py` | Application Streamlit |
| `demo.py` | Données de démonstration, créées en passant par les règles du processus |
| `test_capa.py` | Tests : parcours complet, refus par rôle, refus de clôture, journal non modifiable, lancement de l'application |

## Limites

- Il n'y a pas d'authentification : le rôle se choisit dans la barre latérale. Avant tout usage réel, il faudrait le relier à l'annuaire de l'entreprise.
- Le journal est protégé contre l'application, pas contre quelqu'un qui a accès au fichier de la base.
- L'application illustre le principe des actions correctives de l'ISO 9001 ; elle n'a pas été vérifiée par rapport au texte de la norme.

Python 3.13, SQLite, pandas 3.1, Streamlit 1.68, Plotly 7.2.
