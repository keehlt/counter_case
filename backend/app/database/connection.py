import json
import os
import sqlite3

DB_PATH = os.getenv("DATABASE_PATH", "countercase.db")

def connect():
    return sqlite3.connect(DB_PATH)

def init_db():
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, player_name TEXT NOT NULL, state TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")

def save_game(game):
    with connect() as db:
        db.execute("INSERT OR REPLACE INTO games (id, player_name, state) VALUES (?, ?, ?)",
                   (game["id"], game["player_name"], json.dumps(game)))

def load_game(game_id):
    with connect() as db:
        row = db.execute("SELECT state FROM games WHERE id = ?", (game_id,)).fetchone()
    return json.loads(row[0]) if row else None
