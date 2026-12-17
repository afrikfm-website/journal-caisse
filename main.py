#!/usr/bin/env python3
"""Journal de Caisse - Application locale de recettes et dépenses pour cabinet de courtage en assurance."""

from contextlib import asynccontextmanager
import sqlite3
import os
import csv
import io
import json
import hashlib
import base64
import secrets
from datetime import date, datetime, timedelta
from typing import Optional, List, Dict, Any, Union, Tuple

from fastapi import FastAPI, HTTPException, Request, Query, Depends
from fastapi.responses import JSONResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# --- Configuration ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "caisse.db"))
SECRET_KEY = os.environ.get("SECRET_KEY", secrets.token_hex(32))
PORT_DEFAULT = int(os.environ.get("PORT", 8000))

TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

# --- Utilitaires de sécurité ---
def _hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

def _verify_password(pw: str, pw_hash: str) -> bool:
    return _hash_password(pw) == pw_hash

def _make_session_token(username: str) -> str:
    data = f"{username}:{secrets.token_hex(16)}"
    return base64.urlsafe_b64encode(data.encode()).decode()

def _decode_session_token(token: str) -> Optional[str]:
    try:
        data = base64.urlsafe_b64decode(token.encode()).decode()
        username = data.split(":")[0]
        import time
        token_time = int(data.split(":")[1], 16)
        if time.time() - token_time > 28800:
            return None
        return username
    except Exception:
        return None

# --- Utilitaires ---
def normaliser_date(valeur: Any, defaut: Optional[str] = None) -> Optional[str]:
    if valeur is None or (isinstance(valeur, str) and not valeur.strip()):
        return defaut
    if isinstance(valeur, datetime):
        return valeur.date().isoformat()
    if isinstance(valeur, date):
        return valeur.isoformat()
    texte = str(valeur).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(texte, fmt).date().isoformat()
        except ValueError:
            continue
    return defaut

def convertir_montant(valeur: Any) -> Optional[int]:
    if valeur is None:
        return None
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, int):
        return valeur
    if isinstance(valeur, float):
        return int(round(valeur))
    texte = str(valeur).replace(" ", "").replace(",", "").strip()
    if not texte:
        return None
    try:
        return int(float(texte))
    except (ValueError, TypeError):
        return None

def prochaine_reference(conn: sqlite3.Connection, type_op: str, date_str: str) -> str:
    prefixe = "REC" if str(type_op).upper().startswith("REC") else "DEP"
    annee = (date_str or date.today().isoformat())[:4]
    rows = conn.execute(
        "SELECT reference FROM transactions WHERE reference LIKE ?",
        (f"{prefixe}-{annee}-%",),
    ).fetchall()
    max_num = 0
    for (ref,) in rows:
        try:
            max_num = max(max_num, int(str(ref).rsplit("-", 1)[-1]))
        except (ValueError, TypeError):
            continue
    return f"{prefixe}-{annee}-{max_num + 1:04d}"

