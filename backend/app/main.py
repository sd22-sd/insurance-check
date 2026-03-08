from fastapi import FastAPI
from app.api.audio_ws import router as audio_router
from app.api.upload_video import router as upload_router
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

app.include_router(audio_router)
app.include_router(upload_router)