from datetime import datetime
import json
import sqlite3
from utils.constants import CODE_NAMES, COLORS, DB_PATH, LOBBIES_DB_PATH, PLAYERS_DB_PATH
from utils.states import PlayerState

#region
########################################################################################################################
# INITIALIZE DATABASES
########################################################################################################################
def init_players_db() -> None:
    conn = sqlite3.connect(PLAYERS_DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS players (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            last_initial TEXT NOT NULL,
            code_name TEXT NOT NULL,
            color_name TEXT NOT NULL,
            copied_text_msgs TEXT NOT NULL,  -- JSON-encoded list
            is_human INTEGER NOT NULL,
            starttime TEXT NOT NULL DEFAULT '',
            voted INTEGER NOT NULL DEFAULT 0,
            still_in_game INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()

def init_lobbies_db() -> None:
    conn = sqlite3.connect(LOBBIES_DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS lobbies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            max_players INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS lobby_players (
            lobby_id INTEGER NOT NULL,
            player_id INTEGER NOT NULL,
            joined_at TEXT NOT NULL,
            PRIMARY KEY (lobby_id, player_id)
        )
        """
    )
    conn.commit()
    conn.close()

def init_chat_db() -> None:
    """Create the database and table if they don't exist yet."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS bean_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()

def init_dbs() -> None:
    init_chat_db()
    init_players_db()
    init_lobbies_db()
#endregion

########################################################################################################################
# ACTIONS
########################################################################################################################
def get_next_code_and_color() -> tuple[str, str]:
    """
    Determine the next code_name and color_name based on how many
    players are already stored in the DB.
    """
    conn = sqlite3.connect(PLAYERS_DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM players")
    (count,) = cur.fetchone()
    conn.close()

    idx = int(count)
    code_name = CODE_NAMES[idx % len(CODE_NAMES)]
    color_name = COLORS[idx % len(COLORS)]
    return code_name, color_name

def insert_player_to_db(ps: PlayerState) -> int:
    """
    Insert a PlayerState into players.db and return the new player_id.
    """
    conn = sqlite3.connect(PLAYERS_DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO players (
            first_name,
            last_initial,
            code_name,
            color_name,
            copied_text_msgs,
            is_human,
            starttime,
            voted,
            still_in_game,
            created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ps.first_name,
            ps.last_initial,
            ps.code_name,
            ps.color_name,
            json.dumps(ps.copied_text_msgs, ensure_ascii=False),
            1 if ps.is_human else 0,
            ps.starttime or "",
            1 if ps.voted else 0,
            1 if ps.still_in_game else 0,
            datetime.utcnow().isoformat(timespec="seconds"),
        ),
    )
    player_id = cur.lastrowid
    conn.commit()
    conn.close()
    return int(player_id)

def add_player_to_lobby(lobby_id: int, player_id: int) -> None:
    conn = sqlite3.connect(LOBBIES_DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO lobby_players (lobby_id, player_id, joined_at) VALUES (?, ?, ?)",
        (lobby_id, player_id, datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()
