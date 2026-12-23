#!/bin/bash
# ==============================================================================
# run_all.sh - Orquestrador Completo de Ensaios e Gráficos (20 min por cenário)
# ==============================================================================
set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
DURACAO_PADRAO=600 # 10 minutos

echo "======================================================="
echo " 🚀 INICIANDO BATERIA COMPLETA DE EXPERIMENTOS (5 MIN)"
echo "======================================================="

# Lista de defesas (começando pelo OFF / Baseline)
for defesa in off iptables stateful dfa; do
    
    # Lista de cenários em ordem: legítimo, atacante e todos
    for cenario in legitimo atacante todos; do
        
        echo ""
        echo "-------------------------------------------------------"
        echo " Executando ensaio | Defesa: ${defesa^^} | Cenário: ${cenario^^}"
        echo "-------------------------------------------------------"
        
        # Roda o experimento para o cenário e duração definidos
        bash "${SCRIPT_DIR}/rodar_experimento.sh" --${defesa} --${cenario} --duracao $DURACAO_PADRAO
        
        # Gera os gráficos de evolução temporal logo após o ensaio
        echo "[*] Gerando gráficos de série temporal..."
        python3 "${SCRIPT_DIR}/gerar_graficos.py"
        
        # Renomeia o gráfico gerado para salvar o histórico específico de cada defesa e cenário
        if [ -f "${SCRIPT_DIR}/evolucao_temporal_experimento.png" ]; then
            mv "${SCRIPT_DIR}/evolucao_temporal_experimento.png" "${SCRIPT_DIR}/grafico_${defesa}_${cenario}.png"
            echo "[✓] Gráfico salvo como: grafico_${defesa}_${cenario}.png"
        fi
        
    done
done

echo ""
echo "======================================================="
echo " [✓] TODOS OS ENSAIOS E GRÁFICOS CONCLUÍDOS COM SUCESSO!"
echo "======================================================="
