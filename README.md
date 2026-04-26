# Voxtral Web TTS — Démo

Mini-serveur web de démonstration pour tester le modèle **Voxtral-4B-TTS** de [Mistral AI](https://mistral.ai/). Une API REST + interface HTML légère autour du moteur d'inférence C. **Ceci n'est pas un projet de production**, juste une démo pour explorer les capacités TTS du modèle.

> Ce projet est un simple wrapper web. Tout le travail d'inférence est réalisé par [**voxtral-tts.c**](https://github.com/mudler/voxtral-tts.c) — un moteur TTS en C pur, sans dépendances, écrit par [**Ettore Di Giacinto (mudler)**](https://github.com/mudler) et basé sur [**voxtral.c**](https://github.com/antirez/voxtral.c) de [**Salvatore Sanfilippo (antirez)**](https://github.com/antirez).
>
> Un immense merci à ces deux auteurs pour leur travail exceptionnel qui rend ce projet possible.

## Fonctionnement

```
Client HTTP ──► FastAPI (port 6060) ──► subprocess ──► voxtral_tts (C/CUDA)
                   │                                      │
                   ▼                                      ▼
            templates/index.html                   24kHz WAV
```

## Démarrage rapide

```bash
# Installer les dépendances
pip install -r requirements.txt

# Démarrer (dev)
cd app && python -m uvicorn main:app --host 0.0.0.0 --port 6060

# Ou via systemd
sudo cp services/voxtral-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start voxtral-web
```

## Configuration

Tous les paramètres sont configurables via variables d'environnement :

| Variable | Défaut | Description |
|----------|--------|-------------|
| `VOXTRAL_BINARY` | `../voxtral-tts-c/voxtral_tts` | Chemin du binaire TTS |
| `VOXTRAL_MODEL_DIR` | `../voxtral-tts-c/voxtral-tts-model` | Dossier du modèle |
| `VOXTRAL_VOICE` | `fr_female` | Voix à utiliser |
| `VOXTRAL_PORT` | `6060` | Port d'écoute |
| `VOXTRAL_GPU_DEVICES` | `0,1` | GPUs disponibles |
| `VOXTRAL_GPU_MODE` | `round-robin` | Stratégie GPU |
| `VOXTRAL_MAX_CONCURRENT_JOBS` | `2` | Jobs simultanés max |
| `VOXTRAL_JOB_TIMEOUT` | `300` | Timeout par job (secondes) |
| `VOXTRAL_MAX_TEXT_LENGTH` | `2000` | Caractères max par requête |

## API

| Endpoint | Méthode | Description |
|----------|---------|-------------|
| `/` | GET | Interface web |
| `/healthz` | GET | Health check |
| `/api/tts` | POST | Créer un job TTS |
| `/api/jobs/{id}` | GET | Statut d'un job |
| `/api/jobs/{id}/download` | GET | Télécharger le WAV |
| `/api/status` | GET | Statut système (queue, GPUs) |

### Exemple

```bash
# Créer un job
curl -X POST http://localhost:6060/api/tts \
  -H "Content-Type: application/json" \
  -d '{"text": "Bonjour le monde"}'

# Polling du statut
curl http://localhost:6060/api/jobs/{job_id}

# Télécharger l'audio
curl -O http://localhost:6060/api/jobs/{job_id}/download
```

## Prérequis

- **voxtral-tts.c** compilé et fonctionnel (modèle téléchargé)
- GPU NVIDIA avec CUDA (RTX 3090/4090/5090 ou A100/H100)
- Python 3.11+

## License

MIT — voir [LICENSE](LICENSE)

Les poids du modèle Voxtral-4B-TTS sont sous [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) par Mistral AI.

## Remerciements

- [**voxtral-tts.c**](https://github.com/mudler/voxtral-tts.c) par **Ettore Di Giacinto (mudler)** — le moteur d'inférence C qui fait tout le travail
- [**voxtral.c**](https://github.com/antirez/voxtral.c) par **Salvatore Sanfilippo (antirez)** — l'inspiration et la base architecturale
- [**Mistral AI**](https://mistral.ai/) — pour le modèle Voxtral-4B-TTS et `mistral_common`
- [**vLLM-Omni**](https://github.com/vllm-project/vllm-omni) — pour l'implémentation de référence du pipeline TTS
