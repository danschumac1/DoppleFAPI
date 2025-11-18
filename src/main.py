import json
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import sqlite3
from typing import List, Optional

from src.utils.constants import (
    PLAYERS_DB_PATH,
    LOBBIES_DB_PATH,
)
from src.utils.image_prompter import ImagePrompter
from src.utils.AI import AIPlayer
from src.utils.states import GameState, PlayerState
from src.utils.data_managment import get_next_code_and_color, init_dbs, insert_player_to_db


# ---------- INITIALIZE DATABASES ----------
init_dbs()

# ---------- FASTAPI SETUP ----------
app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

# GLOBAL GAME STATE
game_state: Optional[GameState] = None


class Lobby(BaseModel):
    lobby_id: int
    current_players: int
    max_players: int

class PlayerCreate(BaseModel):
    first_name: str = Field(..., min_length=1)
    last_initial: str = Field(..., min_length=1, max_length=1)
    copied_text_msgs: List[str] = Field(..., min_items=3, max_items=20)

class PlayerSummary(BaseModel):
    id: int
    first_name: str
    last_initial: str
    code_name: str
    color_name: str
    num_texts: int

class LobbyCreate(BaseModel):
    max_players: int = Field(..., ge=2, le=10)  # tweak range if you like


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[str]] = None  # optional, for multi-turn later if you want


# ---------- AI SETUP (chat bot) ----------

chat_prompter = ImagePrompter(
    system_prompt=(
        "You are a friendly, concise chat assistant in a tutorial FastAPI app. "
        "Talk like a normal human, keep answers short and clear."
    ),
    model_name="gpt-4o-mini",
)


# ---------- ROUTES FOR HTML PAGES ----------
@app.get("/setup")
def setup_page():
    """Serve the setup screen."""
    return RedirectResponse(url="/static/setup.html")

@app.get("/lobby")
def lobby_page():
    """Serve the lobby screen."""
    return RedirectResponse(url="/static/lobby.html")


@app.get("/api/lobbies", response_model=List[Lobby])
def list_lobbies():
    """
    Return all lobbies with current / max player counts.
    """
    conn = sqlite3.connect(LOBBIES_DB_PATH)
    cur = conn.cursor()

    # Get base lobby info
    cur.execute("SELECT id, max_players FROM lobbies ORDER BY id ASC")
    rows = cur.fetchall()

    summaries: List[Lobby] = []
    for lobby_id, max_players in rows:
        cur.execute(
            "SELECT COUNT(*) FROM lobby_players WHERE lobby_id = ?",
            (lobby_id,),
        )
        (current_players,) = cur.fetchone()
        summaries.append(
            Lobby(
                lobby_id=int(lobby_id),
                current_players=int(current_players),
                max_players=int(max_players),
            )
        )

    conn.close()
    return summaries

@app.post("/api/lobbies", response_model=Lobby)
def create_lobby(payload: LobbyCreate):
    """
    Create a new lobby in lobbies.db.
    """
    conn = sqlite3.connect(LOBBIES_DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO lobbies (max_players, created_at) VALUES (?, ?)",
        (payload.max_players, datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
    )
    lobby_id = cur.lastrowid
    conn.commit()
    conn.close()

    # No players yet
    return Lobby(
        lobby_id=int(lobby_id),
        current_players=0,
        max_players=payload.max_players,
    )



@app.get("/api/players", response_model=List[PlayerSummary])
def list_players():
    conn = sqlite3.connect(PLAYERS_DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, first_name, last_initial, code_name, color_name, copied_text_msgs
        FROM players
        ORDER BY id ASC
        """
    )
    rows = cur.fetchall()
    conn.close()

    summaries: List[PlayerSummary] = []
    for player_id, first_name, last_initial, code_name, color_name, copied_text_msgs_json in rows:
        try:
            msgs = json.loads(copied_text_msgs_json)
            num_texts = len(msgs) if isinstance(msgs, list) else 0
        except Exception:
            num_texts = 0

        summaries.append(
            PlayerSummary(
                id=int(player_id),
                first_name=first_name,
                last_initial=last_initial,
                code_name=code_name,
                color_name=color_name,
                num_texts=num_texts,
            )
        )

    return summaries


@app.post("/api/players", response_model=PlayerSummary)
def create_player(payload: PlayerCreate):
    problems = []

    first = payload.first_name.strip()
    last_initial = payload.last_initial.strip().upper()
    cleaned_msgs = [m.strip() for m in payload.copied_text_msgs if m.strip()]

    if not first:
        problems.append("First name is required.")
    if not (len(last_initial) == 1 and last_initial.isalpha()):
        problems.append("Last initial must be a single letter (A–Z).")
    if len(cleaned_msgs) < 3:
        problems.append("Please provide at least three non-empty text messages.")

    if problems:
        raise HTTPException(status_code=400, detail=problems)

    # NEW: take code/color from DB-based helper
    code_name, color_name = get_next_code_and_color()

    ps = PlayerState(
        first_name=first,
        last_initial=last_initial,
        code_name=code_name,
        copied_text_msgs=cleaned_msgs,
        is_human=True,
        color_name=color_name,
    )

    # Attach AI doppelgänger
    ai_player = AIPlayer(persona=ps.to_persona())
    ps.ai_doppleganger = ai_player

    # Insert into DB
    player_id = insert_player_to_db(ps)


    # Initialize / update GameState (unchanged)
    global game_state
    if game_state is None:
        game_state = GameState()
        game_state.number_of_human_players = 1
    else:
        n = getattr(game_state, "number_of_human_players", 1) or 1
        game_state.number_of_human_players = max(int(n), 1)

    if not getattr(game_state, "icebreakers", None):
        game_state.icebreakers = [
            "What’s a hobby you picked up recently?",
            "What food could you eat every day?",
            "What’s your favorite class and why?",
        ]

    return PlayerSummary(
        id=player_id,
        first_name=ps.first_name,
        last_initial=ps.last_initial,
        code_name=ps.code_name,
        color_name=ps.color_name,
        num_texts=len(ps.copied_text_msgs or []),
    )


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/about")
def about():
    return RedirectResponse(url="/static/about.html")



@app.get("/chat")
def chat_page():
    return RedirectResponse(url="/static/chat.html")



# ---------- API ROUTES (chat) ----------

@app.post("/api/chat")
def chat_with_ai(payload: ChatRequest):
    """
    Simple chat endpoint.

    Request JSON:
      { "message": "hi there", "history": ["prev msg 1", "prev msg 2"] }

    Response JSON:
      { "reply": "..." }
    """
    try:
        # Build a simple message list like your terminal_chat example
        messages = []

        # Start with system prompt
        if chat_prompter.system_prompt:
            messages.append({"role": "system", "content": chat_prompter.system_prompt})

        # Optionally send history as context
        if payload.history:
            history_text = "\n".join(payload.history)
            messages.append({
                "role": "user",
                "content": f"Conversation so far:\n{history_text}\n\nNow here is the latest user message.",
            })

        # Current user message
        messages.append({"role": "user", "content": payload.message})

        # Call the model (single prompt = list[dict])
        result = chat_prompter.get_completion(messages, temperature=0.7)

        # get_completion returns a dict for single prompt
        reply_text = result.get("content", "") if isinstance(result, dict) else str(result)

        return {"reply": reply_text}
    except Exception as exc:
        # Surface errors to the client in a simple way
        raise HTTPException(status_code=500, detail=f"Chat error: {type(exc).__name__}: {exc}")
