# -*- coding: utf-8 -*-
"""
Database — SQLite + JSON backup
Multi-clients
"""

import os
import json
import sqlite3
import datetime
from collections import Counter

DB_PATH     = "ticketpilot.db"
JSON_BACKUP = "historique_backup.json"
CLIENTS     = ["CLIENT_A", "CLIENT_B", "CLIENT_C"]


# ══════════════════════════════════════════════════════════════
# INIT
# ══════════════════════════════════════════════════════════════
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT    NOT NULL,
            utilisateur TEXT    NOT NULL,
            client      TEXT    NOT NULL DEFAULT 'CLIENT_A',
            titre       TEXT    NOT NULL,
            description TEXT    NOT NULL DEFAULT '',
            procedure   TEXT    NOT NULL DEFAULT '',
            sources     TEXT    NOT NULL DEFAULT '[]',
            type_ticket TEXT    NOT NULL DEFAULT 'mixte'
        )
    """)
    # Migration silencieuse — ajouter colonne client si absente
    try:
        c.execute("ALTER TABLE tickets ADD COLUMN client TEXT DEFAULT 'CLIENT_A'")
        conn.commit()
    except sqlite3.OperationalError:
        pass

    c.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            role      TEXT    NOT NULL,
            message   TEXT    NOT NULL,
            date      TEXT    NOT NULL,
            FOREIGN KEY (ticket_id) REFERENCES tickets(id)
        )
    """)
    conn.commit()
    conn.close()


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _row_to_dict(row: tuple) -> dict:
    """Convert a DB row to dict — handles both old (8 cols) and new (9 cols) schema."""
    if len(row) == 9:
        return {
            "id"          : row[0],
            "date"        : row[1],
            "utilisateur" : row[2],
            "client"      : row[3],
            "titre"       : row[4],
            "description" : row[5],
            "procedure"   : row[6],
            "sources"     : json.loads(row[7]) if row[7] else [],
            "type"        : row[8],
        }
    else:
        # Old schema without client column
        return {
            "id"          : row[0],
            "date"        : row[1],
            "utilisateur" : row[2],
            "client"      : "CLIENT_A",
            "titre"       : row[3],
            "description" : row[4],
            "procedure"   : row[5],
            "sources"     : json.loads(row[6]) if row[6] else [],
            "type"        : row[7],
        }


