"""Prépare les lots : référentiel texte, paquets de fiches (texte intégral extrait), rendu des scans. Lecture seule de la base."""
import sqlite3, os, glob, re, zipfile, json, sys, openpyxl
sys.stdout.reconfigure(encoding="utf8")
try: import fitz
except ImportError: fitz = None
ROOT = "c:/Users/moina/Dropbox/Outils/BDD activités/_OUTIL/"
T = ROOT + "outils/travail_refonte/"
S = "C:/Users/moina/AppData/Local/Temp/claude/52f5109a260b208f/d17f697f-92fc-4c87-b63f-e09164ff8b05/scratchpad/"
c = sqlite3.connect("file:" + ROOT + "activites.db?mode=ro", uri=True)

def referentiel():
    wb = openpyxl.load_workbook(ROOT + "outils/referentiel_refonte.xlsx", data_only=True)
    o = ["# RÉFÉRENTIEL (codes à utiliser)\n", "## Thématiques (code | chemin | feuille?)"]
    for r in wb["Thématiques"].iter_rows(min_row=2, values_only=True):
        if r[0]: o.append("%s | %s | %s" % (r[0], r[4], r[5]))
    for nom, tit in (("Types", "Types (code | nom | définition | test | à ne pas confondre)"), ("Familles", "Familles (code | nom | définition | test)"),
                     ("Milieux", "Milieux (code | nom | définition | mots)")):
        o.append("\n## " + tit)
        for r in wb[nom].iter_rows(min_row=2, values_only=True):
            if r[0]: o.append(" | ".join(str(x) for x in r[:5] if x))
    o.append("\n## Mois : repères de cohérence (le texte de la fiche prime)")
    for r in wb["Mois"].iter_rows(values_only=True):
        if any(r): o.append(" | ".join(str(x) for x in r if x))
    open(T + "outils_lots/REFERENTIEL.txt", "w", encoding="utf8").write("\n".join(o))

def lire(f):
    e = os.path.splitext(f)[1].lower()
    try:
        if e == ".pdf":
            d = fitz.open(f); return "\n".join(p.get_text() for p in d), len(d)
        if e == ".txt": return open(f, encoding="utf8", errors="ignore").read(), 1
        if e == ".docx": return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", zipfile.ZipFile(f).read("word/document.xml").decode("utf8", "ignore"))), 1
    except Exception: pass
    return "", 0

def lots(nlot=19, taille=10):
    test = set(json.load(open(S + "lot_test_ids.json")))
    ids = [r[0] for r in c.execute("select id from activite order by id") if r[0] not in test]
    per = -(-len(ids) // nlot)
    for L in range(nlot):
        part = ids[L * per:(L + 1) * per]
        for k in range(0, len(part), taille):
            pq = {}
            for i in part[k:k + taille]:
                nom, p, d, lieu = c.execute("select nom,chemin_dossier,description,lieu from activite where id=?", (i,)).fetchone()
                p = re.sub(r"^file:///", "", p or "").replace("/", "\\")
                fs = glob.glob(os.path.join(p, "_DESC_*"))
                f = fs[0] if fs else ""
                t, n = lire(f) if f else ("", 0)
                t = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()
                autres = sorted(x for x in os.listdir(p) if not x.startswith("_DESC_"))[:15] if os.path.isdir(p) else []
                pq[i] = dict(nom=nom, fichier=f, pages=n, nb_car=len(t), scan=len(t) < 80, texte=t, description_base=d, dossier=p, autres_fichiers=autres)
            d = T + "lots/lot_%02d/" % (L + 1); os.makedirs(d, exist_ok=True)
            json.dump(pq, open(d + "paquet_%02d.json" % (k // taille), "w", encoding="utf8"), ensure_ascii=False)
    print(len(ids), "activités,", nlot, "lots de", per)

if __name__ == "__main__":
    referentiel(); lots()
