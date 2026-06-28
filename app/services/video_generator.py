import os
import logging
import urllib.request
import urllib.parse
import ffmpeg
from sqlalchemy.orm import Session
from openai import OpenAI
import google.generativeai as genai
from gtts import gTTS
from tenacity import retry, stop_after_attempt, wait_exponential

from app import models

logger = logging.getLogger(__name__)

# Initialize OpenAI Client (optional if not using openai)
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY")) if os.getenv("OPENAI_API_KEY") else None

# Initialize Gemini Client
if os.getenv("GEMINI_API_KEY"):
    genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Standard retry strategy for network calls
api_retry = retry(
    stop=stop_after_attempt(2), 
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True
)

# ---- OPENAI PROVIDER FUNCTIONS ----
@api_retry
def generate_script_openai(query: str) -> str:
    logger.info(f"[OpenAI] Generating script for query: {query}")
    prompt = (
        f"You are a chemistry teacher. Explain the concept '{query}' in a very "
        "simple, engaging way for beginners. The explanation should be concise, "
        "taking no more than 15-20 seconds to read aloud (about 3-4 sentences)."
    )
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a helpful chemistry educator."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=150,
        temperature=0.7
    )
    script = response.choices[0].message.content.strip()
    if not script or len(script) < 10:
        raise ValueError("Generated script is too short or empty")
    return script

@api_retry
def generate_audio_openai(script: str, audio_path: str):
    logger.info("[OpenAI] Generating audio using tts-1...")
    response = client.audio.speech.create(
        model="tts-1",
        voice="alloy",
        input=script
    )
    response.stream_to_file(audio_path)
    if not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
        raise ValueError(f"Failed to generate valid audio file at {audio_path}")

@api_retry
def generate_image_openai(script: str, image_path: str):
    logger.info("[OpenAI] Generating image using dall-e-3...")
    prompt = (
        "A highly engaging, educational, and clean illustration explaining "
        "the following chemistry concept. Make it look like a modern "
        "infographic or textbook illustration. Concept: " + script
    )
    response = client.images.generate(
        model="dall-e-3",
        prompt=prompt[:1000],
        size="1024x1024",
        quality="standard",
        n=1,
    )
    urllib.request.urlretrieve(response.data[0].url, image_path)
    if not os.path.exists(image_path) or os.path.getsize(image_path) == 0:
        raise ValueError(f"Failed to download valid image file at {image_path}")

# ---- GEMINI (FREE) PROVIDER FUNCTIONS ----
@api_retry
def generate_script_gemini(query: str) -> str:
    logger.info(f"[Gemini] Generating script for query: {query}")
    gemini_model_name = os.getenv("GEMINI_MODEL", "gemini-3.1-pro-preview")
    model = genai.GenerativeModel(gemini_model_name)
    prompt = (
        f"You are a helpful chemistry educator. Explain the concept '{query}' in a very "
        "simple, engaging way for beginners. The explanation should be concise, "
        "taking no more than 15-20 seconds to read aloud (about 3-4 sentences)."
    )
    response = model.generate_content(prompt)
    script = response.text.strip()
    if not script or len(script) < 10:
        raise ValueError("Generated script is too short or empty")
    return script

@api_retry
def generate_audio_gtts(script: str, audio_path: str):
    logger.info("[gTTS] Generating audio...")
    tts = gTTS(text=script, lang='en', slow=False)
    tts.save(audio_path)
    if not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
        raise ValueError(f"Failed to generate valid audio file at {audio_path}")

@api_retry
def generate_image_pollinations(script: str, image_path: str):
    logger.info("[Pollinations.ai] Generating image...")
    prompt = (
        "A highly engaging, educational, and clean illustration explaining "
        "the following chemistry concept. Make it look like a modern "
        "infographic or textbook illustration. Concept: " + script
    )
    encoded_prompt = urllib.parse.quote(prompt[:1000])
    image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024&nologo=true"
    
    # Add a User-Agent to avoid 403 Forbidden on some downloads
    req = urllib.request.Request(image_url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as response, open(image_path, 'wb') as out_file:
        out_file.write(response.read())
    
    if not os.path.exists(image_path) or os.path.getsize(image_path) == 0:
        raise ValueError(f"Failed to download valid image file at {image_path}")

# ---- COMMON PIPELINE ----
def stitch_video(image_path: str, audio_path: str, output_path: str):
    logger.info("Stitching video with ffmpeg...")
    input_video = ffmpeg.input(image_path, loop=1, framerate=1)
    input_audio = ffmpeg.input(audio_path)
    (
        ffmpeg
        .output(
            input_video, 
            input_audio, 
            output_path, 
            vcodec='libx264', 
            acodec='aac', 
            strict='experimental',
            shortest=None, 
            pix_fmt='yuv420p'
        )
        .overwrite_output()
        .run(quiet=True)
    )

def process_video_generation_task(job_id: str, query: str, db: Session):
    db_job = db.query(models.VideoJob).filter(models.VideoJob.id == job_id).first()
    if not db_job:
        logger.error(f"Job {job_id} not found in database.")
        return

    db_job.status = models.JobStatus.PROCESSING
    db.commit()

    os.makedirs("artifacts", exist_ok=True)
    audio_path = os.path.join("artifacts", f"{job_id}.mp3")
    image_path = os.path.join("artifacts", f"{job_id}.png")
    video_path = os.path.join("artifacts", f"{job_id}.mp4")

    provider = os.getenv("AI_PROVIDER", "openai").lower()
    
    try:
        if provider == "gemini":
            try:
                logger.info("Attempting Gemini pipeline...")
                script = generate_script_gemini(query)
                generate_audio_gtts(script, audio_path)
                generate_image_pollinations(script, image_path)
            except Exception as e:
                logger.warning(f"Gemini pipeline failed: {e}. Falling back to OpenAI...")
                if os.getenv("OPENAI_API_KEY"):
                    script = generate_script_openai(query)
                    generate_audio_openai(script, audio_path)
                    generate_image_openai(script, image_path)
                else:
                    raise e
        else: # default to openai
            try:
                logger.info("Attempting OpenAI pipeline...")
                script = generate_script_openai(query)
                generate_audio_openai(script, audio_path)
                generate_image_openai(script, image_path)
            except Exception as e:
                logger.warning(f"OpenAI pipeline failed: {e}. Falling back to Gemini...")
                if os.getenv("GEMINI_API_KEY"):
                    script = generate_script_gemini(query)
                    generate_audio_gtts(script, audio_path)
                    generate_image_pollinations(script, image_path)
                else:
                    raise e
        
        stitch_video(image_path, audio_path, video_path)

        db_job.status = models.JobStatus.COMPLETED
        db_job.video_path = video_path
        logger.info(f"Job {job_id} completed successfully.")
        
    except Exception as e:
        logger.error(f"Job {job_id} failed with error: {e}")
        db_job.status = models.JobStatus.FAILED
        db_job.error_message = str(e)
    
    finally:
        if os.path.exists(audio_path):
            os.remove(audio_path)
        if os.path.exists(image_path):
            os.remove(image_path)
            
        db.commit()
