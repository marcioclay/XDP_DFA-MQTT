#!/bin/bash
# ==============================================================================
# Script para esvaziar (zerar o conteúdo) dos arquivos de log, métricas e capturas
# ==============================================================================

# Diretório onde o script está localizado
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Lista de arquivos especificados
ARQUIVOS=(
    "mosquitto.log"
    "latencia_mensagens.csv"
    "mensagens_recebidas.log"
    "metricas_tempo_real_off_legitimo.csv"
    "scheck.pid"
    "monitor_amostragem.pid"
)

echo "[*] Iniciando limpeza dos arquivos em: ${SCRIPT_DIR}"

for arquivo in "${ARQUIVOS[@]}"; do
    caminho="${SCRIPT_DIR}/${arquivo}"
    if [ -f "$caminho" ]; then
        # Trunca o arquivo para tamanho 0 (mantendo o arquivo intacto)
        > "$caminho"
        echo "[✓] Esvaziado: $arquivo"
    else
        echo "[-] Arquivo não encontrado (ignorado): $arquivo"
    fi
done

echo "[*] Limpeza concluída com sucesso!"
