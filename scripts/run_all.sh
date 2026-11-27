#!/bin/bash
# ==============================================================================
# run_all.sh - Orquestrador Completo (5 min por cenário)
# ==============================================================================
set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
DURACAO_PADRAO=300 # 5 minutos

echo "======================================================="
echo " 🚀 INICIANDO BATERIA COMPLETA DE EXPERIMENTOS (5 MIN)"
echo "======================================================="

for defesa in off iptables stateful dfa; do
    for cenario in legitimo atacante todos; do
        
        echo ""
        echo "-------------------------------------------------------"
        echo " Executando ensaio | Defesa: ${defesa^^} | Cenário: ${cenario^^}"
        echo "-------------------------------------------------------"
        
        bash "${SCRIPT_DIR}/rodar_experimento.sh" --${defesa} --${cenario} --duracao $DURACAO_PADRAO
        
        echo "[*] Gerando gráficos de série temporal..."
        python3 "${SCRIPT_DIR}/gerar_graficos.py"
        
        if [ -f "${SCRIPT_DIR}/evolucao_temporal_experimento.png" ]; then
            mv "${SCRIPT_DIR}/evolucao_temporal_experimento.png" "${SCRIPT_DIR}/grafico_${defesa}_${cenario}.png"
            echo "[✓] Gráfico salvo como: grafico_${defesa}_${cenario}.png"
        fi
        
    done
done

echo ""
echo "======================================================="
echo " [✓] TODOS OS ENSAIOS E GRÁFICOS DE 5 MIN CONCLUÍDOS!"
echo "======================================================="
