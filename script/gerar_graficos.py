#!/usr/bin/env python3
# ==============================================================================
# gerar_graficos.py - Séries Temporais (0 a 10 min, ticks a cada 2,5 min)
# ==============================================================================
import argparse
import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def calcular_minutos_decorridos(series_ts):
    ts = pd.to_datetime(series_ts.astype(str).str.strip(), format='%H:%M:%S', errors='coerce')
    valid = ts.dropna()
    if valid.empty:
        return pd.Series([0.0] * len(series_ts), index=series_ts.index)
    segundos = (ts - valid.iloc[0]).dt.total_seconds() % 86400
    return segundos / 60.0


def gerar_graficos(nconn_csv, recursos_csv, output_path, duracao_min=10.0):
    print(f"[*] Gerando gráficos para janela de 0 a {duracao_min:g} min...")

    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    fig, axes = plt.subplots(nrows=2, ncols=1, figsize=(10, 8), sharex=True)

    # 1. Gráfico de Conexões Ativas (Nconn)
    if os.path.exists(nconn_csv):
        df_nconn = pd.read_csv(nconn_csv)
        if not df_nconn.empty:
            df_nconn['minuto'] = calcular_minutos_decorridos(df_nconn['timestamp'])
            df_nconn = df_nconn[df_nconn['minuto'] <= duracao_min].copy()

            if not df_nconn.empty:
                pico_nconn = int(df_nconn['nconn_estab'].max())
                axes[0].plot(
                    df_nconn['minuto'],
                    df_nconn['nconn_estab'],
                    label=f'Conexões Estabelecidas (Nconn | Pico: {pico_nconn})',
                    color='#1f77b4',
                    linewidth=1.8,
                )
                axes[0].fill_between(df_nconn['minuto'], df_nconn['nconn_estab'], color='#1f77b4', alpha=0.15)

                if pico_nconn >= 150:
                    axes[0].axhline(y=1024, color='red', linestyle='--', linewidth=1.3, label='Limite Máximo Broker (1024)')
                    axes[0].set_ylim(0, 1100)
                else:
                    teto_y = max(10, int(pico_nconn * 1.25) + 2)
                    axes[0].set_ylim(0, teto_y)
                    axes[0].text(
                        0.985, 0.88,
                        'Limite do Broker: 1024 soquetes (fora de escala)',
                        transform=axes[0].transAxes,
                        ha='right', va='top', fontsize=9, color='#b22222',
                        bbox=dict(boxstyle='round,pad=0.3', facecolor='#fff5f5', edgecolor='#f5c2c7')
                    )

                axes[0].yaxis.set_major_locator(ticker.MaxNLocator(integer=True, nbins=6))
                axes[0].set_ylabel('Soquetes Ativos', fontsize=11, fontweight='bold')
                axes[0].set_title('Evolução Temporal: Saturação de Conexões no Broker (SlowTT)', fontsize=13, fontweight='bold')
                axes[0].legend(loc='upper left', frameon=True)
    else:
        axes[0].text(0.5, 0.5, f'Arquivo não encontrado: {nconn_csv}', ha='center', va='center')

    # 2. Gráfico de Uso de CPU (Gateway vs Broker)
    if os.path.exists(recursos_csv):
        df_rec = pd.read_csv(recursos_csv)
        if not df_rec.empty:
            df_rec['minuto'] = calcular_minutos_decorridos(df_rec['timestamp'])
            df_rec = df_rec[df_rec['minuto'] <= duracao_min].copy()

            if not df_rec.empty:
                df_rec['cpu_gateway'] = df_rec['cpu_gateway'].astype(str).str.replace('%', '', regex=False).astype(float)
                df_rec['cpu_broker'] = df_rec['cpu_broker'].astype(str).str.replace('%', '', regex=False).astype(float)

                gw_med, gw_max = df_rec['cpu_gateway'].mean(), df_rec['cpu_gateway'].max()
                br_med, br_max = df_rec['cpu_broker'].mean(), df_rec['cpu_broker'].max()

                axes[1].plot(
                    df_rec['minuto'],
                    df_rec['cpu_gateway'],
                    label=f'CPU Gateway (Média: {gw_med:.2f}% | Pico: {gw_max:.2f}%)',
                    color='#2ca02c',
                    linewidth=1.6,
                )
                axes[1].plot(
                    df_rec['minuto'],
                    df_rec['cpu_broker'],
                    label=f'CPU Broker MQTT (Média: {br_med:.2f}% | Pico: {br_max:.2f}%)',
                    color='#ff7f0e',
                    linewidth=1.5,
                )
                axes[1].set_ylim(0, max(20.0, max(gw_max, br_max) * 1.15))
                axes[1].set_ylabel('Uso de CPU (%)', fontsize=11, fontweight='bold')
                axes[1].set_title('Evolução Temporal: Consumo de CPU sob Ataque', fontsize=13, fontweight='bold')
                axes[1].legend(loc='upper left', frameon=True)
    else:
        axes[1].text(0.5, 0.5, f'Arquivo não encontrado: {recursos_csv}', ha='center', va='center')

    # Trava o eixo X em 0 a 10 min com divisões exatas: 0 - 2,5 - 5 - 7,5 - 10
    passo = duracao_min / 4.0
    axes[1].set_xlim(0, duracao_min)
    axes[1].xaxis.set_major_locator(ticker.MultipleLocator(passo))
    axes[1].xaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:g}".replace('.', ',')))
    axes[1].set_xlabel('Tempo do Ensaio (min)', fontsize=11, fontweight='bold')
    plt.setp(axes[1].xaxis.get_majorticklabels(), rotation=0, ha='center')

    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    print(f"[✓] Gráfico gerado com sucesso em: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gerador de gráficos temporais MQTT/eBPF")
    parser.add_argument("--nconn", default=os.path.join(SCRIPT_DIR, "nconn_series.csv"))
    parser.add_argument("--recursos", default=os.path.join(SCRIPT_DIR, "recursos_series.csv"))
    parser.add_argument("--saida", default=os.path.join(SCRIPT_DIR, "evolucao_temporal_experimento.png"))
    parser.add_argument("--duracao", type=float, default=10.0)
    args = parser.parse_args()
    gerar_graficos(args.nconn, args.recursos, args.saida, args.duracao)
