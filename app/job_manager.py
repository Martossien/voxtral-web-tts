"""
Gestionnaire de jobs multi-GPU avec parallélisme.
Supporte jusqu'à len(GPU_DEVICES) jobs simultanés sur GPUs différents.
"""

import asyncio
import logging
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Set
import threading
import os

from config import (
    VOXTRAL_BINARY, MODEL_DIR, DEFAULT_VOICE, GENERATED_DIR,
    JOB_TIMEOUT, MAX_TEXT_LENGTH, GPU_MODE, GPU_DEVICES
)
from models import JobStatus

logger = logging.getLogger(__name__)


class GPUManager:
    """
    Gestionnaire de pool GPU.
    Alloue dynamiquement les GPUs disponibles.
    """
    
    def __init__(self, devices: list = None):
        self.devices = devices or [0]
        self._available = set(self.devices)  # GPUs libres
        self._in_use: Dict[str, int] = {}     # job_id -> gpu_id
        self._lock = threading.Lock()
        logger.info(f"GPUManager: {len(self.devices)} GPUs ({self.devices})")
    
    def acquire_gpu(self, job_id: str) -> Optional[int]:
        """
        Acquiert un GPU disponible.
        Retourne None si tous les GPUs sont occupés.
        """
        with self._lock:
            if self._available:
                gpu_id = self._available.pop()
                self._in_use[job_id] = gpu_id
                logger.info(f"GPU {gpu_id} alloué au job {job_id}")
                return gpu_id
            return None
    
    def release_gpu(self, job_id: str):
        """Libère le GPU associé au job."""
        with self._lock:
            if job_id in self._in_use:
                gpu_id = self._in_use.pop(job_id)
                self._available.add(gpu_id)
                logger.info(f"GPU {gpu_id} libéré (job {job_id})")
    
    def get_gpu_for_job(self, job_id: str) -> Optional[int]:
        """Retourne le GPU utilisé par un job."""
        return self._in_use.get(job_id)
    
    def available_count(self) -> int:
        """Nombre de GPUs disponibles."""
        with self._lock:
            return len(self._available)
    
    def busy_count(self) -> int:
        """Nombre de GPUs occupés."""
        with self._lock:
            return len(self._in_use)


class TTSJob:
    """Représentation d'un job de synthèse vocale."""
    
    def __init__(self, text: str):
        self.job_id = str(uuid.uuid4())
        self.text = text[:MAX_TEXT_LENGTH]
        self.status = JobStatus.PENDING
        self.voice = DEFAULT_VOICE
        self.gpu_id: Optional[int] = None
        self.created_at = datetime.utcnow()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.processing_time: Optional[float] = None
        self.error_message: Optional[str] = None
        self.output_file: Optional[Path] = None
    
    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "status": self.status.value,
            "text": self.text[:100] + "..." if len(self.text) > 100 else self.text,
            "voice": self.voice,
            "gpu_id": self.gpu_id,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "processing_time_seconds": self.processing_time,
            "error_message": self.error_message,
            "download_url": f"/api/jobs/{self.job_id}/download" if self.status == JobStatus.COMPLETED else None
        }


