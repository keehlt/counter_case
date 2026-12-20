import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from app.content import SAMPLE_PITCHES
from app.database.connection import init_db
from app.schemas.game import (
    BluffCallRequest,
    ChallengeRequest,
    EvidenceRequest,
    PitchRequest,
    ReplyRequest,
    StartGameRequest,
)
from app.services.game_service import (
    call_bluff,
    challenge_objection,
    create_game,
    get_game,
    make_report,
    submit_evidence,
    submit_pitch,
    submit_reply,
)


def _api_key():
    key = os.getenv("GROQ_API_KEY", "").strip()
    return key if key and key != "your_groq_api_key_here" else ""


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="CounterCase API", version="0.3.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.getenv("FRONTEND_ORIGIN", "http://localhost:5173"),
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    live = bool(_api_key())
    return {
        "status": "ok",
        "provider": "groq" if live else "not_configured",
        "mode": "live" if live else "demo",
    }


@app.get("/api/sample-pitches")
def sample_pitches():
    return {"samples": SAMPLE_PITCHES}


@app.post("/api/game/start")
def start(payload: StartGameRequest):
    return create_game(payload.player_name)


@app.post("/api/game/{game_id}/pitch")
def pitch(game_id: str, payload: PitchRequest):
    try:
        return submit_pitch(game_id, payload.pitch)
    except KeyError:
        raise HTTPException(404, "Game not found")
    except Exception as exc:
        raise HTTPException(502, f"Could not generate the AI response: {exc}")


@app.post("/api/game/{game_id}/reply")
def reply(game_id: str, payload: ReplyRequest):
    try:
        return submit_reply(game_id, payload.reply)
    except KeyError:
        raise HTTPException(404, "Game not found")
    except Exception as exc:
        raise HTTPException(502, f"Could not generate the AI response: {exc}")


@app.post("/api/game/{game_id}/evidence")
def evidence(game_id: str, payload: EvidenceRequest):
    try:
        return submit_evidence(game_id, payload.claim_id, payload.model_dump())
    except KeyError:
        raise HTTPException(404, "Game or claim not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        raise HTTPException(502, f"Evidence evaluation failed: {exc}")


@app.post("/api/game/{game_id}/challenge")
def challenge(game_id: str, payload: ChallengeRequest):
    try:
        return challenge_objection(game_id, payload.reason)
    except KeyError:
        raise HTTPException(404, "Game not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/game/{game_id}/bluff")
def bluff(game_id: str, payload: BluffCallRequest):
    try:
        return call_bluff(game_id, payload.note)
    except KeyError:
        raise HTTPException(404, "Game not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/game/{game_id}")
def game(game_id: str):
    result = get_game(game_id)
    if not result:
        raise HTTPException(404, "Game not found")
    return result


@app.get("/api/game/{game_id}/claims")
def claims(game_id: str):
    result = get_game(game_id)
    if not result:
        raise HTTPException(404, "Game not found")
    return result["claims"]


@app.get("/api/game/{game_id}/faultline")
def faultline(game_id: str):
    result = get_game(game_id)
    if not result:
        raise HTTPException(404, "Game not found")
    return {"nodes": result["claims"], "edges": result["edges"]}


@app.get("/api/game/{game_id}/report")
def report(game_id: str):
    try:
        return make_report(game_id)
    except KeyError:
        raise HTTPException(404, "Game not found")
