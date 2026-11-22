# Consignes de travail d'un paquet (à appliquer à la lettre)

Tu analyses un paquet de ~10 activités nature. Chemins de base : `c:/Users/moina/Dropbox/Outils/BDD activités/_OUTIL/outils/travail_refonte/`.

## À lire AVANT de commencer
1. `MANUEL_ANALYSE.md` (la méthode, qui fait foi). 2. `outils_lots/REFERENTIEL.txt` (codes thématiques T0xx, types TY, familles FA, milieux MI, repères de mois).

## Pour chaque activité du paquet
- La fiche est dans `lots/lot_NN/fiches/<id>.txt` (texte intégral extrait). **Lis-la en entier, jusqu'à la dernière ligne** (si le fichier est long, lis par tranches avec offset/limit jusqu'à `===== FIN DE LA FICHE =====`). Le résumé de la base est tronqué et interdit pour classer. N'utilise PAS les anciens tags/thématiques/objectifs (l'« ANCIEN » mois/lieu/cycles sert uniquement à comparer).
- Si `SCAN_A_LIRE_VISUELLEMENT: OUI` (ou texte < 80 caractères) : rends les pages avec `python outils_lots/rendre.py "<FICHIER>" "<scratch>/img_<id>"` puis lis chaque PNG avec Read (images : Read direct du fichier). Lis toutes les pages. Mets le dossier de rendu dans ton répertoire de travail temporaire, pas dans le projet.
- Fiche vide/illisible : écris toi-même une description (titre, autres fichiers) dans `ver` et signale-le. Doublon probable (même fiche qu'une autre) : signale-le.
- Ne modifie JAMAIS la base ni le référentiel. Seul fichier à écrire : ton fichier de résultats.

## Règles de décision (résumé ; le manuel prime)
- Thématiques : 1 ou 2 codes, la plus précise ; si aucune ne convient, une thématique plus large qui porte l'objectif réel ; `-:<étiquette courte>` seulement pour une activité sans lien avec la nature.
- Type principal + secondaire facultatif (TY01–TY12) ; une famille (FA1–FA5) selon la finalité (tests du référentiel).
- Milieux : seulement si lieu proposé/actuel est Extérieur ou Intérieur/Extérieur ; "MI00" exclusif ; max 3 ; sinon chaîne vide.
- Mois par PROJECTION SAISONNIÈRE : besoins de la fiche → disponibilité à chaque saison → mois retenus ; vide = toute l'année. Le texte de la fiche prime sur le tableau des repères ; saison explicite dans la fiche = retenue. Si le phénomène est absent des repères et que la fiche ne tranche pas, signale « mois non sourcé » dans `ver`.
- Lieu : `lieu` = nouvelle valeur ("Intérieur", "Extérieur", "Intérieur/Extérieur") SEULEMENT si l'ancienne est vide/inversée/fausse ; sinon "" (garder) mais justifie.
- Cycles : `cyc` = proposition (ex. "C3,C4") SEULEMENT si manquant ou incohérent avec le public de la fiche (C1 3-6, C2 6-9, C3 9-12, C4 12-15 ; lycée → C4 + signaler) ; sinon "".
- Chaque champ : une justification d'une phrase tirée de la fiche (jamais vide). `ver` : doutes (vide si aucun) ; ne signale pas par réflexe, signale quand il y a un vrai doute (thématique de repli, mois non sourcé, doublon, hors nature, animaux/plantes protégés, public incohérent, contenu sensible).

## Format du fichier de résultats (`lots/lot_NN/res_KK.py`, écrit avec Write, UTF-8)
```
R=[]
def r(id,th,thj,ty,ty2,tyj,fa,faj,mi,mij,mois,moisj,lieu,lieuj,cyc,cycj,ver):
    R.append(dict(id=id,th=th,thj=thj,ty=ty,ty2=ty2,tyj=tyj,fa=fa,faj=faj,mi=mi,mij=mij,mois=mois,moisj=moisj,lieu=lieu,lieuj=lieuj,cyc=cyc,cycj=cycj,ver=ver))
r(17,"T044,T004","…","TY11","TY10","…","FA2","…","MI03","…","3-10","…","","…","C4","…","…")
```
`th` : "T044,T004" ou "-:étiquette" ; `ty2` : "" si aucun ; `mi` : "MI01,MI02" ou "" ; `mois` : "3-10", "9-12,1-5" ou "" (toute l'année) ; `lieu`/`cyc`/`ver` : "" si rien. Une ligne r(...) par activité, TOUTES les activités du paquet (ids de `paquet_KK.json`). Les chaînes contiennent des apostrophes/guillemets : utilise des guillemets doubles et échappe les guillemets internes (ou utilise « » dans le texte).
Après écriture, vérifie en lançant : `python -c "exec(open('lots/lot_NN/res_KK.py',encoding='utf8').read()); print(len(R))"` et que le nombre égale celui des activités du paquet.

## Rapport final (court)
Dis seulement : nombre de fiches lues en entier, nombre de scans lus visuellement, nombre d'activités signalées à vérifier, et toute fiche que tu n'as pas pu lire intégralement (raison). Pas de recopie des résultats.

## Précisions ajoutées après le lot 01
- `ver` : le lot 01 a signalé 87 % des fiches, c'est trop. Un signalement doit changer ce que l'humain décide. Ne signale PAS : « famille choisie faute de mieux » sur une activité hors nature déjà marquée `-:` ; un mois « non sourcé » quand la fiche ne demande aucun besoin saisonnier ; un doute léger déjà justifié dans le champ concerné. Signale : doublon, fiche vide, hors nature (une seule mention), thématique de repli réellement douteuse, mois contraints non vérifiables, public incohérent, animaux/plantes protégés, contenu sensible, sécurité.
- Les thématiques « Vivre ensemble » et « Système sensoriel » n'existent plus ; utilise le référentiel tel quel.
- Si `rendre.py` ne produit rien (accents dans le chemin), copie la fiche dans ton répertoire temporaire sous un nom simple, ou lis l'image directement avec Read.
