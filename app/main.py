"""
Voxtral Web TTS - Service API FastAPI.
Service web léger pour la synthèse vocale via voxtral-tts.c.
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import (
    STATIC_DIR, TEMPLATE_DIR, GENERATED_DIR, LOG_FILE,
    HOST, PORT, DEFAULT_VOICE, REQUIRED_PATHS
)
from models import TTSRequest, TTSResponse, JobStatusResponse, HealthResponse, JobStatus
from job_manager import job_manager

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gestion du cycle de vie de l'application."""
    logger.info("=== Démarrage Voxtral Web TTS ===")
    logger.info(f"Voix par défaut: {DEFAULT_VOICE}")
    logger.info(f"Dossier génération: {GENERATED_DIR}")
    for name, path in REQUIRED_PATHS.items():
        if not Path(path).exists():
            logger.error("Chemin requis absent: %s = %s", name, path)
            raise FileNotFoundError(f"Chemin requis absent: {name} = {path}")
    await job_manager.start()
    yield
    logger.info("=== Arrêt Voxtral Web TTS ===")
    await job_manager.stop()


app = FastAPI(
    title="Voxtral Web TTS",
    description="Service de synthèse vocale via voxtral-tts.c",
    version="1.0.0",
    lifespan=lifespan
)

# Mount des fichiers statiques
templates = Jinja2Templates(directory=TEMPLATE_DIR)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Page principale avec interface utilisateur."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/healthz", response_model=HealthResponse)
async def health_check():
    """Endpoint de healthcheck pour monitoring et systemd."""
    status = job_manager.get_status()
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        queue_size=status["pending"],
        is_processing=status["is_processing"],
        voice=DEFAULT_VOICE
    )


@app.post("/api/tts", response_model=TTSResponse)
async def create_tts(request: TTSRequest):
    """
    Crée un nouveau job de synthèse vocale.
    La voix est forcée à fr_female côté serveur.
    """
    try:
        job = job_manager.submit_job(request.text)
        
        return TTSResponse(
            job_id=job.job_id,
            status=JobStatus.PENDING,
            message="Job soumis avec succès"
        )
    
    except Exception as e:
        logger.exception("Erreur création job")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """Récupère le statut d'un job."""
    job = job_manager.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job non trouvé")
    
    return JobStatusResponse(**job.to_dict())


@app.get("/api/jobs/{job_id}/download")
async def download_audio(job_id: str):
    """
    Télécharge le fichier audio généré.
    Vérifie que le job existe et est terminé.
    """
    job = job_manager.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job non trouvé")
    
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(
            status_code=400, 
            detail=f"Job non terminé (statut: {job.status.value})"
        )
    
    if not job.output_file or not job.output_file.exists():
        raise HTTPException(status_code=404, detail="Fichier audio non trouvé")
    
    return FileResponse(
        path=job.output_file,
        media_type="audio/wav",
        filename=f"voxtral_{job_id}.wav"
    )


@app.get("/api/status")
async def get_system_status():
    """Statut global du système."""
    return job_manager.get_status()


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Gestionnaire global d'erreurs."""
    logger.exception("Erreur non gérée")
    return JSONResponse(
        status_code=500,
        content={"detail": "Erreur interne du serveur"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
