# =============================================================================
# main.py
# =============================================================================
# Backend FastAPI pour la bibliothèque d'activités pédagogiques nature.
#
# Lancer avec : uvicorn main:app --reload
# Interface disponible sur : http://localhost:8000
# Doc API automatique : http://localhost:8000/docs
# =============================================================================

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from chemins import localiser
from typing import Optional

from fastapi import FastAPI, Query, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

# BDD_ACTIVITES_DB : permet de tester l'outil sur une copie de la base (jamais utilisé en production)
DB_PATH = Path(os.environ.get("BDD_ACTIVITES_DB") or Path(__file__).parent / "activites.db")

app = FastAPI(title="Bibliothèque d'activités nature", version="1.0")

# Servir les fichiers statiques du frontend
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Planification des séjours (lien Excel, créneaux, document Word)
import sejours
app.include_router(sejours.router)

# Avancement du travail (tâches par catégorie)
import taches
app.include_router(taches.router)

# Calendrier des rendez-vous de la nature (affiché près du filtre « Mois »)
import calendrier
app.include_router(calendrier.router)

# ============================================================================
# UTILITAIRES
# ============================================================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def rows_to_list(rows):
    return [dict(r) for r in rows]


def ensure_vues():
    """Journal des consultations de fiches (une ligne par ouverture)."""
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS activite_vue (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            activite_id INTEGER NOT NULL REFERENCES activite(id) ON DELETE CASCADE,
            date_vue    TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_vue_activite ON activite_vue(activite_id, date_vue)")
    conn.commit()
    conn.close()


ensure_vues()

# ============================================================================
# PAGE PRINCIPALE
# ============================================================================

@app.get("/", response_class=HTMLResponse)
def index():
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return HTMLResponse("<h1>Frontend non trouvé — placez index.html dans /static</h1>")

# ============================================================================
# ACTIVITÉS
# ============================================================================

MOIS = ["jan","fev","mar","avr","mai","jun","jul","aou","sep","oct","nov","dec"]


def duree_periode(activite, mois=None):
    """Nombre de mois de la période (plage continue, circulaire) contenant `mois`.
    Sans mois : nombre total de mois actifs. Aucun mois actif : 99 (rejeté en fin de liste)."""
    actifs = [bool(activite[f"mois_{m}"]) for m in MOIS]
    if not any(actifs):
        return 99
    if mois not in MOIS or all(actifs):
        return sum(actifs)
    i = MOIS.index(mois)
    if not actifs[i]:
        return 99
    n = 1
    while n < 12 and actifs[(i - n) % 12]:
        n += 1
    j = 1
    while n < 12 and actifs[(i + j) % 12]:
        n += 1
        j += 1
    return n

@app.get("/api/activites")
def liste_activites(
    q: Optional[str] = Query(None, description="Recherche texte"),
    search_mode: Optional[str] = Query("titre_desc", description="titre / titre_desc / objectif"),
    lieu: Optional[str] = Query(None),
    mois: Optional[str] = Query(None),
    meteo: Optional[str] = Query(None),
    # --- Thématiques : multi-sélection + opérateur ---
    thematique_ids: Optional[str] = Query(None, description="CSV d'IDs de thématiques"),
    thematique_op: Optional[str] = Query("or", description="'or' ou 'and'"),
    # --- Objectifs : multi-sélection + opérateur ---
    objectif_ids: Optional[str] = Query(None, description="CSV d'IDs d'objectifs"),
    objectif_op: Optional[str] = Query("or", description="'or' ou 'and'"),
    # --- Exclusions thématiques/objectifs ---
    exclude_thematique_ids: Optional[str] = Query(None, description="CSV d'IDs à exclure"),
    exclude_objectif_ids: Optional[str] = Query(None, description="CSV d'IDs à exclure"),
    pedagogie_id: Optional[int] = Query(None),
    theorie_id: Optional[int] = Query(None),
    cycle_ids: Optional[str] = Query(None),
    # --- Attendus : multi-sélection + opérateur ---
    attendu_ids: Optional[str] = Query(None),
    attendu_op: Optional[str] = Query("or", description="'or' ou 'and'"),
    # --- Tags : multi-sélection + opérateur + exclusion ---
    tag_ids: Optional[str] = Query(None),
    tag_op: Optional[str] = Query("or", description="'or' ou 'and'"),
    anime: Optional[str] = Query(None),
    # --- Refonte du filtrage : type, famille, milieu, à vérifier ---
    type_ids: Optional[str] = Query(None, description="CSV d'IDs de types (principal ou secondaire)"),
    famille_ids: Optional[str] = Query(None),
    milieu_ids: Optional[str] = Query(None),
    exclude_type_ids: Optional[str] = Query(None),
    exclude_famille_ids: Optional[str] = Query(None),
    exclude_milieu_ids: Optional[str] = Query(None),
    a_verifier: Optional[str] = Query(None, description="'1' = seulement les activités avec un bloc « à vérifier »"),
    # --- Paramètres d'exclusion ---
    exclude_lieu: Optional[str] = Query(None),
    exclude_meteo: Optional[str] = Query(None),
    exclude_mois: Optional[str] = Query(None),
    exclude_cycle_ids: Optional[str] = Query(None),
    exclude_attendu_ids: Optional[str] = Query(None),
    exclude_tag_ids: Optional[str] = Query(None),
    # --- Tri ---
    sort: Optional[str] = Query("nom", description="nom | nb_attendus | nb_thematiques | id"),
    sort_dir: Optional[str] = Query("asc", description="asc | desc"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
):
    """Recherche et filtrage des activités avec support multi-sélection, ET/OU, exclusions."""
    conn = get_db()

    conditions = []
    params = []

    # Recherche texte
    if q:
        if search_mode == "titre":
            conditions.append("a.nom LIKE ?")
            params += [f"%{q}%"]
        elif search_mode == "objectif":
            conditions.append("a.objectif_texte LIKE ?")
            params += [f"%{q}%"]
        else:
            conditions.append("(a.nom LIKE ? OR a.description LIKE ?)")
            params += [f"%{q}%", f"%{q}%"]

    # Lieu
    if lieu:
        conditions.append("a.lieu = ?")
        params.append(lieu)

    # Météo
    if meteo:
        col = f"meteo_{meteo}"
        conditions.append(f"a.{col} = 1")

    # Mois
    if mois:
        col = f"mois_{mois}"
        conditions.append(f"a.{col} = 1")

    # Animé
    if anime is not None and anime != '':
        conditions.append("a.anime = ?")
        params.append(int(anime))

    # À vérifier
    if a_verifier == '1':
        conditions.append("a.a_verifier IS NOT NULL AND TRIM(a.a_verifier) != ''")

    # Types d'activité (principal ou secondaire), familles, milieux
    def _ids(csv):
        return [int(x) for x in (csv or '').split(',') if x.strip().isdigit()]
    ids = _ids(type_ids)
    if ids:
        ph = ','.join('?' * len(ids))
        conditions.append(f"(a.type_principal_id IN ({ph}) OR a.type_secondaire_id IN ({ph}))")
        params += ids + ids
    ids = _ids(famille_ids)
    if ids:
        conditions.append(f"a.famille_id IN ({','.join('?' * len(ids))})")
        params += ids
    ids = _ids(milieu_ids)
    if ids:
        conditions.append(f"a.id IN (SELECT activite_id FROM activite_milieu WHERE milieu_id IN ({','.join('?' * len(ids))}))")
        params += ids

    # ---- THÉMATIQUES (multi-sélection + ET/OU) ----

    def thematique_subquery(tid):
        return """
            a.id IN (
                SELECT at2.activite_id FROM activite_thematique at2
                WHERE at2.thematique_id IN (
                    WITH RECURSIVE sous_themes(id) AS (
                        SELECT id FROM thematique WHERE id = ?
                        UNION ALL
                        SELECT t.id FROM thematique t
                        INNER JOIN sous_themes st ON t.parent_id = st.id
                    )
                    SELECT id FROM sous_themes
                )
            )
        """

    if thematique_ids:
        ids = [int(x) for x in thematique_ids.split(',') if x.strip().isdigit()]
        if ids:
            if thematique_op == "and":
                for tid in ids:
                    conditions.append(thematique_subquery(tid))
                    params.append(tid)
            else:
                sub_parts = [thematique_subquery(tid) for tid in ids]
                params += ids
                conditions.append("(" + " OR ".join(sub_parts) + ")")

    # Exclusion thématiques
    if exclude_thematique_ids:
        ids = [int(x) for x in exclude_thematique_ids.split(',') if x.strip().isdigit()]
        for tid in ids:
            conditions.append("""
                a.id NOT IN (
                    SELECT at2.activite_id FROM activite_thematique at2
                    WHERE at2.thematique_id IN (
                        WITH RECURSIVE sous_themes(id) AS (
                            SELECT id FROM thematique WHERE id = ?
                            UNION ALL
                            SELECT t.id FROM thematique t
                            INNER JOIN sous_themes st ON t.parent_id = st.id
                        )
                        SELECT id FROM sous_themes
                    )
                )
            """)
            params.append(tid)

    # ---- OBJECTIFS (multi-sélection + ET/OU) ----

    def objectif_subquery(oid):
        return """
            a.id IN (
                SELECT ao.activite_id FROM activite_objectif ao
                WHERE ao.objectif_id IN (
                    WITH RECURSIVE sous_obj(id) AS (
                        SELECT id FROM objectif WHERE id = ?
                        UNION ALL
                        SELECT o.id FROM objectif o
                        INNER JOIN sous_obj so ON o.parent_id = so.id
                    )
                    SELECT id FROM sous_obj
                )
            )
        """

    if objectif_ids:
        ids = [int(x) for x in objectif_ids.split(',') if x.strip().isdigit()]
        if ids:
            if objectif_op == "and":
                for oid in ids:
                    conditions.append(objectif_subquery(oid))
                    params.append(oid)
            else:
                sub_parts = [objectif_subquery(oid) for oid in ids]
                params += ids
                conditions.append("(" + " OR ".join(sub_parts) + ")")

    # Exclusion objectifs
    if exclude_objectif_ids:
        ids = [int(x) for x in exclude_objectif_ids.split(',') if x.strip().isdigit()]
        for oid in ids:
            conditions.append("""
                a.id NOT IN (
                    SELECT ao.activite_id FROM activite_objectif ao
                    WHERE ao.objectif_id IN (
                        WITH RECURSIVE sous_obj(id) AS (
                            SELECT id FROM objectif WHERE id = ?
                            UNION ALL
                            SELECT o.id FROM objectif o
                            INNER JOIN sous_obj so ON o.parent_id = so.id
                        )
                        SELECT id FROM sous_obj
                    )
                )
            """)
            params.append(oid)

    # Pédagogie
    if pedagogie_id:
        conditions.append("a.id IN (SELECT activite_id FROM activite_pedagogie WHERE pedagogie_id = ?)")
        params.append(pedagogie_id)

    # Théorie
    if theorie_id:
        conditions.append("a.id IN (SELECT activite_id FROM activite_theorie WHERE theorie_id = ?)")
        params.append(theorie_id)

    # ---- ATTENDUS (ET/OU) ----
    if attendu_ids:
        ids = [int(x) for x in attendu_ids.split(',') if x.strip().isdigit()]
        if ids:
            if attendu_op == "and":
                for aid in ids:
                    conditions.append("a.id IN (SELECT activite_id FROM activite_attendu WHERE attendu_id = ?)")
                    params.append(aid)
            else:
                placeholders = ','.join('?' * len(ids))
                conditions.append(f"a.id IN (SELECT activite_id FROM activite_attendu WHERE attendu_id IN ({placeholders}))")
                params += ids

    # ---- TAGS (ET/OU) ----
    if tag_ids:
        ids = [int(x) for x in tag_ids.split(',') if x.strip().isdigit()]
        if ids:
            if tag_op == "and":
                for tid in ids:
                    conditions.append("a.id IN (SELECT activite_id FROM activite_tag WHERE tag_id = ?)")
                    params.append(tid)
            else:
                placeholders = ','.join('?' * len(ids))
                conditions.append(f"a.id IN (SELECT activite_id FROM activite_tag WHERE tag_id IN ({placeholders}))")
                params += ids

    # Cycles (seulement si pas d'attendu)
    if cycle_ids and not attendu_ids:
        ids = [int(x) for x in cycle_ids.split(',') if x.strip().isdigit()]
        if ids:
            placeholders = ','.join('?' * len(ids))
            conditions.append(f"a.id IN (SELECT activite_id FROM activite_cycle WHERE cycle_id IN ({placeholders}))")
            params += ids

    # ---- EXCLUSIONS ----

    if exclude_lieu:
        conditions.append("(a.lieu IS NULL OR a.lieu != ?)")
        params.append(exclude_lieu)

    if exclude_meteo:
        col = f"meteo_{exclude_meteo}"
        conditions.append(f"(a.{col} IS NULL OR a.{col} = 0)")

    if exclude_mois:
        col = f"mois_{exclude_mois}"
        conditions.append(f"(a.{col} IS NULL OR a.{col} = 0)")

    if exclude_attendu_ids:
        ids = [int(x) for x in exclude_attendu_ids.split(',') if x.strip().isdigit()]
        if ids:
            placeholders = ','.join('?' * len(ids))
            conditions.append(f"a.id NOT IN (SELECT activite_id FROM activite_attendu WHERE attendu_id IN ({placeholders}))")
            params += ids

    if exclude_tag_ids:
        ids = [int(x) for x in exclude_tag_ids.split(',') if x.strip().isdigit()]
        if ids:
            placeholders = ','.join('?' * len(ids))
            conditions.append(f"a.id NOT IN (SELECT activite_id FROM activite_tag WHERE tag_id IN ({placeholders}))")
            params += ids

    if exclude_cycle_ids:
        ids = [int(x) for x in exclude_cycle_ids.split(',') if x.strip().isdigit()]
        if ids:
            placeholders = ','.join('?' * len(ids))
            conditions.append(f"a.id NOT IN (SELECT activite_id FROM activite_cycle WHERE cycle_id IN ({placeholders}))")
            params += ids

    ids = _ids(exclude_type_ids)
    if ids:
        ph = ','.join('?' * len(ids))
        conditions.append(f"(a.type_principal_id IS NULL OR a.type_principal_id NOT IN ({ph})) AND (a.type_secondaire_id IS NULL OR a.type_secondaire_id NOT IN ({ph}))")
        params += ids + ids
    ids = _ids(exclude_famille_ids)
    if ids:
        conditions.append(f"(a.famille_id IS NULL OR a.famille_id NOT IN ({','.join('?' * len(ids))}))")
        params += ids
    ids = _ids(exclude_milieu_ids)
    if ids:
        conditions.append(f"a.id NOT IN (SELECT activite_id FROM activite_milieu WHERE milieu_id IN ({','.join('?' * len(ids))}))")
        params += ids

    where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    # ---- TRI ----
    dir_sql = "DESC" if sort_dir == "desc" else "ASC"
    if sort == "nb_attendus":
        order_clause = f"""ORDER BY (
            SELECT COUNT(*) FROM activite_attendu aa WHERE aa.activite_id = a.id
        ) {dir_sql}, a.nom"""
    elif sort == "nb_thematiques":
        order_clause = f"""ORDER BY (
            SELECT COUNT(*) FROM activite_thematique at2 WHERE at2.activite_id = a.id
        ) {dir_sql}, a.nom"""
    elif sort == "id":
        order_clause = f"ORDER BY a.id {dir_sql}"
    elif sort == "saison":
        # Tri fait en Python (voir duree_periode), après la requête
        order_clause = "ORDER BY a.nom"
    else:
        order_clause = f"ORDER BY a.nom {dir_sql}"

    # Compter le total
    total = conn.execute(
        f"SELECT COUNT(*) FROM activite a {where_clause}", params
    ).fetchone()[0]

    # Compteurs C1/C2/C3
    cycle_rows = conn.execute("SELECT id, code FROM cycle ORDER BY id").fetchall()
    cycle_counts = {}
    for cr in cycle_rows:
        cnt = conn.execute(
            f"""SELECT COUNT(DISTINCT a.id) FROM activite a
                INNER JOIN activite_cycle ac ON a.id = ac.activite_id
                {where_clause} AND ac.cycle_id = ?""",
            params + [cr["id"]]
        ).fetchone()[0]
        cycle_counts[cr["code"]] = cnt

    # Récupérer les résultats
    select_sql = f"""
        SELECT a.id, a.nom, a.lieu, a.a_verifier,
               a.meteo_nuage, a.meteo_soleil, a.meteo_pluie, a.meteo_vent, a.meteo_nuit,
               a.mois_jan, a.mois_fev, a.mois_mar, a.mois_avr,
               a.mois_mai, a.mois_jun, a.mois_jul, a.mois_aou,
               a.mois_sep, a.mois_oct, a.mois_nov, a.mois_dec,
               a.description, a.objectif_texte,
               a.chemin_dossier, a.anime
        FROM activite a
        {where_clause}
        {order_clause}
        """
    if sort == "saison":
        # Période la plus courte contenant le mois sélectionné d'abord
        rows = conn.execute(select_sql, params).fetchall()
        rows = sorted(rows, key=lambda r: duree_periode(r, mois), reverse=(sort_dir == "desc"))
        rows = rows[offset:offset + limit]
    else:
        rows = conn.execute(select_sql + " LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()

    conn.close()
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "cycle_counts": cycle_counts,
        "results": rows_to_list(rows)
    }


def _row_ou_none(r):
    return dict(r) if r else None


@app.get("/api/referentiels")
def referentiels():
    """Listes fermées de la refonte : types d'activité, familles, milieux."""
    conn = get_db()
    res = {
        "types": rows_to_list(conn.execute("SELECT id, code, nom, definition FROM type_activite ORDER BY id").fetchall()),
        "familles": rows_to_list(conn.execute("SELECT id, code, nom, definition FROM famille ORDER BY id").fetchall()),
        "milieux": rows_to_list(conn.execute("SELECT id, code, nom, definition FROM milieu ORDER BY id").fetchall()),
    }
    conn.close()
    return res


@app.get("/api/activites/{activite_id}")
def detail_activite(activite_id: int):
    """Détail complet d'une activité avec toutes ses relations."""
    conn = get_db()

    activite = conn.execute("SELECT * FROM activite WHERE id = ?", (activite_id,)).fetchone()
    if not activite:
        raise HTTPException(status_code=404, detail="Activité introuvable")

    result = dict(activite)

    result["type_principal"] = _row_ou_none(conn.execute("SELECT id, code, nom FROM type_activite WHERE id = ?", (result.get("type_principal_id"),)).fetchone())
    result["type_secondaire"] = _row_ou_none(conn.execute("SELECT id, code, nom FROM type_activite WHERE id = ?", (result.get("type_secondaire_id"),)).fetchone())
    result["famille"] = _row_ou_none(conn.execute("SELECT id, code, nom FROM famille WHERE id = ?", (result.get("famille_id"),)).fetchone())
    result["milieux"] = rows_to_list(conn.execute("""
        SELECT m.id, m.code, m.nom FROM milieu m
        INNER JOIN activite_milieu am ON m.id = am.milieu_id
        WHERE am.activite_id = ? ORDER BY m.id
    """, (activite_id,)).fetchall())
    result["cycles"] = rows_to_list(conn.execute("""
        SELECT c.id, c.code, c.nom FROM cycle c
        INNER JOIN activite_cycle ac ON c.id = ac.cycle_id
        WHERE ac.activite_id = ? ORDER BY c.id
    """, (activite_id,)).fetchall())

    result["thematiques"] = rows_to_list(conn.execute("""
        SELECT t.id, t.nom, t.niveau FROM thematique t
        INNER JOIN activite_thematique at2 ON t.id = at2.thematique_id
        WHERE at2.activite_id = ?
    """, (activite_id,)).fetchall())

    result["objectifs"] = rows_to_list(conn.execute("""
        SELECT o.id, o.nom, o.niveau FROM objectif o
        INNER JOIN activite_objectif ao ON o.id = ao.objectif_id
        WHERE ao.activite_id = ?
    """, (activite_id,)).fetchall())

    result["pedagogies"] = rows_to_list(conn.execute("""
        SELECT p.id, p.nom FROM pedagogie p
        INNER JOIN activite_pedagogie ap ON p.id = ap.pedagogie_id
        WHERE ap.activite_id = ?
    """, (activite_id,)).fetchall())

    result["theories"] = rows_to_list(conn.execute("""
        SELECT t.id, t.nom FROM theorie_apprentissage t
        INNER JOIN activite_theorie at2 ON t.id = at2.theorie_id
        WHERE at2.activite_id = ?
    """, (activite_id,)).fetchall())

    result["attendus"] = rows_to_list(conn.execute("""
        SELECT ats.id, ats.libelle, ats.domaine, ats.sous_domaine, ats.type,
               c.nom as cycle, c.code as cycle_code
        FROM attendu_scolaire ats
        INNER JOIN activite_attendu aa ON ats.id = aa.attendu_id
        INNER JOIN cycle c ON ats.cycle_id = c.id
        WHERE aa.activite_id = ?
        ORDER BY ats.type, ats.cycle_id, ats.domaine
    """, (activite_id,)).fetchall())

    result["tags"] = rows_to_list(conn.execute("""
        SELECT t.id, t.nom FROM tag t
        INNER JOIN activite_tag at2 ON t.id = at2.tag_id
        WHERE at2.activite_id = ?
        ORDER BY t.nom
    """, (activite_id,)).fetchall())

    result["competences"] = rows_to_list(conn.execute("""
        SELECT c.id, c.nom, c.categorie FROM competence c
        INNER JOIN activite_competence ac ON c.id = ac.competence_id
        WHERE ac.activite_id = ?
    """, (activite_id,)).fetchall())

    result["relations"] = rows_to_list(conn.execute("""
        SELECT a.id, a.nom, r.type_relation FROM activite a
        INNER JOIN relation_activite r ON a.id = r.activite_cible_id
        WHERE r.activite_source_id = ?
        UNION
        SELECT a.id, a.nom, r.type_relation FROM activite a
        INNER JOIN relation_activite r ON a.id = r.activite_source_id
        WHERE r.activite_cible_id = ? AND r.type_relation = 'complementaire'
    """, (activite_id, activite_id)).fetchall())

    conn.close()
    return result


@app.post("/api/activites/{activite_id}/vue")
def enregistrer_vue(activite_id: int):
    """Compte une consultation de fiche (ignorée si la même fiche a été ouverte il y a moins de 10 min)."""
    conn = get_db()
    try:
        if not conn.execute("SELECT 1 FROM activite WHERE id=?", (activite_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Activité introuvable")
        recent = conn.execute("""SELECT 1 FROM activite_vue WHERE activite_id=?
                                 AND date_vue > datetime('now','localtime','-10 minutes')""",
                              (activite_id,)).fetchone()
        if not recent:
            conn.execute("INSERT INTO activite_vue (activite_id) VALUES (?)", (activite_id,))
            conn.commit()
        return {"ok": True, "compte": not recent}
    finally:
        conn.close()


@app.put("/api/activites/{activite_id}")
def modifier_activite(activite_id: int, data: dict):
    """Met a jour les champs d'une activite."""
    conn = get_db()
    try:
        champs = ["nom", "description", "objectif_texte", "lieu", "anime", "a_verifier",
                  "type_principal_id", "type_secondaire_id", "famille_id",
                  "meteo_soleil", "meteo_pluie", "meteo_vent", "meteo_nuage", "meteo_nuit",
                  "mois_jan","mois_fev","mois_mar","mois_avr","mois_mai","mois_jun",
                  "mois_jul","mois_aou","mois_sep","mois_oct","mois_nov","mois_dec"]
        updates = {k: data[k] for k in champs if k in data}
        if "a_verifier" in updates and not (updates["a_verifier"] or "").strip():
            updates["a_verifier"] = None
        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(
                f"UPDATE activite SET {set_clause} WHERE id = ?",
                list(updates.values()) + [activite_id]
            )

        if "tag_ids" in data:
            conn.execute("DELETE FROM activite_tag WHERE activite_id = ?", (activite_id,))
            for tid in data["tag_ids"]:
                conn.execute("INSERT OR IGNORE INTO activite_tag (activite_id, tag_id) VALUES (?,?)", (activite_id, tid))

        if "thematique_ids" in data:
            conn.execute("DELETE FROM activite_thematique WHERE activite_id = ?", (activite_id,))
            for tid in data["thematique_ids"]:
                conn.execute("INSERT OR IGNORE INTO activite_thematique (activite_id, thematique_id) VALUES (?,?)", (activite_id, tid))

        if "objectif_ids" in data:
            conn.execute("DELETE FROM activite_objectif WHERE activite_id = ?", (activite_id,))
            for oid in data["objectif_ids"]:
                conn.execute("INSERT OR IGNORE INTO activite_objectif (activite_id, objectif_id) VALUES (?,?)", (activite_id, oid))

        if "milieu_ids" in data:
            conn.execute("DELETE FROM activite_milieu WHERE activite_id = ?", (activite_id,))
            for mid in data["milieu_ids"]:
                conn.execute("INSERT OR IGNORE INTO activite_milieu (activite_id, milieu_id) VALUES (?,?)", (activite_id, mid))

        # Les cycles sont saisis directement (un cycle peut exister sans attendu) :
        # changer les attendus ne les recalcule plus.
        if "cycle_ids" in data:
            conn.execute("DELETE FROM activite_cycle WHERE activite_id = ?", (activite_id,))
            for cid in data["cycle_ids"]:
                conn.execute("INSERT OR IGNORE INTO activite_cycle (activite_id, cycle_id) VALUES (?,?)", (activite_id, cid))

        if "attendu_ids" in data:
            conn.execute("DELETE FROM activite_attendu WHERE activite_id = ?", (activite_id,))
            for aid in data["attendu_ids"]:
                conn.execute("INSERT OR IGNORE INTO activite_attendu (activite_id, attendu_id) VALUES (?,?)", (activite_id, aid))

        conn.commit()
        return {"ok": True}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@app.get("/api/activites/{activite_id}/ouvrir-dossier")
def ouvrir_dossier(activite_id: int):
    """Ouvre le dossier de l'activité dans l'explorateur Windows."""
    conn = get_db()
    row = conn.execute("SELECT chemin_dossier FROM activite WHERE id = ?", (activite_id,)).fetchone()
    conn.close()

    if not row or not row["chemin_dossier"]:
        raise HTTPException(status_code=404, detail="Chemin introuvable")

    chemin = localiser(row["chemin_dossier"])
    path = Path(chemin)

    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Dossier introuvable : {chemin}")

    subprocess.Popen(f'explorer "{path}"')
    return {"status": "ok", "chemin": chemin}

@app.delete("/api/activites/{activite_id}")
def supprimer_activite(activite_id: int):
    """Déplace le dossier de l'activité dans _CORBEILLE et supprime toutes les données associées."""
    conn = get_db()
    row = conn.execute("SELECT nom, chemin_dossier FROM activite WHERE id = ?", (activite_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Activité introuvable")

    chemin = row["chemin_dossier"]
    if chemin:
        chemin = localiser(chemin)
        path = Path(chemin)
        if path.exists():
            corbeille = path.parent / "_CORBEILLE"  # Activités v2\_CORBEILLE
            corbeille.mkdir(exist_ok=True)
            dest = corbeille / path.name
            # Eviter les conflits de nom
            if dest.exists():
                import time
                dest = corbeille / (path.name + "_" + str(int(time.time())))
            path.rename(dest)

    try:
        conn.execute("DELETE FROM activite_thematique WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_objectif WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_pedagogie WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_theorie WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_attendu WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_cycle WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_cycle_analysee WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_tag WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM activite_competence WHERE activite_id = ?", (activite_id,))
        conn.execute("DELETE FROM relation_activite WHERE activite_source_id = ? OR activite_cible_id = ?", (activite_id, activite_id))
        conn.execute("DELETE FROM activite WHERE id = ?", (activite_id,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=500, detail=str(e))

    conn.close()
    return {"ok": True}

# ============================================================================
# RÉFÉRENTIELS
# ============================================================================

@app.get("/api/thematiques")
def liste_thematiques(parent_id: Optional[int] = Query(None)):
    conn = get_db()
    if parent_id is None:
        rows = conn.execute(
            "SELECT id, nom, niveau FROM thematique WHERE parent_id IS NULL ORDER BY nom"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, nom, niveau FROM thematique WHERE parent_id = ? ORDER BY nom",
            (parent_id,)
        ).fetchall()
    conn.close()
    return rows_to_list(rows)


@app.get("/api/objectifs")
def liste_objectifs(parent_id: Optional[int] = Query(None)):
    conn = get_db()
    if parent_id is None:
        rows = conn.execute(
            "SELECT id, nom, niveau FROM objectif WHERE parent_id IS NULL ORDER BY nom"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, nom, niveau FROM objectif WHERE parent_id = ? ORDER BY nom",
            (parent_id,)
        ).fetchall()
    conn.close()
    return rows_to_list(rows)


@app.get("/api/thematiques/arbre")
def arbre_thematiques():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, nom, niveau, parent_id FROM thematique ORDER BY niveau, nom"
    ).fetchall()
    conn.close()
    return _construire_arbre(rows_to_list(rows))


@app.get("/api/objectifs/arbre")
def arbre_objectifs():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, nom, niveau, parent_id FROM objectif ORDER BY niveau, nom"
    ).fetchall()
    conn.close()
    return _construire_arbre(rows_to_list(rows))


def _construire_arbre(nodes):
    index = {n["id"]: {**n, "children": []} for n in nodes}
    roots = []
    for n in nodes:
        if n["parent_id"] is None:
            roots.append(index[n["id"]])
        elif n["parent_id"] in index:
            index[n["parent_id"]]["children"].append(index[n["id"]])
    return roots


@app.get("/api/pedagogies")
def liste_pedagogies():
    conn = get_db()
    rows = conn.execute("SELECT id, nom, resume FROM pedagogie ORDER BY nom").fetchall()
    conn.close()
    return rows_to_list(rows)


@app.get("/api/theories")
def liste_theories():
    conn = get_db()
    rows = conn.execute("SELECT id, nom, resume FROM theorie_apprentissage ORDER BY nom").fetchall()
    conn.close()
    return rows_to_list(rows)


@app.get("/api/cycles")
def liste_cycles():
    conn = get_db()
    rows = conn.execute("SELECT id, nom, code, ages FROM cycle ORDER BY id").fetchall()
    conn.close()
    return rows_to_list(rows)


@app.get("/api/cycles/{cycle_id}/attendus")
def attendus_par_cycle(cycle_id: int, domaine: Optional[str] = Query(None)):
    conn = get_db()
    if domaine:
        rows = conn.execute(
            "SELECT ats.id, ats.domaine, ats.sous_domaine, ats.libelle, ats.type, c.code as cycle_code, c.id as cycle_id FROM attendu_scolaire ats JOIN cycle c ON c.id=ats.cycle_id WHERE ats.cycle_id = ? AND ats.domaine = ? ORDER BY ats.domaine, ats.libelle",
            (cycle_id, domaine)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT ats.id, ats.domaine, ats.sous_domaine, ats.libelle, ats.type, c.code as cycle_code, c.id as cycle_id FROM attendu_scolaire ats JOIN cycle c ON c.id=ats.cycle_id WHERE ats.cycle_id = ? ORDER BY ats.domaine, ats.libelle",
            (cycle_id,)
        ).fetchall()
    conn.close()
    return rows_to_list(rows)


@app.get("/api/competences")
def liste_competences():
    conn = get_db()
    rows = conn.execute("SELECT id, nom, categorie FROM competence ORDER BY categorie, nom").fetchall()
    conn.close()
    return rows_to_list(rows)


@app.get("/api/tags")
def liste_tags(q: Optional[str] = Query(None)):
    conn = get_db()
    if q:
        rows = conn.execute(
            "SELECT id, nom FROM tag WHERE nom LIKE ? ORDER BY nom", (f"%{q}%",)
        ).fetchall()
    else:
        rows = conn.execute("SELECT id, nom FROM tag ORDER BY nom").fetchall()
    conn.close()
    return rows_to_list(rows)

# ============================================================================
# TAGS (CRUD)
# ============================================================================

@app.post("/api/tags")
def creer_tag(data: dict):
    nom = data.get("nom", "").strip()
    if not nom:
        raise HTTPException(status_code=400, detail="Nom requis")
    conn = get_db()
    try:
        cur = conn.execute("INSERT INTO tag (nom) VALUES (?)", (nom,))
        conn.commit()
        tag_id = cur.lastrowid
        conn.close()
        return {"id": tag_id, "nom": nom}
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/tags/{tag_id}")
def modifier_tag(tag_id: int, data: dict):
    nom = data.get("nom", "").strip()
    if not nom:
        raise HTTPException(status_code=400, detail="Nom requis")
    conn = get_db()
    conn.execute("UPDATE tag SET nom = ? WHERE id = ?", (nom, tag_id))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.delete("/api/tags/{tag_id}")
def supprimer_tag(tag_id: int):
    conn = get_db()
    conn.execute("DELETE FROM activite_tag WHERE tag_id = ?", (tag_id,))
    conn.execute("DELETE FROM tag WHERE id = ?", (tag_id,))
    conn.commit()
    conn.close()
    return {"ok": True}

# ============================================================================
# PLANIFICATION — SÉJOURS
# ============================================================================

class SejourCreate(BaseModel):
    nom: str
    date_debut: Optional[str] = None
    date_fin: Optional[str] = None
    public: Optional[str] = None
    cycle_id: Optional[int] = None
    effectif: Optional[int] = None
    thematique_generale: Optional[str] = None
    notes: Optional[str] = None


@app.get("/api/sejours")
def liste_sejours():
    conn = get_db()
    rows = conn.execute("SELECT * FROM sejour ORDER BY date_debut DESC").fetchall()
    conn.close()
    return rows_to_list(rows)


@app.post("/api/sejours")
def creer_sejour(sejour: SejourCreate):
    conn = get_db()
    cursor = conn.execute("""
        INSERT INTO sejour (nom, date_debut, date_fin, public, cycle_id, effectif, thematique_generale, notes)
        VALUES (:nom, :date_debut, :date_fin, :public, :cycle_id, :effectif, :thematique_generale, :notes)
    """, sejour.dict())
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return {"id": new_id, **sejour.dict()}


@app.get("/api/sejours/{sejour_id}")
def detail_sejour(sejour_id: int):
    conn = get_db()
    sejour = conn.execute("SELECT * FROM sejour WHERE id = ?", (sejour_id,)).fetchone()
    if not sejour:
        raise HTTPException(status_code=404, detail="Séjour introuvable")

    result = dict(sejour)

    sequences = conn.execute(
        "SELECT * FROM sequence WHERE sejour_id = ? ORDER BY ordre, date, moment",
        (sejour_id,)
    ).fetchall()

    result["sequences"] = []
    for seq in sequences:
        seq_dict = dict(seq)
        seq_dict["activites"] = rows_to_list(conn.execute("""
            SELECT a.id, a.nom, a.duree_min, a.lieu, sa.ordre, sa.duree_prevue, sa.notes
            FROM activite a
            INNER JOIN sequence_activite sa ON a.id = sa.activite_id
            WHERE sa.sequence_id = ?
            ORDER BY sa.ordre
        """, (seq["id"],)).fetchall())
        result["sequences"].append(seq_dict)

    conn.close()
    return result

# ============================================================================
# SESSION FAVORIS
# ============================================================================

SESSION_FAVORIS_FILE = Path(__file__).parent / "favoris_session.json"

@app.get("/api/favoris-session")
def get_favoris_session():
    """Retourne le contenu du fichier de session favoris."""
    if SESSION_FAVORIS_FILE.exists():
        return json.loads(SESSION_FAVORIS_FILE.read_text(encoding="utf-8"))
    return {"consulted": {}}

@app.post("/api/favoris-session")
def save_favoris_session(data: dict):
    """Enregistre la session favoris dans un fichier JSON local."""
    SESSION_FAVORIS_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"ok": True}

@app.get("/api/open-folder")
def open_folder(path: str):
    """Ouvre un dossier dans l'explorateur Windows."""
    import subprocess
    clean = path.replace("file:///", "").replace("/", "\\")
    subprocess.Popen(["explorer.exe", clean])
    return {"ok": True}

@app.get("/api/activites-cycles-map")
def activites_cycles_map():
    """Retourne un dict {activite_id: [cycle_codes]} pour toutes les activités."""
    conn = get_db()
    rows = conn.execute("""
        SELECT ac.activite_id, c.code
        FROM activite_cycle ac
        JOIN cycle c ON c.id = ac.cycle_id
        ORDER BY ac.activite_id, c.id
    """).fetchall()
    conn.close()
    result = {}
    for r in rows:
        aid = str(r["activite_id"])
        result.setdefault(aid, []).append(r["code"])
    return result

# ============================================================================
# STATISTIQUES
# ============================================================================

@app.get("/api/stats")
def statistiques():
    conn = get_db()
    stats = {
        "total_activites": conn.execute("SELECT COUNT(*) FROM activite").fetchone()[0],
        "activites_avec_description": conn.execute("SELECT COUNT(*) FROM activite WHERE description IS NOT NULL").fetchone()[0],
        "activites_animees": conn.execute("SELECT COUNT(*) FROM activite WHERE anime = 1").fetchone()[0],
        "total_thematiques": conn.execute("SELECT COUNT(*) FROM thematique").fetchone()[0],
        "total_pedagogies": conn.execute("SELECT COUNT(*) FROM pedagogie").fetchone()[0],
        "total_theories": conn.execute("SELECT COUNT(*) FROM theorie_apprentissage").fetchone()[0],
        "total_tags": conn.execute("SELECT COUNT(*) FROM tag").fetchone()[0],
        "total_sejours": conn.execute("SELECT COUNT(*) FROM sejour").fetchone()[0],
        "activites_par_lieu": rows_to_list(conn.execute(
            "SELECT lieu, COUNT(*) as nb FROM activite GROUP BY lieu ORDER BY nb DESC"
        ).fetchall()),
    }
    conn.close()
    return stats


# ============================================================================
# DASHBOARD - DONNÉES MANQUANTES
# ============================================================================

@app.get("/api/dashboard/manquants")
def dashboard_manquants():
    conn = get_db()

    # Activités complètement vides (pas de description, pas de thématique, pas de cycle)
    vides_rows = conn.execute("""
        SELECT a.id, a.nom, a.chemin_dossier FROM activite a
        WHERE (a.description IS NULL OR a.description = '')
        AND NOT EXISTS (SELECT 1 FROM activite_thematique at2 WHERE at2.activite_id = a.id)
        AND NOT EXISTS (SELECT 1 FROM activite_cycle ac WHERE ac.activite_id = a.id)
        ORDER BY a.nom
    """).fetchall()

    # Activités sans description mais avec au moins une thématique ou un cycle
    sans_desc = conn.execute("""
        SELECT a.id, a.nom FROM activite a
        WHERE (a.description IS NULL OR a.description = '')
        AND (
            EXISTS (SELECT 1 FROM activite_thematique at2 WHERE at2.activite_id = a.id)
            OR EXISTS (SELECT 1 FROM activite_cycle ac WHERE ac.activite_id = a.id)
        )
        ORDER BY a.nom
    """).fetchall()

    # Activités sans aucun attendu
    sans_attendus = conn.execute("""
        SELECT a.id, a.nom FROM activite a
        WHERE NOT EXISTS (SELECT 1 FROM activite_attendu aa WHERE aa.activite_id = a.id)
        AND (a.description IS NOT NULL AND a.description != '')
        ORDER BY a.nom
    """).fetchall()

    conn.close()

    # Extensions texte (lisibles par Gemini), vidéo, autres
    EXT_TEXTE = {".txt", ".pdf", ".docx", ".html", ".md"}
    EXT_VIDEO = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}

    def classer_desc(chemin_dossier):
        """Scan le dossier pour trouver les fichiers _DESC_ et les classer."""
        if not chemin_dossier:
            return "aucun", []
        chemin = localiser(chemin_dossier)
        dossier = Path(chemin)
        if not dossier.exists():
            return "aucun", []
        desc_files = [f for f in dossier.iterdir() if "_DESC_" in f.name.upper()]
        if not desc_files:
            return "aucun", []
        extensions = {f.suffix.lower() for f in desc_files}
        noms = [f.name for f in desc_files]
        if extensions & EXT_VIDEO:
            return "video", noms
        elif extensions & EXT_TEXTE:
            return "texte", noms
        else:
            return "autre", noms

    vides = []
    for r in vides_rows:
        categorie, fichiers = classer_desc(r["chemin_dossier"])
        vides.append({"id": r[0], "nom": r[1], "desc_type": categorie, "desc_fichiers": fichiers})

    return {
        "vides": vides,
        "sans_desc": [{"id": r[0], "nom": r[1]} for r in sans_desc],
        "sans_attendus": [{"id": r[0], "nom": r[1]} for r in sans_attendus],
    }


# ============================================================================
# DASHBOARD - UTILISATION DES ACTIVITÉS (consultations + séjours)
# ============================================================================

@app.get("/api/dashboard/utilisation")
def dashboard_utilisation():
    """Pour chaque activité : consultations de la fiche et nombre de séjours où elle est utilisée
    (créneaux, ressources, plan pluie)."""
    conn = get_db()
    rows = conn.execute("""
        WITH usage AS (
            SELECT s.sejour_id, sa.activite_id FROM sequence_activite sa
              JOIN sequence s ON s.id = sa.sequence_id
            UNION SELECT sejour_id, activite_id FROM sejour_ressource
            UNION SELECT sejour_id, activite_id FROM sejour_pluie
        ),
        u AS (
            SELECT usage.activite_id, COUNT(*) AS nb_sejours, MAX(sj.date_debut) AS dernier_sejour
            FROM usage JOIN sejour sj ON sj.id = usage.sejour_id GROUP BY usage.activite_id
        ),
        v AS (
            SELECT activite_id, COUNT(*) AS nb_vues, MAX(date_vue) AS derniere_vue,
                   SUM(date_vue > datetime('now','localtime','-90 days')) AS vues_90j
            FROM activite_vue GROUP BY activite_id
        )
        SELECT a.id, a.nom, a.anime, a.date_creation,
               COALESCE(v.nb_vues,0) AS nb_vues, COALESCE(v.vues_90j,0) AS vues_90j, v.derniere_vue,
               COALESCE(u.nb_sejours,0) AS nb_sejours, u.dernier_sejour,
               (SELECT COUNT(*) FROM retour_activite r WHERE r.activite_id = a.id) AS nb_retours
        FROM activite a LEFT JOIN v ON v.activite_id = a.id LEFT JOIN u ON u.activite_id = a.id
        ORDER BY a.nom
    """).fetchall()
    premiere = conn.execute("SELECT MIN(date_vue) FROM activite_vue").fetchone()[0]
    conn.close()
    return {"suivi_depuis": premiere, "activites": rows_to_list(rows)}