# ══════════════════════════════════════════════════════════════
# TICKETS
# ══════════════════════════════════════════════════════════════
def sauvegarder_ticket(utilisateur: str, resultat: dict) -> int:
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()
    c.execute("""
        INSERT INTO tickets
            (date, utilisateur, client, titre, description, procedure, sources, type_ticket)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        _now(),
        utilisateur,
        resultat.get("client", "CLIENT_A"),
        resultat.get("titre", ""),
        resultat.get("description", ""),
        resultat.get("procedure", ""),
        json.dumps(resultat.get("sources", [])),
        resultat.get("type", "mixte"),
    ))
    tid = c.lastrowid
    conn.commit()
    conn.close()
    _backup_json()
    return tid


def get_tous_tickets(utilisateur: str = None, client: str = None) -> list:
    """
    Récupère les tickets avec filtres optionnels.
    Args:
        utilisateur : filtrer par utilisateur (optionnel)
        client      : filtrer par client CLIENT_A/CLIENT_B/CLIENT_C (optionnel)
    """
    conn   = sqlite3.connect(DB_PATH)
    c      = conn.cursor()
    query  = "SELECT * FROM tickets WHERE 1=1"
    params = []

    if utilisateur:
        query  += " AND utilisateur = ?"
        params.append(utilisateur)
    if client:
        query  += " AND client = ?"
        params.append(client)

    query += " ORDER BY date DESC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [_row_to_dict(row) for row in rows]


def get_ticket_by_id(ticket_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()
    c.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
    row  = c.fetchone()
    conn.close()
    return _row_to_dict(row) if row else {}


# ══════════════════════════════════════════════════════════════
# CHAT HISTORY
# ══════════════════════════════════════════════════════════════
def sauvegarder_message(ticket_id: int, role: str, message: str):
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()
    c.execute(
        "INSERT INTO chat_history (ticket_id, role, message, date) VALUES (?, ?, ?, ?)",
        (ticket_id, role, message, _now())
    )
    conn.commit()
    conn.close()


def get_chat_history(ticket_id: int) -> list:
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()
    c.execute(
        "SELECT role, message, date FROM chat_history WHERE ticket_id = ? ORDER BY date",
        (ticket_id,)
    )
    rows = c.fetchall()
    conn.close()
    return [{"role": r[0], "message": r[1], "date": r[2]} for r in rows]


# ══════════════════════════════════════════════════════════════
# STATISTIQUES
# ══════════════════════════════════════════════════════════════
def get_statistiques(client: str = None) -> dict:
    """
    Retourne les statistiques.
    Si client est fourni : stats pour ce client uniquement.
    Sinon : stats globales.
    """
    tickets = get_tous_tickets(client=client)

    if not tickets:
        return {
            "total"               : 0,
            "incidents"           : 0,
            "questions"           : 0,
            "mixtes"              : 0,
            "tickets_frequents"   : [],
            "evolution_7j"        : _evolution_vide(),
            "sources_populaires"  : [],
            "repartition_clients" : {},
        }

    types   = Counter(t["type"]  for t in tickets)
    titres  = Counter(t["titre"] for t in tickets)

    all_sources = []
    for t in tickets:
        all_sources.extend(t.get("sources", []))
    sources_ctr = Counter(all_sources)

    today     = datetime.date.today()
    evolution = []
    for i in range(6, -1, -1):
        day     = today - datetime.timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")
        count   = sum(1 for t in tickets if t["date"].startswith(day_str))
        evolution.append({"date": day.strftime("%d/%m"), "count": count})

    # Répartition globale (toujours tous clients)
    all_tickets = get_tous_tickets()
    repartition = dict(Counter(t.get("client", "CLIENT_A") for t in all_tickets))

    return {
        "total"               : len(tickets),
        "incidents"           : types.get("incident", 0),
        "questions"           : types.get("question", 0),
        "mixtes"              : types.get("mixte",    0),
        "tickets_frequents"   : titres.most_common(5),
        "evolution_7j"        : evolution,
        "sources_populaires"  : sources_ctr.most_common(5),
        "repartition_clients" : repartition,
    }


def _evolution_vide() -> list:
    today = datetime.date.today()
    return [
        {"date": (today - datetime.timedelta(days=i)).strftime("%d/%m"), "count": 0}
        for i in range(6, -1, -1)
    ]


# ══════════════════════════════════════════════════════════════
# JSON BACKUP
# ══════════════════════════════════════════════════════════════
def _backup_json():
    try:
        tickets = get_tous_tickets()
        with open(JSON_BACKUP, "w", encoding="utf-8") as f:
            json.dump(tickets, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def restaurer_depuis_json():
    """Restore from JSON backup if DB is empty."""
    if not os.path.exists(JSON_BACKUP):
        return
    if get_tous_tickets():
        return
    try:
        with open(JSON_BACKUP, "r", encoding="utf-8") as f:
            data = json.load(f)
        conn = sqlite3.connect(DB_PATH)
        c    = conn.cursor()
        for t in data:
            c.execute("""
                INSERT INTO tickets
                    (date, utilisateur, client, titre, description,
                     procedure, sources, type_ticket)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                t.get("date",        _now()),
                t.get("utilisateur", "demo"),
                t.get("client",      "CLIENT_A"),
                t.get("titre",       ""),
                t.get("description", ""),
                t.get("procedure",   ""),
                json.dumps(t.get("sources", [])),
                t.get("type",        "mixte"),
            ))
        conn.commit()
        conn.close()
    except Exception:
        pass


# Auto-init on import
init_db()
restaurer_depuis_json()
