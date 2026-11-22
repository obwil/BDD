"""Ajoute aux classeurs de lots : attendus actuels, attendus après refonte, cycles à compléter.
Lecture seule de la base (copie de travail). Les cycles finaux = « Cycles proposés » s'il y en a, sinon cycles actuels."""
import openpyxl, sqlite3, re, glob, shutil, os, collections, json
from openpyxl.styles import Alignment, PatternFill, Font
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
c = sqlite3.connect('file:' + R + '/activites_refonte.db?mode=ro', uri=True)
cyc = {r[0]: r[1] for r in c.execute('select id,code from cycle')}
att = collections.defaultdict(list)
for a, i, cy, lib in c.execute('select aa.activite_id,s.id,s.cycle_id,s.libelle from activite_attendu aa join attendu_scolaire s on s.id=aa.attendu_id order by s.cycle_id,s.id'):
    att[a].append((i, cyc[cy], lib))
files = sorted(glob.glob(R + '/lots/lot_[0-9][0-9].xlsx')) + [R + '/lot_test_100_v4.xlsx']
stats = collections.Counter(); a_completer = {}
info = {i: (cyc[cy], lib) for i, cy, lib in c.execute('select id,cycle_id,libelle from attendu_scolaire')}
choix = {}
for g in sorted(glob.glob(R + '/lots/attendus_choix/res_*.json')):
    for d in json.load(open(g, encoding='utf8')):
        for cy, ids in d['cycles'].items():
            for x in ids:
                assert info[x][0] == cy, (d['id'], cy, x)
            choix.setdefault(d['id'], {})[cy] = ids
for f in files:
    bak = R + '/lots/_avant_attendus/' + os.path.basename(f)
    if not os.path.exists(bak): shutil.copy(f, bak)
    wb = openpyxl.load_workbook(f); ws = wb[wb.sheetnames[0]]
    h = [x.value for x in ws[1]]
    for n in ('Attendus actuels', 'Attendus après refonte', 'Cycles à compléter', 'Cycles finaux'):
        if n in h: ws.delete_cols(h.index(n) + 1); h = [x.value for x in ws[1]]
    ia, ib = h.index('Cycles actuels'), h.index('Cycles proposés')
    col = len(h) + 1
    for k, n in enumerate(('Cycles finaux', 'Attendus actuels', 'Attendus après refonte', 'Cycles à compléter')):
        cell = ws.cell(1, col + k, n); cell.font = Font(bold=True); cell.fill = PatternFill('solid', fgColor='DDEBF7')
        ws.column_dimensions[openpyxl.utils.get_column_letter(col + k)].width = 18 if k in (0, 3) else 70
    for row in range(2, ws.max_row + 1):
        v = ws.cell(row, 1).value
        if not v: continue
        i = int(v)
        old = set(re.findall(r'C\d', str(ws.cell(row, ia + 1).value or '')))
        new = set(re.findall(r'C\d', str(ws.cell(row, ib + 1).value or ''))) or old
        have = {x[1] for x in att[i]}
        if have: old = have
        final = sorted(new)
        keep = [x for x in att[i] if x[1] in new]
        missing = sorted(new - old)
        keep = keep + [(x, cy, info[x][1]) for cy in sorted(choix.get(i, {})) if cy in new for x in choix[i][cy]]
        stats['attendus ajoutés'] += sum(len(v) for v in choix.get(i, {}).values())
        stats['activités'] += 1
        stats['retrait'] += bool(old - new); stats['ajout'] += bool(missing)
        stats['sans attendu'] += not att[i]
        stats['attendus supprimés'] += len(att[i]) - len(keep)
        if missing: a_completer[i] = missing
        fmt = lambda L: '\n'.join(f'[{a}] {b} – {t}' for a, b, t in L)
        for k, val in enumerate((', '.join(final), fmt(att[i]), fmt(keep), ', '.join(m for m in missing if m not in choix.get(i, {})))):
            cl = ws.cell(row, col + k, val); cl.alignment = Alignment(wrap_text=True, vertical='top')
        if any(m not in choix.get(i, {}) for m in missing): ws.cell(row, col + 3).fill = PatternFill('solid', fgColor='FFF2CC')
    wb.save(f)
json.dump(a_completer, open(R + '/lots/attendus_a_completer.json', 'w', encoding='utf8'), ensure_ascii=False)
print(dict(stats), 'à compléter:', len(a_completer), collections.Counter(x for v in a_completer.values() for x in v))
