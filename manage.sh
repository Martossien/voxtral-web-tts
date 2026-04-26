#!/bin/bash
# Script de gestion du service Voxtral Web TTS
# Usage: ./manage.sh {start|stop|restart|status|logs|enable|disable|test}

set -e

SERVICE_NAME="voxtral-web"

show_help() {
    echo "Voxtral Web TTS - Script de gestion"
    echo ""
    echo "Usage: $0 {commande}"
    echo ""
    echo "Commandes:"
    echo "  start      Démarrer le service"
    echo "  stop       Arrêter le service"
    echo "  restart    Redémarrer le service"
    echo "  status     Voir le statut du service"
    echo "  logs       Voir les logs en temps réel"
    echo "  enable     Activer le démarrage automatique"
    echo "  disable    Désactiver le démarrage automatique"
    echo "  test       Tester l'API (healthcheck)"
    echo "  test-2gpu  Tester 2 jobs simultanés sur les 2 GPUs"
    echo ""
}

case "${1:-}" in
    start)
        echo "🚀 Démarrage de $SERVICE_NAME..."
        systemctl start $SERVICE_NAME
        sleep 2
        systemctl status $SERVICE_NAME --no-pager
        echo ""
        echo "✓ Service démarré sur http://localhost:6060"
        ;;
        
    stop)
        echo "🛑 Arrêt de $SERVICE_NAME..."
        systemctl stop $SERVICE_NAME
        echo "✓ Service arrêté"
        ;;
        
    restart)
        echo "🔄 Redémarrage de $SERVICE_NAME..."
        systemctl restart $SERVICE_NAME
        sleep 2
        systemctl status $SERVICE_NAME --no-pager
        echo ""
        echo "✓ Service redémarré"
        ;;
        
    status)
        echo "📊 Statut de $SERVICE_NAME:"
        systemctl status $SERVICE_NAME --no-pager
        echo ""
        echo "📈 GPUs disponibles:"
        nvidia-smi --query-gpu=index,name,memory.used,memory.total --format=csv,noheader 2>/dev/null || echo "nvidia-smi non disponible"
        ;;
        
    logs)
        echo "📜 Logs de $SERVICE_NAME (Ctrl+C pour quitter):"
        journalctl -u $SERVICE_NAME -f
        ;;
        
    enable)
        echo "✅ Activation du démarrage automatique..."
        systemctl enable $SERVICE_NAME
        echo "✓ Le service démarrera automatiquement au boot"
        ;;
        
    disable)
        echo "❌ Désactivation du démarrage automatique..."
        systemctl disable $SERVICE_NAME
        echo "✓ Le service ne démarrera plus automatiquement"
        ;;
        
    test)
        echo "🧪 Test de l'API..."
        if curl -s http://localhost:6060/healthz > /dev/null 2>&1; then
            echo "✓ API répond correctement"
            curl -s http://localhost:6060/healthz | python3 -m json.tool 2>/dev/null || curl -s http://localhost:6060/healthz
        else
            echo "✗ API ne répond pas (vérifiez que le service est démarré)"
            exit 1
        fi
        ;;
        
    test-2gpu)
        echo "🎙️ Test de 2 générations simultanées sur les 2 GPUs..."
        echo ""
        echo "État initial des GPUs:"
        nvidia-smi --query-gpu=index,name,memory.used,utilization.gpu --format=csv,noheader
        echo ""
        
        echo "Soumission job 1..."
        JOB1=$(curl -s -X POST http://localhost:6060/api/tts \
            -H "Content-Type: application/json" \
            -d '{"text": "Premier test de synthèse vocale en français avec le modèle Voxtral."}' \
            | python3 -c "import sys,json; print(json.load(sys.stdin)['job_id'])" 2>/dev/null || echo "ERREUR")
        echo "  Job 1: $JOB1"
        
        sleep 1
        
        echo "Soumission job 2..."
        JOB2=$(curl -s -X POST http://localhost:6060/api/tts \
            -H "Content-Type: application/json" \
            -d '{"text": "Deuxième test simultané pour vérifier la distribution sur les deux GPU."}' \
            | python3 -c "import sys,json; print(json.load(sys.stdin)['job_id'])" 2>/dev/null || echo "ERREUR")
        echo "  Job 2: $JOB2"
        
        echo ""
        echo "État des GPUs après soumission:"
        nvidia-smi --query-gpu=index,name,memory.used,utilization.gpu --format=csv,noheader
        echo ""
        echo "Les jobs sont en cours... (Ctrl+C pour interrompre le suivi)"
        echo "Les résultats seront disponibles dans 30-60 secondes."
        
        # Attendre la completion
        for i in {1..60}; do
            sleep 2
            STATUS1=$(curl -s http://localhost:6060/api/jobs/$JOB1 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','unknown'))" 2>/dev/null || echo "unknown")
            STATUS2=$(curl -s http://localhost:6060/api/jobs/$JOB2 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status','unknown'))" 2>/dev/null || echo "unknown")
            
            if [ "$STATUS1" = "completed" ] && [ "$STATUS2" = "completed" ]; then
                echo ""
                echo "✓ Les 2 jobs sont terminés !"
                echo ""
                echo "Résultats:"
                curl -s http://localhost:6060/api/jobs/$JOB1 | python3 -m json.tool 2>/dev/null | grep -E "(job_id|status|gpu_id|processing_time)" || echo "  Job 1: $STATUS1"
                curl -s http://localhost:6060/api/jobs/$JOB2 | python3 -m json.tool 2>/dev/null | grep -E "(job_id|status|gpu_id|processing_time)" || echo "  Job 2: $STATUS2"
                break
            fi
            
            echo -n "."
        done
        echo ""
        ;;
        
    *)
        show_help
        exit 1
        ;;
esac
