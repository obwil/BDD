import json, glob, os, sqlite3, sys
sys.stdout.reconfigure(encoding="utf8")
c = sqlite3.connect("file:c:/Users/moina/Dropbox/Outils/BDD activités/_OUTIL/activites.db?mode=ro", uri=True)
M = "jan fev mar avr mai jun jul aou sep oct nov dec".split()
for f in sorted(glob.glob("lots/lot_*/paquet_*.json")):
    d = os.path.dirname(f) + "/fiches/"; os.makedirs(d, exist_ok=True)
    for i, o in json.load(open(f, encoding="utf8")).items():
        lieu = c.execute("select lieu from activite where id=?", (i,)).fetchone()[0]
        mo = c.execute("select " + ",".join("coalesce(mois_" + x + ",0)" for x in M) + " from activite where id=?", (i,)).fetchone()
        cy = ",".join(x[0] for x in c.execute("select cy.code from activite_cycle ac join cycle cy on cy.id=ac.cycle_id where ac.activite_id=?", (i,)))
        mois = ",".join(str(k + 1) for k, v in enumerate(mo) if v) or "aucun"
        h = "ID: %s\nNOM: %s\nFICHIER: %s (%s page(s), %d caractères extraits)\nSCAN_A_LIRE_VISUELLEMENT: %s\nDESCRIPTION_BASE (tronquée, à ne pas utiliser pour classer): %s\nANCIEN (comparaison seulement): lieu=%s ; mois=%s ; cycles=%s\nAUTRES FICHIERS DU DOSSIER: %s\n===== TEXTE INTÉGRAL DE LA FICHE =====\n" % (
            i, o["nom"], o["fichier"], o["pages"], o["nb_car"], "OUI" if o["scan"] else "non", (o["description_base"] or "")[:300].replace("\n", " "), lieu, mois, cy or "aucun", "; ".join(o["autres_fichiers"]))
        open(d + "%s.txt" % i, "w", encoding="utf8").write(h + o["texte"] + "\n===== FIN DE LA FICHE =====\n")
print("ok")
