from fastapi import Depends, FastAPI, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import (
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
    ask_ollama,
)
from app.database import Base, engine, get_db
from app.models import ChatHistory, Note
from app.schemas import AIQuestionIn, ChatHistoryOut, NoteIn

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Local AI-Powered CRUD API")


class HealthResponse(BaseModel):
    """Schema for the health check endpoint response."""

    status: str


class NoteOut(BaseModel):
    """Schema for returning a note from the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str


def _get_note_or_404(note_id: int, db: Session) -> Note:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )
    return note


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service health status."""
    return HealthResponse(status="ok")


@app.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteIn, db: Session = Depends(get_db)) -> Note:
    """Create a new note."""
    note = Note(title=payload.title, content=payload.content)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@app.get("/notes", response_model=list[NoteOut])
def list_notes(db: Session = Depends(get_db)) -> list[Note]:
    """Retrieve all notes."""
    return list(db.scalars(select(Note).order_by(Note.id)).all())


@app.get("/notes/{note_id}", response_model=NoteOut)
def get_note(note_id: int, db: Session = Depends(get_db)) -> Note:
    """Retrieve a single note by ID."""
    return _get_note_or_404(note_id, db)


@app.put("/notes/{note_id}", response_model=NoteOut)
def update_note(
    note_id: int,
    payload: NoteIn,
    db: Session = Depends(get_db),
) -> Note:
    """Replace both title and content of an existing note."""
    note = _get_note_or_404(note_id, db)
    note.title = payload.title
    note.content = payload.content
    db.commit()
    db.refresh(note)
    return note


@app.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete an existing note by ID."""
    note = _get_note_or_404(note_id, db)
    db.delete(note)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/ai/ask", response_model=ChatHistoryOut)
def ask_ai(payload: AIQuestionIn, db: Session = Depends(get_db)) -> ChatHistory:
    """Send a question to Ollama, persist the exchange, and return the result."""
    try:
        answer = ask_ollama(payload.question)
    except OllamaUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except OllamaTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except OllamaResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    entry = ChatHistory(question=payload.question, answer=answer)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@app.get("/ai/history", response_model=list[ChatHistoryOut])
def get_ai_history(db: Session = Depends(get_db)) -> list[ChatHistory]:
    """Retrieve stored AI questions and answers ordered newest first."""
    return list(
        db.scalars(
            select(ChatHistory).order_by(
                ChatHistory.created_at.desc(),
                ChatHistory.id.desc(),
            )
        ).all()
    )