class JobManager:
    """
    Gestionnaire multi-jobs avec pool GPU.
    Supporte jusqu'à len(GPU_DEVICES) jobs simultanés sur GPUs différents.
    """
    
    def __init__(self):
        self._jobs: Dict[str, TTSJob] = {}
        self._pending: asyncio.Queue = asyncio.Queue()
        self._lock = threading.Lock()
        self._gpu_manager = GPUManager(devices=GPU_DEVICES)
        self._queue_task = None
        
        GENERATED_DIR.mkdir(parents=True, exist_ok=True)
        max_concurrency = len(GPU_DEVICES)
        logger.info(f"JobManager initialisé - Max concurrent: {max_concurrency}")
    
    async def start(self):
        """Démarre le worker de file d'attente (appelé depuis le lifespan FastAPI)."""
        loop = asyncio.get_running_loop()
        self._queue_task = loop.create_task(self._queue_worker())
        logger.info("JobManager: queue_worker démarré")
    
    async def stop(self):
        """Arrêt propre du worker (appelé depuis le lifespan FastAPI)."""
        if self._queue_task:
            self._queue_task.cancel()
            try:
                await self._queue_task
            except asyncio.CancelledError:
                pass
            self._queue_task = None
            logger.info("JobManager: queue_worker arrêté")
    
    def submit_job(self, text: str) -> TTSJob:
        """Soumet un nouveau job."""
        with self._lock:
            job = TTSJob(text)
            self._jobs[job.job_id] = job
        
        logger.info(f"Job {job.job_id} soumis")
        
        gpu_id = self._gpu_manager.acquire_gpu(job.job_id)
        if gpu_id is not None:
            asyncio.create_task(self._process_job(job.job_id, gpu_id))
        else:
            asyncio.create_task(self._pending.put(job.job_id))
            logger.info(f"Job {job.job_id} en attente (GPUs occupes)")
        
        return job
    
    async def _queue_worker(self):
        """
        Worker qui traite la file d'attente.
        Démarrage des jobs en attente quand un GPU se libère.
        """
        while True:
            try:
                job_id = await self._pending.get()
                
                with self._lock:
                    if job_id not in self._jobs:
                        continue
                
                # Attend qu'un GPU soit disponible
                while self._gpu_manager.available_count() == 0:
                    await asyncio.sleep(0.5)
                
                gpu_id = self._gpu_manager.acquire_gpu(job_id)
                if gpu_id is not None:
                    asyncio.create_task(self._process_job(job_id, gpu_id))
                else:
                    # Remet en file si échec d'acquisition
                    await self._pending.put(job_id)
                    await asyncio.sleep(1)
                    
            except Exception as e:
                logger.exception("Erreur worker file d'attente")
                await asyncio.sleep(1)
    
    async def _process_job(self, job_id: str, gpu_id: int):
        """Traite un job sur le GPU spécifié."""
        with self._lock:
            if job_id not in self._jobs:
                self._gpu_manager.release_gpu(job_id)
                return
            
            job = self._jobs[job_id]
            job.gpu_id = gpu_id
            job.status = JobStatus.PROCESSING
            job.started_at = datetime.utcnow()
        
        logger.info(f"Traitement job {job_id} sur GPU {gpu_id}")
        
        try:
            safe_id = job_id.replace('-', '')
            output_file = GENERATED_DIR / f"voxtral_{safe_id}.wav"
            
            cmd = [
                VOXTRAL_BINARY,
                "-d", str(MODEL_DIR),
                "-v", DEFAULT_VOICE,
                "-o", str(output_file),
                job.text
            ]
            
            # Environnement avec GPU spécifique
            env = {**os.environ, "VOXTRAL_GPU_ID": str(gpu_id)}
            
            logger.info(f"Commande [GPU{gpu_id}]: {' '.join(cmd)}")
            
            start_time = datetime.utcnow()
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=JOB_TIMEOUT
                )
                
                end_time = datetime.utcnow()
                
                if process.returncode == 0 and output_file.exists():
                    with self._lock:
                        job.output_file = output_file
                        job.status = JobStatus.COMPLETED
                        job.processing_time = (end_time - start_time).total_seconds()
                    logger.info(f"Job {job_id} terminé en {job.processing_time:.2f}s [GPU{gpu_id}]")
                else:
                    with self._lock:
                        job.status = JobStatus.ERROR
                        job.error_message = stderr.decode('utf-8', errors='replace')[-500:]
                    logger.error(f"Job {job_id} échoué [GPU{gpu_id}]")
                    
            except asyncio.TimeoutError:
                process.kill()
                with self._lock:
                    job.status = JobStatus.ERROR
                    job.error_message = f"Timeout après {JOB_TIMEOUT}s"
                logger.error(f"Job {job_id} timeout [GPU{gpu_id}]")
                
        except Exception as e:
            with self._lock:
                job.status = JobStatus.ERROR
                job.error_message = str(e)
            logger.exception(f"Erreur job {job_id}")
        
        finally:
            with self._lock:
                job.completed_at = datetime.utcnow()
            self._gpu_manager.release_gpu(job_id)
            self._cleanup_old_jobs()
    
    def _cleanup_old_jobs(self):
        """Nettoie les vieux jobs."""
        with self._lock:
            sorted_jobs = sorted(
                self._jobs.items(),
                key=lambda x: x[1].created_at,
                reverse=True
            )
            
            if len(sorted_jobs) > 50:
                for job_id, job in sorted_jobs[50:]:
                    if job.output_file and job.output_file.exists():
                        try:
                            job.output_file.unlink()
                        except Exception:
                            pass
                    del self._jobs[job_id]
    
    def get_job(self, job_id: str) -> Optional[TTSJob]:
        """Récupère un job."""
        with self._lock:
            return self._jobs.get(job_id)
    
    def get_status(self) -> dict:
        """Statut global."""
        with self._lock:
            return {
                "total_jobs": len(self._jobs),
                "pending": self._pending.qsize(),
                "processing": self._gpu_manager.busy_count(),
                "available_gpus": self._gpu_manager.available_count(),
                "is_processing": self._gpu_manager.busy_count() > 0,
            }


# Singleton
job_manager = JobManager()
