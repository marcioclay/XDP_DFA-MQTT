#!/usr/bin/env python3
# ==============================================================================
# gerar_graficos.py - Geração de Gráficos Dinâmicos por Cenário (5 min)
# ==============================================================================
import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
NCONN_CSV = os.path.join(SCRIPT_DIR, "nconn_series.csv")
RECURSOS_CSV = os.path.join(SCRIPT_DIR, "recursos_series.csv")
TENTATIVAS_CSV = os.path.join(SCRIPT_DIR, "ataque_tentativas.csv")
LATENCIA_CSV = os.path.join(SCRIPT_DIR, "latencia_mensagens.csv")

def gerar_graficos():
    print("[*] Gerando gráficos dinâmicos ajustados ao cenário...")
    
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    
    # Verifica quais métricas adicionais estao disponíveis neste ensaio
    has_attack = os.path.exists(TENTATIVAS_CSV) and os.path.getsize(TENTATIVAS_CSV) > 10
    has_telemetry = os.path.exists(LATENCIA_CSV) and os.path.getsize(LATENCIA_CSV) > 10
    
    # Define os painéis dinamicamente: 
    # - Sempre exibe Nconn e Recursos (2 painéis base)
    # - Adiciona painel de PDR do Atacante se houver ataque
    plots_list = ['nconn', 'recursos']
    if has_attack:
        plots_list.append('atacante')
        
    num_plots = len(plots_list)
    fig, axes = plt.subplots(nrows=num_plots, ncols=1, figsize=(10, 3.2 * num_plots), sharex=True)
    if num_plots == 1:
        axes = [axes]
        
    plot_idx = 0
    
    # 1. Conexões Ativas (Nconn)
    if 'nconn' in plots_list and os.path.exists(NCONN_CSV):
        df_nconn = pd.read_csv(NCONN_CSV)
        if not df_nconn.empty:
            df_nconn['segundo'] = range(len(df_nconn))
            axes[plot_idx].plot(df_nconn['segundo'], df_nconn['nconn_estab'], label='Conexões Estabelecidas (Nconn)', color='#1f77b4', linewidth=1.5)
            
            pico_nconn = df_nconn['nconn_estab'].max()
            
            # Se o pico for alto (cenário de ataque), exibe a linha de limite do broker e escala até 1024+
            if pico_nconn > 50:
                axes[plot_idx].axhline(y=1024, color='red', linestyle='--', label='Limite Máximo Broker (1024)')
                axes[plot_idx].set_ylim(bottom=-0.5, top=1100)
            else:
                # Cenário Legítimo: ajusta o zoom dinamicamente para valorizar a variação baixa (ex: max + 2)
                axes[plot_idx].set_ylim(bottom=-0.5, top=max(5, pico_nconn + 2))
                
            axes[plot_idx].set_ylabel('Soquetes Ativos', fontsize=10, fontweight='bold')
            axes[plot_idx].set_title('Saturação de Conexões no Broker (SlowTT)', fontsize=11, fontweight='bold')
            axes[plot_idx].legend(loc='upper left', frameon=True)
            axes[plot_idx].yaxis.set_major_locator(ticker.MaxNLocator(integer=True, nbins=6))
            plot_idx += 1

    # 2. Uso de CPU (Gateway vs Broker)
    if 'recursos' in plots_list and os.path.exists(RECURSOS_CSV):
        df_rec = pd.read_csv(RECURSOS_CSV)
        if not df_rec.empty:
            df_rec['segundo'] = range(len(df_rec))
            axes[plot_idx].plot(df_rec['segundo'], df_rec['cpu_gateway'], label='CPU Gateway (eBPF/XDP)', color='#2ca02c', linewidth=1.5)
            axes[plot_idx].plot(df_rec['segundo'], df_rec['cpu_broker'], label='CPU Broker MQTT', color='#ff7f0e', linewidth=1.5)
            axes[plot_idx].set_ylabel('Uso de CPU (%)', fontsize=10, fontweight='bold')
            axes[plot_idx].set_title('Consumo de Processamento (Gateway vs Broker)', fontsize=11, fontweight='bold')
            axes[plot_idx].legend(loc='upper left', frameon=True)
            axes[plot_idx].yaxis.set_major_locator(ticker.MaxNLocator(nbins=6))
            plot_idx += 1

    # 3. Eficiência do Atacante (Apenas se houver dados de ataque)
    if 'atacante' in plots_list and has_attack:
        df_atq = pd.read_csv(TENTATIVAS_CSV)
        if not df_atq.empty and 'ts_tentativa' in df_atq.columns:
            t_min = df_atq['ts_tentativa'].min()
            df_atq['segundo'] = (df_atq['ts_tentativa'] - t_min).astype(int)
            df_grouped = df_atq.groupby('segundo')['resultado'].apply(lambda g: (g == 'OK').mean() * 100).reset_index(name='pdr_sucesso')
            
            axes[plot_idx].plot(df_grouped['segundo'], df_grouped['pdr_sucesso'], label='PDR do Atacante (Sucesso %)', color='#d62728', linewidth=1.5)
            axes[plot_idx].set_ylabel('Taxa de Sucesso (%)', fontsize=10, fontweight='bold')
            axes[plot_idx].set_title('Eficiência do Ataque SlowTT (PDR na Origem)', fontsize=11, fontweight='bold')
            axes[plot_idx].legend(loc='upper left', frameon=True)
            axes[plot_idx].yaxis.set_major_locator(ticker.MaxNLocator(nbins=6))
            plot_idx += 1

    # Eixo X comum em segundos
    axes[-1].set_xlabel('Tempo do Ensaio (Segundos)', fontsize=10, fontweight='bold')
    axes[-1].xaxis.set_major_locator(ticker.MaxNLocator(nbins=15))

    plt.tight_layout()
    output_path = os.path.join(SCRIPT_DIR, "evolucao_temporal_experimento.png")
    plt.savefig(output_path, dpi=300)
    print(f"[✓] Gráfico dinâmico gerado com sucesso em: {output_path}")

if __name__ == "__main__":
    gerar_graficos()
