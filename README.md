# BDD Activités — Documentation

Mise à jour le 3 décembre 2026, d'après la lecture du code (outil non exécuté pour cette rédaction). Complétée le 14 décembre 2026 (chiffres, dossier d'activité, index v2, doublons et fusions, sauvegardes, ajout par lot, description de toutes les fonctionnalités ; version précédente : `_archives/readme_2026-12-14/`).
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

## Fonctionnalités

### 1. Bibliothèque d'activités (`http://localhost:8000/`)

- **Recherche** dans le titre, le titre et la description, ou la visée pédagogique.
- **Filtres** combinables, chacun avec exclusion possible : thématiques (OU / ET), type, famille, milieu, lieu, mois, météo, cycles, attendus scolaires (OU / ET), tags (OU / ET), « ⚠ À vérifier ». Tri par nom, nombre d'attendus, nombre de thématiques ou n° ; 50 résultats par page.
- **Calendrier nature** affiché près du filtre « Mois » : journées et nuits dédiées (Nuit de la chouette, Fête de la science…), table `evenement_calendrier`.
- **Fiche d'une activité** (panneau latéral) : classement (famille, types), description, visée pédagogique, thématiques, milieux, mois, cycles, attendus, tags, fichiers du dossier, 📂 ouvrir le dossier, activités liées, retours d'expérience (les 3 derniers, les autres repliés). Chaque ouverture est comptée (une fois par 10 min) pour le tableau de bord.
- **✏️ Modifier** : tous les champs de classement et les textes. **Tags** : ajouter, créer (« Nouveau », « Créer et ajouter »), renommer.
- **🗑️ Supprimer** : efface l'activité et tous ses liens dans la base, et déplace son dossier dans `Activités v2\_CORBEILLE` (corrigé le 14/12/2026 ; avant, il allait dans `Dropbox\Animation\_CORBEILLE`, où restent quelques dossiers). Seule une sauvegarde de la base permet de revenir en arrière : en faire une avant.
- Depuis la fiche : **Ajouter au séjour**, **☔ Ajouter comme activité si pluie**, **📚 Ajouter aux ressources en autonomie**, **＋ Ajouter au pôle bio** (voir ci-dessous).

### 2. Séjours de classe de découverte (bouton 📅 Séjours)

Schéma d'ensemble : `Process des séjours.pdf`.

