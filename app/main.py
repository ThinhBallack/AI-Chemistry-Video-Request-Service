from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
import time
import os
import logging
from typing import List

from app import models, schemas
from app.database import engine, get_db
from app.services.video_generator import process_video_generation_task

# Configure logging to see startup events clearly
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- STARTUP LOGIC ---
    logger.info("Initializing database connection...")
    try:
        # Check connection
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        logger.info("Successfully connected to Postgres!")
        
        # Initialize tables safely
        logger.info("Creating database tables if they do not exist...")
        models.Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified.")
    except Exception as e:
        logger.error(f"Failed to connect to database: {e}")
        # Depending on strictness, you might want to raise the error here to stop the app
        
    # Ensure artifacts directory exists for our persistence boundary
    os.makedirs("artifacts", exist_ok=True)
    
    yield # App is running and handling requests here
    
    # --- SHUTDOWN LOGIC ---
    logger.info("Shutting down AI Chemistry Video Request Service...")


app = FastAPI(
    title="AI Chemistry Video Request Service",
    description="Backend API for requesting and retrieving AI-generated chemistry educational videos.",
    version="1.0.0",
    lifespan=lifespan # Attach the lifespan manager
)




@app.post(
    "/jobs", 
    response_model=schemas.JobResponse, 
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit a video generation request",
    tags=["Video Jobs"]
)
def create_video_job(job_in: schemas.JobCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Submit a chemistry concept query to generate an educational video.
    This endpoint returns a job ID immediately while the video is generated asynchronously.
    """
    new_job = models.VideoJob(query=job_in.query)
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    # Dispatch the background task
    background_tasks.add_task(process_video_generation_task, new_job.id, new_job.query, db)

    return new_job


@app.get(
    "/jobs", 
    response_model=List[schemas.JobResponse],
    summary="List all video generation jobs",
    tags=["Video Jobs"]
)
def list_jobs(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    """
    Retrieve a list of all submitted video generation jobs and their current statuses.
    """
    jobs = db.query(models.VideoJob).offset(skip).limit(limit).all()
    return jobs


@app.get(
    "/jobs/{job_id}", 
    response_model=schemas.JobResponse,
    summary="Check the status of a specific job",
    tags=["Video Jobs"]
)
def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """
    Check the current status and metadata of a specific video generation job by its ID.
    """
    job = db.query(models.VideoJob).filter(models.VideoJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get(
    "/jobs/{job_id}/video",
    summary="Retrieve the completed video artifact",
    tags=["Artifacts"]
)
def get_video_artifact(job_id: str, db: Session = Depends(get_db)):
    """
    Download or open the completed video explanation artifact.
    Returns 404 if the job is not found, and 400 if the video is not yet completed.
    """
    job = db.query(models.VideoJob).filter(models.VideoJob.id == job_id).first()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != models.JobStatus.COMPLETED or not job.video_path:
        raise HTTPException(
            status_code=400, 
            detail=f"Video is not ready yet. Current status: {job.status}"
        )
    
    if not os.path.exists(job.video_path):
        raise HTTPException(status_code=404, detail="Video artifact file not found on server")

    return FileResponse(path=job.video_path, media_type="video/mp4", filename=f"{job_id}.mp4")