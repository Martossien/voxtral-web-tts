"""
Modèles de données Pydantic pour l'API.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator
import re


class JobStatus(str, Enum):
    """Statuts possibles d'un job de synthèse vocale."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"


class TTSRequest(BaseModel):
    """Requête de synthèse vocale."""
    text: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Texte à synthétiser en français"
    )
    
    @field_validator('text')
    @classmethod
    def validate_text(cls, v: str) -> str:
        """Nettoie et valide le texte."""
        # Nettoyage basique
        v = v.strip()
        
        # Vérification longueur minimale après nettoyage
        if len(v) < 1:
            raise ValueError("Le texte ne peut pas être vide")
        
        # Vérification des caractères dangereux
        if re.search(r'[<>]|\.\.|\|\||&&|`', v):
            raise ValueError("Caractères interdits détectés")
        
        return v


class TTSResponse(BaseModel):
    """Réponse après soumission d'un job."""
    job_id: str = Field(..., description="Identifiant unique du job")
    status: JobStatus = Field(..., description="Statut initial")
    message: str = Field(..., description="Message de confirmation")


class JobStatusResponse(BaseModel):
    """Statut détaillé d'un job."""
    model_config = {"json_encoders": {datetime: lambda v: v.isoformat()}}
    
    job_id: str
    status: JobStatus
    text: str = Field(..., description="Texte demandé (tronqué si long)")
    voice: str = Field(default="fr_female", description="Voix utilisée")
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    processing_time_seconds: Optional[float] = None
    error_message: Optional[str] = None
    download_url: Optional[str] = None


class HealthResponse(BaseModel):
    """Réponse du healthcheck."""
    status: str = "healthy"
    version: str = "1.0.0"
    queue_size: int = Field(description="Nombre de jobs en attente")
    is_processing: bool = Field(description="Un job est-il en cours ?")
    voice: str = "fr_female"
