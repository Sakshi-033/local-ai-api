from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class NoteIn(BaseModel):
    """Schema for creating a new note."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=1, max_length=200, description="Title of the note")
    content: str = Field(..., min_length=1, description="Body content of the note")


class NoteUpdate(BaseModel):
    """Schema for partially updating an existing note."""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Updated title of the note",
    )
    content: str | None = Field(
        default=None,
        min_length=1,
        description="Updated body content of the note",
    )

    @model_validator(mode="after")
    def check_at_least_one_field(self) -> "NoteUpdate":
        if self.title is None and self.content is None:
            raise ValueError("At least one of 'title' or 'content' must be provided.")
        return self


class AIQuestionIn(BaseModel):
    """Schema for submitting a question to the local AI model."""

    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Question to ask the local Ollama model",
    )


class ChatHistoryOut(BaseModel):
    """Schema for returning a persisted AI question and answer."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    answer: str
    created_at: datetime
