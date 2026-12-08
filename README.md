# BDD Activités — Documentation

Mise à jour le 3 décembre 2026, d'après la lecture du code (outil non exécuté pour cette rédaction).
Ancienne version : `_archives/scripts_ia_2026-12-03/README_ancien.md`.

Application web locale : bibliothèque d'activités nature, préparation des séjours, pôle biodiversité et suivi du travail.

## Lancement

`dist\BDD Demarrage.exe` (source : `demarrage_start.py`, compilé avec `compiler_launcher.bat`) :
1. démarre `serveur_app.bat` si le port 8000 ne répond pas (installe `requirements.txt`) ;
2. ouvre la bibliothèque (`http://localhost:8000/`) et l'avancement (`/static/taches.html`).

Fermer la fenêtre « Serveur BDD » arrête l'application.
Autres lanceurs : `demarrer_app.bat`, `demarrer_taches.bat`, `demarrer_favoris.bat`. « BDD Launcher » est abandonné ; `launcher_start.py` reste nécessaire à « BDD Demarrage ».

## Emplacements

- Activités : `Dropbox\Animation\Activités v2\` (un dossier par activité, fiche préfixée `_DESC_`).
- Documents de l'année : `Dropbox\CPAC\Documents projets\2026-2027` (défini dans `chemins.py`).
- Base : `activites.db` (partagée par Dropbox entre les postes ; surveiller les copies en conflit).
- `chemins.py` traduit à la lecture les chemins enregistrés sur un autre poste.

## Modules

| Fichier | Rôle |
|---|---|
| `main.py` | serveur FastAPI : activités, référentiels, tags, favoris, tableaux de bord |
| `sejours.py` (`/api/planning`) | synchronisation des séjours, dossiers, emploi du temps, pluie, ressources, retours, suivi, mails, pôle biodiversité |
| `taches.py` (`/api/taches`) | tâches par catégorie, statut, priorité, échéance |
| `calendrier.py` (`/api/calendrier`) | journées et nuits nature |
| `doc2.py` | remplit « Déroulé et objectifs » (ne remplace pas un texte retouché) |
| `doc3.py` | lit les projets enseignants, le roulement des matinées, le référentiel écoles ; crée les dossiers de séjour |
| `doc4.py` | emploi du temps trimestriel du pôle biodiversité |
| `mails.py` | mails à l'enseignant (invitation, récapitulatif, relance) |
| `suivi.py` | étapes d'avancement d'un séjour, dont l'envoi à la direction et l'ajout au Drive (limite : 7 jours avant le séjour) |
| `retours.py` | retours d'expérience (base, recopiés dans `retours.md`) |
| `typo.py` | typographie du document « Déroulé et objectifs » |

Pages (`static/`) : `index.html`, `taches.html`, `suivi.html`, `dashboard_bdd.html`, `favoris.html`.

Excel **utilisés** : plannings des séjours, projets enseignants, roulement des matinées, référentiel écoles, EDT du pôle biodiversité.
Excel **abandonné** : `Activités v2 ajouts.xlsx`.

## Base de données (au 3 décembre 2026)

1 997 activités, 100 thématiques, 12 types, 5 familles, 10 milieux, 12 tags, 4 cycles, 348 attendus.
Les tables des objectifs sont vides (abandonnées).

## Aucune API d'IA

L'analyse est faite par Claude, directement sur les dossiers. Les anciens scripts à API sont dans `_archives/scripts_ia_2026-12-03/`.

## Ajouter une activité (procédure pour Claude)

La référence de classement est `outils/travail_refonte/MANUEL_ANALYSE.md` : la suivre pour les thématiques, type, famille, milieux, mois, lieu, cycles et doutes.

1. Repérer les dossiers de `Activités v2` absents de la table `activite` (comparaison sur `nom` ; ignorer les dossiers commençant par `_`). Vérifier les doublons.
2. Lire intégralement la fiche `_DESC_`. Si elle est en anglais, créer à côté une version `_DESC_FR_`.
3. Proposer à Romain le classement, avec une justification par champ. Ne rien écrire avant son accord.
4. Sauvegarder la base : `activites.db.bak-avant-<motif>`. Vérifier qu'aucune copie en conflit n'est apparue.
5. Écrire :
   - `activite` : `nom`, `chemin_dossier` (même format que les lignes existantes), `description` (2 à 4 phrases), `objectif_texte` (1 à 2 phrases), `lieu`, `mois_*`, `meteo_*`, `type_principal_id`, `type_secondaire_id`, `famille_id`, `a_verifier`, `date_creation` ;
   - `activite_thematique`, `activite_milieu`, `activite_tag` ;
   - `activite_cycle`, `activite_cycle_analysee` (statut `ok` ou `inadapte`), `activite_attendu`.
6. Relire les lignes écrites et contrôler la fiche dans l'application.

Règles reprises des anciens scripts :
- **Météo** : cocher seulement si l'activité est impossible sans cette condition.
- **Cycle 1** : exclu si lecture ou écriture autonome. Respecter l'âge indiqué par la fiche.
- **Attendus** : très sélectif, uniquement ceux directement travaillés, 10 au maximum par cycle.

## Autres scripts

- Contrôles : `verifier_dossiers`, `checker_desc_mixtes`, `scanner_desc_types`, `renommer_videos_desc`.
- `outils/` : export, tags, thématiques.
- Installation et imports d'origine : `create_schema`, `import_classification`, `import_pedagogies`, `import_attendus_v2`.

## Dangers

- `outils/importer_anime` dépend d'un ancien import Excel : à vérifier avant usage.
- `config.json` : lu aussi par les modules de séjours ; ne pas le supprimer sans vérification.

## Archives

- `_archives/scripts_ia_2026-12-03/` : scripts à API d'IA.
- `_archives/obsoletes_2026-12-03/` : `reinitialiser_bdd`, `migrate_excel`, `debug_migrate` et originaux des fichiers modifiés.
- `_archives/bdd_launcher_2026-12-03/` : BDD Launcher et scripts de réinitialisation des attendus et associations.
