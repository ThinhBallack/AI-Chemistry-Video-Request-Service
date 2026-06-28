from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional
from app.models.video_job import JobStatus

ALLOWED_QUERIES = [
    "how does the ph scale work?",
    "why do atoms form covalent bonds?",
    "what is the difference between ionic and covalent bonding?"
]

class JobCreate(BaseModel):
    query: str = Field(
        ..., 
        description="The chemistry question to generate a video for. Required scope includes: 'How does the pH scale work?', 'Why do atoms form covalent bonds?', or 'What is the difference between ionic and covalent bonding?'",
        example="How does the pH scale work?"
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        clean_v = v.strip().lower()
        if clean_v not in ALLOWED_QUERIES:
            raise ValueError(
                f"Query not supported. Must be one of: {', '.join(ALLOWED_QUERIES)}"
            )
        return v

class JobResponse(BaseModel):
    id: str = Field(..., description="Unique identifier for the video generation job")
    query: str = Field(..., description="The original chemistry query submitted by the learner")
    status: JobStatus = Field(..., description="Current status of the video generation job")
    video_path: Optional[str] = Field(None, description="Local path or URL to the generated video artifact")
    error_message: Optional[str] = Field(None, description="Detailed error message if the generation failed")
    created_at: datetime = Field(..., description="Timestamp when the job was created")
    updated_at: datetime = Field(..., description="Timestamp when the job was last updated")

    class Config:
        from_attributes = True