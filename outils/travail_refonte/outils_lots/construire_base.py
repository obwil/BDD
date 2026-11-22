"""Construit la base refondue SUR UNE COPIE : outils/travail_refonte/activites_refonte.db
(copie fraîche de activites.db à chaque lancement). N'écrit jamais dans activites.db.
Usage : python outils_lots/construire_base.py
"""
import openpyxl, sqlite3, re, glob, os, shutil, json, collections, sys

T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # travail_refonte
O = os.path.dirname(T)                                                     # outils
SRC = os.path.join(os.path.dirname(O), 'activites.db')
DST = os.path.join(T, 'activites_refonte.db')
MOIS = ['jan', 'fev', 'mar', 'avr', 'mai', 'jun', 'jul', 'aou', 'sep', 'oct', 'nov', 'dec']

shutil.copy(SRC, DST)
c = sqlite3.connect(DST)
c.execute('PRAGMA foreign_keys=ON')
ecarts = []
# Corrections d'oubli d'agent (la justification propose le cycle mais le champ est resté vide)
CYCLES_FORCES = {1008: 'C4'}

# ---------- 1. Référentiel ----------
wb = openpyxl.load_workbook(os.path.join(O, 'referentiel_refonte.xlsx'), read_only=True)
def lignes(nom, motif):
    return [r for r in wb[nom].iter_rows(values_only=True) if r[0] and re.fullmatch(motif, str(r[0]))]
them = lignes('Thématiques', r'T\d{3}')
types = lignes('Types', r'TY\d{2}')
fams = lignes('Familles', r'FA\d')
mils = lignes('Milieux', r'MI\d{2}')
print('référentiel :', len(them), 'thématiques,', len(types), 'types,', len(fams), 'familles,', len(mils), 'milieux')

# thématiques : on remplace tout l'arbre, id = numéro du code (T001 -> 1)
c.execute('DELETE FROM activite_thematique')
c.execute('DELETE FROM thematique')
for code, niveau, nom, parent, *_ in sorted(them, key=lambda r: int(r[0][1:])):
    c.execute('INSERT INTO thematique (id, nom, parent_id, niveau) VALUES (?,?,?,?)',
              (int(code[1:]), nom, int(parent[1:]) if parent else None, int(niveau)))

c.executescript('''
DROP TABLE IF EXISTS activite_milieu; DROP TABLE IF EXISTS milieu;
DROP TABLE IF EXISTS type_activite; DROP TABLE IF EXISTS famille;
CREATE TABLE type_activite (id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, nom TEXT NOT NULL, definition TEXT);
CREATE TABLE famille (id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, nom TEXT NOT NULL, definition TEXT);
CREATE TABLE milieu (id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, nom TEXT NOT NULL, definition TEXT);
CREATE TABLE activite_milieu (activite_id INTEGER NOT NULL REFERENCES activite(id) ON DELETE CASCADE,
                              milieu_id INTEGER NOT NULL REFERENCES milieu(id) ON DELETE CASCADE,
                              PRIMARY KEY (activite_id, milieu_id));
''')
for tab, L in (('type_activite', types), ('famille', fams), ('milieu', mils)):
    for r in L:
        c.execute(f'INSERT INTO {tab} (id, code, nom, definition) VALUES (?,?,?,?)', (int(re.sub(r"\D", "", r[0])), r[0], r[1], r[2]))
cols = [r[1] for r in c.execute('PRAGMA table_info(activite)')]
for col, ddl in (('type_principal_id', 'INTEGER REFERENCES type_activite(id)'),
                 ('type_secondaire_id', 'INTEGER REFERENCES type_activite(id)'),
                 ('famille_id', 'INTEGER REFERENCES famille(id)'),
                 ('a_verifier', 'TEXT')):
    if col not in cols: c.execute(f'ALTER TABLE activite ADD COLUMN {col} {ddl}')
c.execute('DELETE FROM activite_cycle')
c.execute('DELETE FROM activite_attendu')
cyc = {r[1]: r[0] for r in c.execute('SELECT id, code FROM cycle')}
attendus_ids = {r[0] for r in c.execute('SELECT id FROM attendu_scolaire')}
them_ids = {int(r[0][1:]) for r in them}
db_ids = {r[0]: r[1] for r in c.execute('SELECT id, lieu FROM activite')}

