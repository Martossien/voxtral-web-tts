"""
Configuration du service Voxtral Web TTS.
Variables configurables via environnement, fallback sur valeurs par défaut.
"""

import os
from pathlib import Path

# Chemins de base — BASE_DIR par défaut = parent du dossier app/
_APP_DIR = Path(__file__).resolve().parent
BASE_DIR = Path(os.environ.get("VOXTRAL_BASE_DIR", str(_APP_DIR.parent)))
APP_DIR = BASE_DIR / "app"
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
GENERATED_DIR = Path(os.environ.get("VOXTRAL_GENERATED_DIR", str(BASE_DIR / "generated")))
LOGS_DIR = Path(os.environ.get("VOXTRAL_LOGS_DIR", str(BASE_DIR / "logs")))

# Configuration Voxtral TTS — chemins obligatoires passés en env ou fallback documenté
VOXTRAL_BINARY = os.environ.get(
    "VOXTRAL_BINARY",
    str(BASE_DIR.parent / "voxtral-tts-c" / "voxtral_tts"),
)
MODEL_DIR = os.environ.get(
    "VOXTRAL_MODEL_DIR",
    str(BASE_DIR.parent / "voxtral-tts-c" / "voxtral-tts-model"),
)
DEFAULT_VOICE = os.environ.get("VOXTRAL_VOICE", "fr_female")

# Configuration serveur
HOST = os.environ.get("VOXTRAL_HOST", "0.0.0.0")
PORT = int(os.environ.get("VOXTRAL_PORT", "6060"))

# Limites
MAX_TEXT_LENGTH = int(os.environ.get("VOXTRAL_MAX_TEXT_LENGTH", "2000"))
MIN_TEXT_LENGTH = 1
MAX_CONCURRENT_JOBS = int(os.environ.get("VOXTRAL_MAX_CONCURRENT_JOBS", "2"))
JOB_TIMEOUT = int(os.environ.get("VOXTRAL_JOB_TIMEOUT", "300"))

# Gestion des fichiers
MAX_FILE_AGE_HOURS = int(os.environ.get("VOXTRAL_MAX_FILE_AGE_HOURS", "24"))
MAX_GENERATED_FILES = int(os.environ.get("VOXTRAL_MAX_GENERATED_FILES", "100"))

# Logging
LOG_LEVEL = os.environ.get("VOXTRAL_LOG_LEVEL", "INFO")
LOG_FILE = LOGS_DIR / "voxtral-web.log"

# Configuration GPU
GPU_MODE = os.environ.get("VOXTRAL_GPU_MODE", "round-robin")

# Liste des GPUs disponibles (séparés par virgule, ex: "0,1,2")
_gpu_devices_raw = os.environ.get("VOXTRAL_GPU_DEVICES", "0,1")
GPU_DEVICES = [int(g.strip()) for g in _gpu_devices_raw.split(",") if g.strip()]

# Vérification des chemins critiques au démarrage
REQUIRED_PATHS = {
    "binary": VOXTRAL_BINARY,
    "model": MODEL_DIR,
    "generated": GENERATED_DIR,
}