**Fichiers lus** (dossier de l'année `Dropbox\CPAC\Documents projets\2026-2027`, défini par `DOSSIER_ANNEE` dans `chemins.py` : **à changer à chaque rentrée** ; médiateur : « Romain », dans `doc3.py`) :
- `Projets enseignants Trimestre N.xlsx` (dans `Trimestre N\` ou à la racine de l'année ; feuille « Trimestre N ») : séjours, école, enseignants, classes, unité, projet, objectifs, médiateurs du matin et de l'après-midi, délai du dossier ;
- `roulement_activites_matin.xlsx` : activités du matin selon l'unité (rose, orange, verte, bleue) et le jour ;
- `Référentiel écoles.xlsx` : catégorie de l'école (Hors EP, REP, REP+) ;
- `Contacts enseignants.xlsx` : adresses mail ;
- modèle de dossier `00000000 - Prénom Nom`.

**Seuls les séjours où Romain est médiateur d'après-midi sont pris en compte.**

**a. Démarrer un trimestre** (« 🚀 Nouveau trimestre » → aperçu, puis « 🚀 Tout lancer ») :
1. lecture des Projets enseignants du trimestre ; création ou mise à jour des séjours dans la base ;
2. création des dossiers manquants `Trimestre N\AAAAMMJJ - Nom enseignant` par copie du modèle (les fichiers `Séjour_00-00_Nom_…` sont renommés) ; un dossier existant n'est jamais remplacé ;
3. pré-remplissage de « Déroulé et objectifs » dans chaque nouveau dossier ;
4. pré-remplissage de `EDT trimestre N.xlsx` du pôle biodiversité (voir 3).

**b. Synchroniser** (🔄) : relit les 3 trimestres et met à jour les séjours (dates, enseignants, matinées…) sans toucher aux activités placées. Affiche des avertissements : école absente du référentiel, délai du dossier postérieur au séjour, ancien séjour introuvable qui avait des activités. « 📁 N séjour(s) sans dossier… » crée les dossiers manquants. La toute première synchronisation a créé `activites.db.bak-avant-doc3`.

**c. Emploi du temps d'un séjour** : grille lundi → jeudi × après-midi / veillée. Les matinées sont affichées d'après le roulement. On y ajoute des activités depuis leur fiche, on les déplace par glisser-déposer (dans un créneau ou vers un autre), on les retire (✕). En plus :
- **activité si pluie** : activité de secours, sans jour fixé ;
- **ressources en autonomie** : activités laissées à l'enseignant ;
- **commentaire** : note interne, absente des documents et des mails.

**d. Document « Déroulé et objectifs »** (`Séjour_JJ-MM_Nom_Déroulé&Objectifs-pédagogiques.docx`, dans le dossier du séjour) : rempli avec les infos du séjour, les matinées, les activités (description et objectif), l'activité pluie et les ressources. Il est mis à jour à chaque changement de l'emploi du temps et par le bouton « 📝 Mettre à jour ». **Une case retouchée à la main est conservée** : l'outil ne réécrit que les cases vides ou contenant encore son propre texte. Word doit être fermé, sinon la mise à jour échoue. La typographie suit un document de référence (`typo.py`, copies dans `sauvegardes_typo/`).

**e. Mails à l'enseignant** : trois modèles, « Invitation à l'appel », « Envoi du récapitulatif » et « Relance » (relance du rendez-vous tant que l'appel n'a pas eu lieu, puis relance du récapitulatif). Les destinataires sont cherchés dans `Contacts enseignants.xlsx`, avec rapprochement des orthographes voisines et signalement des noms introuvables. Les disponibilités sont à saisir ; « [à préciser] » signale un trou. Le texte est enregistré dans le dossier du séjour (`Mail - <modèle>.txt`) et des boutons copient les adresses, l'objet et le message. **L'outil n'envoie rien** : l'envoi se fait depuis la messagerie.

**f. Suivi des séjours** (`/static/suivi.html`, filtre par trimestre) : une ligne par séjour, 9 étapes.
- Automatiques : dossier créé ; appel fait (réponses saisies dans `Points-premi….docx` du dossier) ; emploi du temps rempli (4 après-midis + 1 activité pluie) ; retours d'activités rédigés.
- Cochées à la main : mail d'invitation, document envoyé, validé par l'enseignant, envoyé à la direction, ajouté à l'emploi du temps du Drive.
- Échéances : délai du dossier (Projets enseignants) et date limite d'envoi à la direction et au Drive, fixée à 7 jours avant le séjour. Les séjours en retard remontent dans la page Tâches.

**g. Retours d'expérience** : « ce qui a bien marché » / « à améliorer », par activité et par créneau. Ils sont stockés dans la table `retour_activite`, recopiés dans `retours.md` du dossier de l'activité (lecture seule : le modifier n'a pas d'effet) et affichés dans la fiche. Depuis le 8/12/2026, le bouton de saisie est retiré de l'emploi du temps : les retours sont importés chaque semaine depuis Notion par une **tâche planifiée de Claude sur l'ordinateur** (Claude desktop), hors de ce dossier. Le panneau de saisie existe encore dans le code (`spPanneauRetour`) mais n'est plus accessible.

### 3. Pôle biodiversité (bouton 🌿 Pôle bio)

- Pour chaque semaine où Romain est médiateur du matin (Projets enseignants), une ligne par unité, dans l'ordre des jours de passage au pôle (roulement). On y associe des activités (« ＋ Ajouter au pôle bio » depuis une fiche). Ce choix est enregistré dans la base (`edt_matin_activite`) seulement.
- `EDT trimestre N.xlsx` (dossier Pôle biodiversité de l'année) : 4 lignes par semaine, avec date, jour, unité, école, catégorie, niveau et enseignant pré-remplis. Les effectifs et l'activité restent à saisir. Une case déjà remplie n'est jamais modifiée.
- Tag « Pôle biodiversité » : liste dans `outils/tags/pole_biodiversite.txt`, attribuée par `outils/attribuer_tag.py`.

### 4. Avancement du travail (`/static/taches.html`)

Tâches par catégorie (Séjours, Pôle biodiversité, Équipe médiateurs, Autres, catégories ajoutables) : état (à faire / en cours / fait), priorité, échéance facultative. Un bandeau « ⏰ N séjours à relancer » reprend les retards du suivi des séjours.

### 5. Sélection des favoris (`/static/favoris.html`, `demarrer_favoris.bat`)

Passe en revue toutes les activités une à une pour les marquer favori ou écartée, avec une barre de progression. Les favoris reçoivent le tag `_FAVORIS` ; l'avancement est gardé dans `favoris_session.json`.

### 6. Tableau de bord (`/static/dashboard_bdd.html`)

Vue d'ensemble de la base : répartition par thématiques et attendus (EDD, disciplinaires, croisements), co-occurrences, attendus jamais utilisés, **données manquantes** (activités sans description, thématique ni cycle…) et **utilisation** des activités (consultations de fiches, nombre de séjours où elles servent).

## Base de données (au 14 décembre 2026)

1 903 activités, 100 thématiques, 12 types, 5 familles, 10 milieux, 14 tags, 4 cycles, 348 attendus.
Les tables des objectifs sont vides (abandonnées).
Baisse depuis le 3 décembre (1 997) : fusion des doublons (12/12), puis ajouts des recueils (13/12).

## Aucune API d'IA

L'analyse est faite par Claude, directement sur les dossiers. Les anciens scripts à API sont dans `_archives/scripts_ia_2026-12-03/`.

## Composition d'un dossier d'activité

Un dossier par activité dans `Activités v2\`, nommé exactement comme le champ `nom` de la base (le `chemin_dossier` pointe dessus). Il contient :
- **une fiche `_DESC_<nom>`** (PDF, Word, texte ou image) : obligatoire. Elle décrit l'activité de façon complète et autonome : déroulé, matériel, public, durée, lieu, saison, variantes. C'est elle que l'on lit pour classer.
- `_DESC_FR_<nom>` : traduction française quand la fiche d'origine est en anglais.
- **l'extrait source** (`Source - <ouvrage> - <titre>.pdf`) : les pages du recueil ou du guide d'où vient l'activité, découpées et vérifiées page par page en image.
- éventuellement des fichiers annexes (supports, images, sons, vidéos, fiches d'autres versions).

Règle de Romain (13/12/2026) : tout ajout, nouvelle activité ou complément d'une activité existante, s'accompagne d'une fiche `_DESC_` rédigée qui détaille bien l'activité, avec l'extrait source joint. Un simple PDF de recueil ne suffit pas.
Quand une activité reçoit une autre version (variante), le fichier de la variante est ajouté au dossier et la description de la base est complétée.
Les dossiers commençant par `_` (`_CORBEILLE`, `_index`) sont ignorés par l'outil.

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

## Index plein texte de la v2

`Activités v2\_index\` : recherche dans le texte de tous les fichiers des dossiers d'activités (OCR compris). Mode d'emploi : `Activités v2\_index\GUIDE.md`.
- Chercher : `Rechercher.bat`. Mettre à jour après des ajouts : `Mettre à jour l'index.bat` (sous Windows uniquement, jamais sur deux PC en même temps).
- Sert à vérifier les doublons avant un ajout et à repérer les fusions.

## Doublons et fusions (méthode appliquée en décembre 2026)

1. **Repérage** (lecture seule) : comparaison des noms, des descriptions de la base et du texte des fiches `_DESC_` (index v2), plus les fichiers identiques entre dossiers. Les paires candidates sont relues une à une.
2. **Tableau soumis à Romain** (`Activités v2\_index\Doublons activités v2*.xlsx`) : doublon, à fusionner, incluse, proche ou faux positif, avec une colonne « Ta décision ».
3. **Application au cas par cas**, seulement sur les lignes décidées, jamais par script de masse :
   - sauvegarde `activites.db.bak-avant-fusion-<passe>` ;
   - l'activité gardée conserve sa description ; si les deux versions abordent le thème différemment, les deux sont gardées dans un seul dossier et la description présente chaque version (« Version « nom » : … ») ;
   - les fichiers de l'activité absorbée rejoignent le dossier gardé ; le dossier vidé va dans `Activités v2\_CORBEILLE\fusion_<passe>_<date>` (rien n'est supprimé : Romain vide lui-même) ;
   - `a_verifier` note « Fusion… a absorbé X ».
4. Cas particulier : deux lignes de la base pointant le même dossier → fusion dans la base seule.

Scripts et journaux : `outils\travail_refonte\lots\doublons\`. Bilan : 4 passes, 1 997 → 1 867 activités ; base jugée propre le 12/12.

## Sauvegardes de la base

- Avant toute écriture dans `activites.db`, une copie est faite dans `_OUTIL` : `activites.db.bak-avant-<motif>` (ex. `-avant-fusion-passe3`, `-avant-recueils-p4`). Les scripts d'import et de fusion la créent eux-mêmes ; sinon la faire à la main. Puis accord de Romain avant d'écrire.
- Environ 4 Mo chacune. Elles sont exclues de git (`.gitignore`) : la sauvegarde est la seule copie de l'état antérieur.
- **Restaurer** : fermer la fenêtre « Serveur BDD » ; copier `activites.db` actuelle en `activites.db.bak-avant-restauration-<date>` ; copier la sauvegarde voulue sous le nom `activites.db` ; relancer. Les dossiers d'activités ne sont pas restaurés par cette opération (ceux déplacés lors d'une fusion sont dans `Activités v2\_CORBEILLE`).
- **Après restauration ou écriture** : vérifier qu'aucune copie en conflit Dropbox n'est apparue.
- **Rangement** : ne rien supprimer. Garder les plus récentes dans `_OUTIL` ; les anciennes peuvent être mises de côté dans un sous-dossier, que Romain vide lui-même.
- Écriture depuis la VM de Claude : SQLite crée et efface un fichier journal, il faut donc la permission de suppression sur le dossier Dropbox.

## Ajouter un lot d'activités tirées d'un recueil

Pour plusieurs activités d'un même guide, préférer à l'écriture manuelle le script `outils\travail_refonte\lots\import_recueils.py` :
1. Préparer les dossiers dans `Activités v2` (fiche `_DESC_` rédigée + extrait source, voir « Composition d'un dossier d'activité »).
2. Décrire le lot dans un fichier `spec_<nom>.json` : activités nouvelles (`new` : nom, description, objectif, type, famille, thématiques, milieux, mois, lieu, cycles, attendus), renommages (`rename`) et variantes ajoutées à une activité existante (`var` : fichier + texte ajouté à la description). Modèles : `spec_p2.json` à `spec_p4.json`.
3. Faire valider le classement par Romain, puis lancer `python3 import_recueils.py spec_<nom>.json` (depuis la VM de Claude ; chemins `~/mnt/Dropbox`).
Le script fait la sauvegarde `.bak-avant-recueils-<nom>`, ajoute le tag « Recueils », ignore ce qui est déjà présent (relançable sans doublon) et termine par un contrôle d'intégrité. Noter chaque ajout dans `lots\journal_recueils.tsv`.

## Autres scripts

- Contrôles : `verifier_dossiers`, `checker_desc_mixtes`, `scanner_desc_types`, `renommer_videos_desc`.
- `outils/` : export, tags, thématiques.
- Installation et imports d'origine : `create_schema`, `import_classification`, `import_pedagogies`, `import_attendus_v2`.

## Dangers

- Bouton 🗑️ Supprimer : efface définitivement les lignes de la base (pas de corbeille pour la base) ; seul le dossier est récupérable, dans `Activités v2\_CORBEILLE`.
- `outils/importer_anime` dépend d'un ancien import Excel : à vérifier avant usage.
- `config.json` : absent depuis le 14/12/2026 (son seul contenu, `excel_output`, ne servait plus ; copie dans `_archives/readme_2026-12-14/`). Facultatif : s'il est recréé, ses clés remplacent les valeurs par défaut : `dossier_annee`, `mediateur`, `dossier_edt`, `doc4_unites` (`toutes` ou `miennes`).

## Archives

- `_archives/scripts_ia_2026-12-03/` : scripts à API d'IA.
- `_archives/obsoletes_2026-12-03/` : `reinitialiser_bdd`, `migrate_excel`, `debug_migrate` et originaux des fichiers modifiés.
- `_archives/bdd_launcher_2026-12-03/` : BDD Launcher et scripts de réinitialisation des attendus et associations.