# ---------- 2. Classeurs ----------
fichiers = sorted(glob.glob(os.path.join(T, 'lots', 'lot_[0-9][0-9].xlsx'))) + [os.path.join(T, 'lot_test_100_v4.xlsx')]
vus = set(); stats = collections.Counter()
for f in fichiers:
    w = openpyxl.load_workbook(f, read_only=True); ws = w[w.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True)); h = list(rows[0])
    for r in rows[1:]:
        if not r[0]: continue
        d = dict(zip(h, r)); i = int(d['id'])
        if i in vus: ecarts.append(f'id {i} présent deux fois'); continue
        if i not in db_ids: ecarts.append(f'id {i} absent de la base ({os.path.basename(f)})'); continue
        vus.add(i)
        # thématiques
        etiq = []
        for t in str(d['Thématiques'] or '').split(';'):
            t = t.strip(); m = re.match(r'T(\d{3})\b', t)
            if m:
                if int(m[1]) not in them_ids: ecarts.append(f'{i}: thématique inconnue {t}')
                else: c.execute('INSERT OR IGNORE INTO activite_thematique (activite_id, thematique_id) VALUES (?,?)', (i, int(m[1])))
            elif t: etiq.append(t)
        # types / famille
        def code(v, motif):
            m = re.match(motif, str(v or '')); return int(re.sub(r'\D', '', m[0])) if m else None
        tp, ts, fa = code(d['Type principal'], r'TY\d{2}'), code(d['Type secondaire'], r'TY\d{2}'), code(d['Famille'], r'FA\d')
        if tp is None or fa is None: ecarts.append(f'{i}: type principal ou famille manquant')
        # lieu
        lieu = d['Lieu proposé'] or d['Lieu actuel']
        lieu = {'Extérieur/Intérieur': 'Intérieur/Extérieur'}.get(lieu, lieu)
        if lieu not in ('Intérieur', 'Extérieur', 'Intérieur/Extérieur'):
            ecarts.append(f'{i}: lieu invalide {lieu!r}'); lieu = db_ids[i]
        # milieux
        mi = re.findall(r'MI\d{2}', str(d['Milieux'] or ''))
        if lieu == 'Intérieur' and mi: ecarts.append(f'{i}: milieux {mi} mais lieu Intérieur'); mi = []
        if 'MI00' in mi and len(mi) > 1: ecarts.append(f'{i}: MI00 avec d\'autres milieux'); mi = ['MI00']
        if len(mi) > 3: ecarts.append(f'{i}: plus de 3 milieux')
        for m_ in mi: c.execute('INSERT OR IGNORE INTO activite_milieu VALUES (?,?)', (i, int(m_[2:])))
        # mois
        ms = str(d['Mois proposés'] or '')
        mset = set(range(1, 13)) if ('année' in ms or not ms.strip()) else {int(x) for x in re.findall(r'\d+', ms)}
        if not mset <= set(range(1, 13)): ecarts.append(f'{i}: mois invalides {ms}'); mset = set(range(1, 13))
        # à vérifier
        v = [x for x in (str(d['À vérifier'] or '').strip(),) if x]
        for e in etiq: v.append('Sans thématique adaptée : ' + re.sub(r'^\(sans thématique adaptée\)\s*', '', e).strip() or e)
        texte = '\n'.join(v) or None
        sets = ', '.join(f'mois_{m} = ?' for m in MOIS)
        c.execute(f'UPDATE activite SET lieu=?, type_principal_id=?, type_secondaire_id=?, famille_id=?, a_verifier=?, {sets} WHERE id=?',
                  [lieu, tp, ts, fa, texte] + [1 if k + 1 in mset else 0 for k in range(12)] + [i])
        # cycles
        d['Cycles finaux'] = CYCLES_FORCES.get(i, d['Cycles finaux'])
        for cy in sorted(set(re.findall(r'C\d', str(d['Cycles finaux'] or '')))):
            if cy not in cyc: ecarts.append(f'{i}: cycle inconnu {cy}')
            else: c.execute('INSERT OR IGNORE INTO activite_cycle VALUES (?,?)', (i, cyc[cy]))
        if not re.findall(r'C\d', str(d['Cycles finaux'] or '')): ecarts.append(f'{i}: aucun cycle')
        # attendus
        for a in re.findall(r'^\[(\d+)\]', str(d['Attendus après refonte'] or ''), re.M):
            if int(a) in attendus_ids: c.execute('INSERT OR IGNORE INTO activite_attendu VALUES (?,?)', (i, int(a)))
            else: ecarts.append(f'{i}: attendu inconnu {a}')
        stats['activités traitées'] += 1
manq = set(db_ids) - vus
if manq: ecarts.append(f'{len(manq)} activités de la base absentes des classeurs : {sorted(manq)[:10]}')
c.commit()

# ---------- 3. Rapport ----------
def q(s): return c.execute(s).fetchall()
rap = {
 'activités traitées': stats['activités traitées'], 'activités en base': len(db_ids),
 'activités avec thématique': q('select count(distinct activite_id) from activite_thematique')[0][0],
 'liens thématiques': q('select count(*) from activite_thematique')[0][0],
 'sans thématique (étiquette dans à vérifier)': q("select count(*) from activite where a_verifier like '%Sans thématique adaptée%'")[0][0],
 'activités avec « à vérifier »': q('select count(*) from activite where a_verifier is not null')[0][0],
 'types principaux': q('select t.code,count(*) from activite a join type_activite t on t.id=a.type_principal_id group by 1'),
 'familles': q('select f.code,count(*) from activite a join famille f on f.id=a.famille_id group by 1'),
 'activités avec milieu': q('select count(distinct activite_id) from activite_milieu')[0][0],
 'lieux': q('select lieu,count(*) from activite group by 1'),
 'activités à mois restreints': q('select count(*) from activite where mois_jan+mois_fev+mois_mar+mois_avr+mois_mai+mois_jun+mois_jul+mois_aou+mois_sep+mois_oct+mois_nov+mois_dec<12')[0][0],
 'cycles': q('select c.code,count(*) from activite_cycle ac join cycle c on c.id=ac.cycle_id group by 1'),
 'activités sans cycle': q('select count(*) from activite where id not in (select activite_id from activite_cycle)')[0][0],
 'liens attendus': q('select count(*) from activite_attendu')[0][0],
 'intégrité': q('pragma integrity_check')[0][0], 'clés étrangères': len(q('pragma foreign_key_check')),
 'écarts': len(ecarts)}
for k, v in rap.items(): print(k, ':', v)
json.dump({'rapport': rap, 'ecarts': ecarts}, open(os.path.join(T, 'rapport_construction.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
for e in ecarts[:40]: print(' -', e)