def erreur(message: str, code: int = 400) -> JSONResponse:
    return JSONResponse(status_code=code, content={"success": False, "message": message})

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db() -> None:
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reference VARCHAR(20) NOT NULL,
        date_operation DATE NOT NULL,
        type VARCHAR(10) NOT NULL,
        rubrique VARCHAR(50) NOT NULL,
        libelle VARCHAR(200) NOT NULL,
        montant INTEGER NOT NULL,
        mode_paiement VARCHAR(20) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS souscriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transaction_id INTEGER NOT NULL,
        nom_assure VARCHAR(100) NOT NULL,
        telephone_client VARCHAR(20) NOT NULL,
        immatriculation VARCHAR(10) NOT NULL,
        date_effet DATE NOT NULL,
        date_echeance DATE NOT NULL,
        prime_encaissée INTEGER NOT NULL,
        statut_alerte VARCHAR(20) DEFAULT 'ACTIF',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (transaction_id) REFERENCES transactions(id)
    )"""
    )
    # --- Triggers Bloomberg BEFORE DELETE bloquant la suppression d'enregistrements ---
    cursor.execute(
        "CREATE TRIGGER IF NOT EXISTS bloquesuppression_transactions "
        "BEFORE DELETE ON transactions "
        "BEGIN "
        "SELECT RAISE(ABORT, 'suppression interdite: les opérations enregistrées ne peuvent être supprimées'); END"
    )
    cursor.execute(
        "CREATE TRIGGER IF NOT EXISTS bloquesuppression_souscriptions "
        "BEFORE DELETE ON souscriptions "
        "BEGIN "
        "SELECT RAISE(ABORT, 'suppression interdite: les souscriptions enregistrées ne peuvent être supprimées'); END"
    )
    conn.commit()
    conn.close()

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


# --- Application FastAPI ---
app = FastAPI(
    title="Journal de Caisse - Courtage Assurance",
    description="Application locale de gestion des recettes et dépenses pour un cabinet de courtage en assurance automobile (FCFA)",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATE_DIR)

# --- Gestionnaire d'erreur 405 Méthode non autorisée ---
# Retourne une réponse JSON structurée au lieu de la page HTML par défaut de FastAPI
@app.exception_handler(405)
async def méthode_non_autorisée(request: Request, exc: Exception):
    return JSONResponse(
        status_code=405,
        content={"success": False, "message": "Méthode non autorisée sur cet endpoint"},
    )

# --- Utilisateurs prédéfinis (mots de passe hashés) ---
ADMIN_HASH = _hash_password("caisse2026")
DG_HASH = _hash_password("dg2026")

sessions: Dict[str, str] = {}
USER_ROLES: Dict[str, Tuple[str, ...]] = {
    "admin": ("admin", "caisse"),
    "dg": ("dg",),
}


# --- Middleware de sécurité ---
@app.middleware("http")
async def session_middleware(request: Request, call_next):
    if request.url.path in ("/health", "/login"):
        return await call_next(request)
    token = request.cookies.get("session_token")
    username = None
    if token:
        username = _decode_session_token(token)
    if username is None:
        response = RedirectResponse(url="/login")
        response.set_cookie("redirect_to", request.url.path, httponly=True, secure=False)
        return response
    request.state.username = username
    response = await call_next(request)
    if not token and username:
        response.set_cookie("session_token", _make_session_token(username), httponly=True, secure=False, samesite="lax")
    return response


# --- Routes d'authentification (include_in_schema=False) ---

@app.get("/login", include_in_schema=False)
async def login_page(request: Request):
    redirect_to = request.cookies.get("redirect_to", "/")
    return templates.TemplateResponse("login.html", {"request": request, "redirect_to": redirect_to, "error": None})


@app.post("/login", include_in_schema=False)
async def login_post(request: Request):
    form = await request.form()
    username = form.get("username")
    password = form.get("password")
    redirect_to = request.cookies.get("redirect_to", "/")
    ok = False
    role_tuple = ()
    if _verify_password(password, ADMIN_HASH):
        ok = True
        role_tuple = ("admin", "caisse")
    elif _verify_password(password, DG_HASH):
        ok = True
        role_tuple = ("dg",)
    if not ok:
        return templates.TemplateResponse("login.html", {"request": request, "redirect_to": redirect_to, "error": "Identifiants incorrects"})
    token = _make_session_token(username)
    sessions[token] = username
    USER_ROLES[username] = role_tuple
    response = RedirectResponse(url=redirect_to)
    response.set_cookie("session_token", token, httponly=True, secure=False, samesite="lax")
    return response


def get_current_username(request: Request) -> str:
    return getattr(request.state, "username", "")


def admin_or_caisse(username: str = Depends(get_current_username)) -> str:
    return require_role(username, ("admin", "caisse"))


def dg_only(username: str = Depends(get_current_username)) -> str:
    return require_role(username, ("dg",))


# --- Routes protégées ---

@app.get("/")
async def index_redirect(request: Request):
    username = getattr(request.state, "username", None)
    if username:
        return RedirectResponse(url="/")
    return RedirectResponse(url="/login")


# --- Routes API (toutes les opérations d'écriture sont protégées) ---

@app.get("/api/kpi")
def get_kpi(username: str = Depends(dg_only)):
    conn = get_conn()
    today = date.today().isoformat()
    total_recettes = conn.execute(
        "SELECT COALESCE(SUM(montant), 0) FROM transactions WHERE type = 'RECETTE'"
    ).fetchone()[0]
    total_depenses = conn.execute(
        "SELECT COALESCE(SUM(montant), 0) FROM transactions WHERE type = 'DEPENSE'"
    ).fetchone()[0]
    solde = total_recettes - total_depenses
    alertes_j2 = conn.execute(
        "SELECT COUNT(*) FROM souscriptions WHERE COALESCE(statut_alerte, 'ACTIF') != 'RENOUVELE' "
        "AND (julianday(date_echeance) - julianday(?)) BETWEEN 0 AND 2",
        (today,),
    ).fetchone()[0]
    conn.close()
    return {"total_recettes": total_recettes, "total_depenses": total_depenses, "solde": solde, "alertes_j2": alertes_j2}


@app.get("/api/alertes/j-2")
def get_alertes_j2():
    conn = get_conn()
    today = date.today().isoformat()
    rows = conn.execute(
        "SELECT s.*, CAST(julianday(s.date_echeance) - julianday(?) AS INTEGER) AS jours_restants "
        "FROM souscriptions s "
        "WHERE COALESCE(s.statut_alerte, 'ACTIF') != 'RENOUVELE' "
        "AND (julianday(s.date_echeance) - julianday(?)) BETWEEN 0 AND 2 "
        "ORDER BY s.date_echeance ASC",
        (today, today),
    ).fetchall()
    conn.close()
    resultats = [
        {
            "id": r["id"], "nom_assure": r["nom_assure"], "telephone_client": r["telephone_client"],
            "immatriculation": r["immatriculation"], "date_effet": r["date_effet"],
            "date_echeance": r["date_echeance"], "jours_restants": r["jours_restants"],
            "statut_alerte": r["statut_alerte"],
        }
        for r in rows
    ]
    return {"alertes": resultats, "count": len(resultats)}


@app.get("/api/transactions")
def get_transactions(
    type_filtre: Optional[str] = None,
    rubrique_filtre: Optional[str] = None,
    date_debut: Optional[str] = None,
    date_fin: Optional[str] = None,
    type_: Optional[str] = Query(None, alias="type"),
    rubrique: Optional[str] = None,
    periode: Optional[str] = None,
):
    conn = get_conn()
    tomorrow = date.today() + timedelta(days=1)
    type_retenu = (type_ or type_filtre or "").strip()
    rubrique_retenue = (rubrique or rubrique_filtre or "").strip()
    debut = normaliser_date(date_debut)
    fin = normaliser_date(date_fin)
    if not debut and not fin:
        aujourd_hui = date.today()
        p = (periode or "").upper()
        if p == "JOUR": debut = fin = aujourd_hui.isoformat()
        elif p == "MOIS": debut = aujourd_hui.replace(day=1).isoformat(); fin = tomorrow.isoformat()
        elif p == "ANNEE": debut = aujourd_hui.replace(month=1, day=1).isoformat(); fin = tomorrow.isoformat()
    query = "SELECT * FROM transactions WHERE 1=1"
    params: List[Any] = []
    if type_retenu: query += " AND type = ?"; params.append(type_retenu)
    if rubrique_retenue: query += " AND rubrique = ?"; params.append(rubrique_retenue)
    if debut: query += " AND date_operation >= ?"; params.append(debut)
    if fin: query += " AND date_operation <= ?"; params.append(fin)
    query += " ORDER BY date_operation DESC, id DESC"
    rows = conn.execute(query, params).fetchall()
    toutes = conn.execute("SELECT id, type, montant FROM transactions ORDER BY date_operation ASC, id ASC").fetchall()
    soldes: Dict[int, int] = {}
    courant = 0
    for t in toutes:
        montant_t = int(t["montant"] or 0)
        courant += montant_t if str(t["type"]).upper() == "RECETTE" else -montant_t
        soldes[t["id"]] = courant
    resultat: List[Dict[str, Any]] = []
    for r in rows:
        element = dict(r)
        element["solde_progressif"] = soldes.get(r["id"], 0)
        resultat.append(element)
    conn.close()
    return resultat


@app.post("/api/transactions")
def creer_transaction(
    transaction: Dict[str, Any],
    username: str = Depends(admin_or_caisse),
):
    type_op = str(transaction.get("type") or "").strip().upper()
    rubrique = str(transaction.get("rubrique") or "").strip()
    libelle = str(transaction.get("libelle") or "").strip()
    mode_paiement = str(transaction.get("mode_paiement") or "Espèces").strip() or "Espèces"
    date_operation = normaliser_date(transaction.get("date_operation"), date.today().isoformat())
    montant = convertir_montant(transaction.get("montant"))
    reference = str(transaction.get("reference") or "").strip()
    if type_op not in ("RECETTE", "DEPENSE"):
        return erreur("Le type doit être RECETTE ou DEPENSE.")
    if not rubrique: return erreur("La rubrique est obligatoire.")
    if not libelle: return erreur("Le libellé est obligatoire.")
    if montant is None or montant <= 0: return erreur("Le montant doit être un entier strictement positif.")
    conn = get_conn()
    try:
        if not reference: reference = prochaine_reference(conn, type_op, date_operation)
        cursor = conn.execute("INSERT INTO transactions (reference, date_operation, type, rubrique, libelle, montant, mode_paiement) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (reference, date_operation, type_op, rubrique, libelle, montant, mode_paiement))
        new_id = cursor.lastrowid
        conn.commit()
    finally:
        conn.close()
    return {"id": new_id, "reference": reference, "success": True, "effectue_par": username}


@app.get("/api/souscriptions")
def get_souscriptions():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM souscriptions ORDER BY date_echeance ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.post("/api/souscriptions")
def creer_souscription(
    souscription: Dict[str, Any],
    username: str = Depends(admin_or_caisse),
):
    nom_assure = str(souscription.get("nom_assure") or "").strip()
    telephone = str(souscription.get("telephone_client") or "").strip()
    immatriculation = str(souscription.get("immatriculation") or "").strip()
    date_effet = normaliser_date(souscription.get("date_effet"))
    date_echeance = normaliser_date(souscription.get("date_echeance"))
    prime = convertir_montant(souscription.get("prime_encaissée", souscription.get("prime_encaissee")))
    mode_paiement = str(souscription.get("mode_paiement") or "Virement").strip() or "Virement"
    if not all([nom_assure, telephone, immatriculation, date_effet, date_echeance]):
        return erreur("Champs obligatoires manquants pour la souscription.")
    if prime is None or prime <= 0: return erreur("La prime encaissée doit être un entier strictement positif.")
    if date_echeance < date_effet: return erreur("La date d'échéance doit être postérieure ou égale à la date d'effet.")
    conn = get_conn()
    try:
        reference = prochainereference(conn, "RECETTE", date_effet)
        libelle = f"Souscription Auto - {nom_assure} - {immatriculation}"
        cursor = conn.execute("INSERT INTO transactions (reference, date_operation, type, rubrique, libelle, montant, mode_paiement) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (reference, date_effet, "RECETTE", "Souscription assurance", libelle, prime, mode_paiement))
        transaction_id = cursor.lastrowid
        cursor = conn.execute("INSERT INTO souscriptions (transaction_id, nom_assure, telephone_client, immatriculation, date_effet, date_echeance, prime_encaissée, statut_alerte) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (transaction_id, nom_assure, telephone, immatriculation, date_effet, date_echeance, prime, "ACTIF"))
        souscription_id = cursor.lastrowid
        conn.commit()
    finally:
        conn.close()
    return {"souscription_id": souscription_id, "transaction_id": transaction_id, "reference": reference, "success": True, "message": "Souscription enregistrée avec reversement automatique dans les transactions", "effectue_par": username}


@app.get("/api/export/csv")
def export_csv(type_export: str = "tout", tout: Optional[str] = None, username: str = Depends(dg_only)):
    choix = str(tout or type_export or "tout").strip().lower()
    conn = get_conn()
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    if choix == "souscriptions":
        rows = conn.execute("SELECT * FROM souscriptions ORDER BY date_echeance ASC").fetchall()
        writer.writerow(["id", "transaction_id", "nom_assure", "telephone_client", "immatriculation", "date_effet", "date_echeance", "prime_encaissée", "statut_alerte", "created_at"])
        for row in rows: writer.writerow(_ligne_csv(row))
        nom_fichier = "souscriptions.csv"
    else:
        rows = conn.execute("SELECT * FROM transactions ORDER BY date_operation ASC, id ASC").fetchall()
        writer.writerow(["id", "reference", "date_operation", "type", "rubrique", "libelle", "montant", "mode_paiement", "solde_progressif", "created_at"])
        solde = 0; lignes: List[List[Any]] = []
        for row in rows:
            montant = int(row["montant"] or 0)
            solde += montant if str(row["type"]).upper() == "RECETTE" else -montant
            base = _ligne_csv(row); lignes.append(base[:-1] + [solde, base[-1]])
        for ligne in reversed(lignes): writer.writerow(ligne)
        nom_fichier = "journal_caisse.csv"
    conn.close()
    contenu = "\ufeff" + output.getvalue()
    return Response(content=contenu, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'''attachment; filename="{nom_fichier}"'''})


def _ligne_csv(row: sqlite3.Row) -> List[Any]:
    return [row["id"], row["reference"], row["date_operation"], row["type"], row["rubrique"], row["libelle"], row["montant"], row["mode_paiement"], row.get("solde_progressif", 0), row["created_at"]]


# --- Lancement ---
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", PORT_DEFAULT))
    uvicorn.run(app, host="0.0.0.0", port=port)