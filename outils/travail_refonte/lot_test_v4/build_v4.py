"""Assemble les 12 paquets p_0..p_11 du lot test v4 en un classeur Excel (lecture seule de la base)."""
import sqlite3, openpyxl, collections, json
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

D = "c:/Users/moina/Dropbox/Outils/BDD activités/_OUTIL/"
P = D + "outils/travail_refonte/lot_test_v4/"
IDS = "C:/Users/moina/AppData/Local/Temp/claude/52f5109a260b208f/d17f697f-92fc-4c87-b63f-e09164ff8b05/scratchpad/lot_test_ids.json"
R = []
for i in range(12):
    ns = {}
    exec(open(P + "p_%d.py" % i, encoding="utf8").read(), ns)
    R += ns["R"]
ids = json.load(open(IDS))
manq = [i for i in ids if i not in [r["id"] for r in R]]
assert not manq and len(R) == len(ids), (len(R), manq)

ref = openpyxl.load_workbook(D + "outils/referentiel_refonte.xlsx", data_only=True)
def liste(nom, pref, col=2):
    return {r[0]: r[col] for r in ref[nom].iter_rows(min_row=2, values_only=True) if r[0] and str(r[0]).startswith(pref)}
th = liste("Thématiques", "T"); ty = liste("Types", "TY", 1); fa = liste("Familles", "FA", 1); mi = liste("Milieux", "MI", 1)

c = sqlite3.connect("file:" + D + "activites.db?mode=ro", uri=True)
M = "jan fev mar avr mai jun jul aou sep oct nov dec".split()

def expand(s):
    if not s:
        return list(range(1, 13))
    out = []
    for p in s.split(","):
        if "-" in p:
            a, b = map(int, p.split("-"))
            out += list(range(a, b + 1)) if a <= b else list(range(a, 13)) + list(range(1, b + 1))
        else:
            out.append(int(p))
    return sorted(set(out))

fmt = lambda l: "toute l'année" if len(l) == 12 else ",".join(map(str, l))

wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lot test"
ws.append(["id", "Activité", "Thématiques", "Justification thématiques", "Type principal", "Type secondaire", "Justification type",
           "Famille", "Justification famille", "Milieux", "Justification milieux", "Mois proposés", "Projection saisonnière",
           "Mois actuels", "Lieu actuel", "Lieu proposé", "Justification lieu", "Cycles actuels", "Cycles proposés",
           "Justification cycles", "À vérifier"])
st = collections.Counter(); thc = collections.Counter(); tyc = collections.Counter(); fac = collections.Counter(); pro = collections.Counter()
for r in sorted(R, key=lambda x: ids.index(x["id"])):
    i = r["id"]
    row = c.execute("select nom,lieu," + ",".join("coalesce(mois_" + x + ",0)" for x in M) + " from activite where id=?", (i,)).fetchone()
    cur = [k + 1 for k, v in enumerate(row[2:]) if v]
    new = expand(r["mois"])
    cy = ",".join(x[0] for x in c.execute("select cy.code from activite_cycle ac join cycle cy on cy.id=ac.cycle_id where ac.activite_id=?", (i,)))
    t = r["th"]
    if t.startswith("-:"):
        tn = "(sans thématique adaptée) " + t[2:]; pro[t[2:]] += 1; st["sans thématique adaptée"] += 1
    else:
        cs = t.split(",")
        tn = " ; ".join(x + " " + th[x] for x in cs)
        for x in cs:
            thc[x + " " + th[x]] += 1
    if sorted(new) != sorted(cur): st["mois différents de la base"] += 1
    if r["mois"]: st["mois restreints"] += 1
    if r["lieu"]: st["lieu corrigé ou rempli"] += 1
    if r["cyc"]: st["cycles proposés"] += 1
    if r["ver"]: st["à vérifier"] += 1
    tyc[r["ty"] + " " + ty[r["ty"]]] += 1; fac[r["fa"] + " " + fa[r["fa"]]] += 1
    mn = " ; ".join(x + " " + mi[x] for x in r["mi"].split(",")) if r["mi"] else ""
    ws.append([i, row[0], tn, r["thj"], r["ty"] + " " + ty[r["ty"]], (r["ty2"] + " " + ty[r["ty2"]]) if r["ty2"] else "", r["tyj"],
               r["fa"] + " " + fa[r["fa"]], r["faj"], mn, r["mij"], fmt(new), r["moisj"], fmt(cur) if cur else "aucun",
               row[1] or "(vide)", r["lieu"], r["lieuj"], cy or "(aucun)", r["cyc"], r["cycj"], r["ver"]])
W = [7, 36, 34, 50, 26, 22, 45, 24, 45, 26, 40, 14, 60, 14, 16, 16, 40, 12, 14, 45, 45]
for k, w in enumerate(W):
    ws.column_dimensions[get_column_letter(k + 1)].width = w
for cell in ws[1]:
    cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="2F5D50"); cell.alignment = Alignment(wrap_text=True, vertical="top")
for row in ws.iter_rows(min_row=2):
    for x in row:
        x.alignment = Alignment(wrap_text=True, vertical="top")
ws.freeze_panes = "C2"; ws.auto_filter.ref = ws.dimensions
s = wb.create_sheet("Bilan"); s.append(["Bilan du lot test v4 (100 activités, fiches lues en entier)"]); s.append([])
for k, v in st.items(): s.append([k, v])
for titre, cnt in (("Types principaux", sorted(tyc.items())), ("Familles", sorted(fac.items())),
                   ("Sans thématique adaptée", pro.most_common()), ("Thématiques les plus utilisées", thc.most_common(15))):
    s.append([]); s.append([titre])
    for k, v in cnt: s.append([k, v])
s.column_dimensions["A"].width = 60
wb.save(P + "../lot_test_100_v4.xlsx")
print(len(R), dict(st)); print(dict(pro)); print(thc.most_common(8)); print(sorted(tyc.items())); print(sorted(fac.items()))
