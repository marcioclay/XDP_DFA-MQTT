# XDP_DFA-MQTT — Mitigação de Ataques Slow DoS (SlowTT) em Gateways IoT de Borda com eBPF/XDP e Autômato Finito Determinístico

![Kernel](https://img.shields.io/badge/Linux-eBPF%2FXDP-orange)
![Protocol](https://img.shields.io/badge/Protocol-MQTT%20v3.1.1-blue)
![Testbed](https://img.shields.io/badge/Testbed-Containerlab-informational)
![Paper](https://img.shields.io/badge/Paper-AINA%202027%20(LNNS)-success)

Repositório oficial do protótipo experimental e dos scripts de avaliação do artigo **"eBPF/XDP-Based Deterministic Finite Automaton for Slow DoS Attack Mitigation on IoT Edge Gateways"** (*Autômato Finito Determinístico Baseado em eBPF/XDP para Mitigação de Ataques Slow DoS em Gateways IoT de Borda*), desenvolvido no **Instituto Federal do Espírito Santo (IFES)** por Márcio Clay Castelo Branco(mestrando), Maxwell E. Monteiro(orientador) e Cristina Klippel Dominicini(orientador).

---

## Sumário

1. [Sobre o Protótipo](#1-sobre-o-protótipo)
2. [Topologia Experimental (Containerlab)](#2-topologia-experimental-containerlab)
3. [Estrutura do Repositório](#3-estrutura-do-repositório)
4. [Métricas Avaliadas](#4-métricas-avaliadas)
5. [Resultados Consolidados (600 s — Ataque *Slow-Ramp*)](#5-resultados-consolidados-600-s--ataque-slow-ramp)
6. [Guia Completo de Instalação e Execução (10 min por ensaio)](#6-guia-completo-de-instalação-e-execução-10-min-por-ensaio)
7. [Inspeção dos Mapas eBPF e Validação](#7-inspeção-dos-mapas-ebpf-e-validação)
8. [Limpeza do Ambiente e Resolução de Problemas (*Troubleshooting*)](#8-limpeza-do-ambiente-e-resolução-de-problemas-troubleshooting)
9. [Escopo, Limitações e Trabalhos Futuros](#9-escopo-limitações-e-trabalhos-futuros)
10. [Como Citar](#10-como-citar)
11. [Referências Principais](#11-referências-principais)

---

## 1. Sobre o Protótipo

Brokers **MQTT** (como o *Eclipse Mosquitto*, porta `1883/TCP`) em redes IoT/IIoT são vulneráveis ao ataque **SlowTT** (*Slow Telemetry Transport*, Vaccari et al., 2020): uma Negação de Serviço de Baixa Taxa na Camada 7 (*Slow DoS*) que abre sessões válidas com `KeepAlive` máximo (`65.535 s`) e mantém os soquetes ocupados indefinidamente enviando apenas pacotes `PINGREQ` (2 bytes), sem transmitir carga útil (`PUBLISH`).

Este protótipo implementa uma **arquitetura híbrida de contenção *in-kernel*** acoplada ao gancho **eBPF/XDP** no Gateway IoT de Borda, combinando:

- **Filtragem *Fast-Path* (`XDP_DROP`):** descarte antecipado para IPs e tuplas `(src_ip, src_port)` bloqueados durante `BLOCK_TTL_NS = 900 s`.
- **Decodificação L2–L7 por acesso direto à memória:** inspeção de quadros Ethernet → IPv4 → TCP (`dport == 1883`) → primeiro byte do cabeçalho fixo MQTT (`payload[0] & 0xF0`).
- **Controle de sessões ociosas por origem:** limite de `MAX_IDLE_SESSIONS_PER_IP = 8` conexões simultâneas em estado conectado sem atividade útil (`q1`).
- **Autômato Finito Determinístico (DFA):** validação formal das transições do MQTT v3.1.1 $\mathcal{M} = (Q, \Sigma, \delta, q_0, F)$ em mapas `BPF_MAP_TYPE_LRU_HASH` (complexidade $\mathcal{O}(1)$ e despejo automático no kernel, sem *garbage collector* em *user-space*, com pegada estática de ~1,64 MiB).

### Modelo do Autômato (DFA)

- **Estados ($Q$):**
  - `q0` (`STATE_INIT`): conexão iniciada, aguardando `CONNECT`.
  - `q1` (`STATE_CONNECTED`): recebeu `CONNECT` (`0x10`).
  - `q2` (`STATE_SUBSCRIBED`): recebeu `SUBSCRIBE` (`0x80`) — cliente assinante legítimo (desconta da cota de ociosidade e tolera `PINGREQ` contínuos).
  - `q3` (`STATE_ACTIVE_PUBLISH`): recebeu `PUBLISH` (`0x30`) — cliente publicador legítimo (desconta da cota de ociosidade e zera o contador de pings).
  - `q4` (`STATE_BLOCKED`): violação comportamental (excesso de `PINGREQ` sem `SUBSCRIBE`/`PUBLISH`, excesso de reconexões sem dados ou > 8 sessões ociosas/IP).
- **Limiar de `PINGREQ` sem dados:** $\gamma = 2$ (`MAX_PING_WITHOUT_DATA = 2`, bloqueando no **3º `PINGREQ`** consecutivo em `q1`).
- **Limiar de reconexões sem dados:** `MAX_RECONNECT_WITHOUT_DATA = 3`.

### Modos de Defesa Comparados

Para garantir **simetria metodológica**, o protótipo compara 4 linhas de defesa (mais um filtro *stateless* auxiliar mantido em `scripts/`):

| Modo (`load_xdp.sh`) | Arquivo / Mecanismo | Descrição | Parâmetros Principais |
| :--- | :--- | :--- | :--- |
| `off` | Sem filtro | *Baseline* desprotegido para comprovar a saturação do broker | Encaminhamento L3 padrão |
| `iptables` | Netfilter (`SLOWTT_DEFENSE`, cadeia `FORWARD`) | Firewall L3/L4 + `xt_recent` + `connlimit` + inspeção de *string* `\|c0 00\|` | `SLOWTT_BLACKLIST` `900 s`; `> 10` `NEW`/IP em `10 s`; `connlimit > 150`/IP; `hashlimit > 10 PINGREQ/s` |
| `stateful` | `xdp_stateful.c` (`xdp_stateful.o`) | Filtro heurístico eBPF/XDP baseado apenas em contadores (**cego ao `SUBSCRIBE`**) | Mapas `LRU_HASH` (`16384`/`4096`), tupla `(IP, porta)`, `TTL = 900 s`, `γ = 2`, `8` sessões/IP |
| `dfa` *(Proposto)* | `xdp_monitor_dfa.c` (`xdp_monitor_dfa.o`) | Arquitetura híbrida eBPF/XDP com DFA formal (**reconhece `SUBSCRIBE`**) | Mesmos mapas `LRU_HASH`, tupla `(IP, porta)`, `TTL = 900 s`, `γ = 2`, `8` sessões ociosas/IP |
| `stateless` *(auxiliar)* | `xdp_stateless.c` (`xdp_stateless.o`) | Filtro volumétrico simples por taxa de pacotes (não incluído no laço principal do `run_all.sh`) | `> 30 pps` por IP de origem |

---

## 2. Topologia Experimental (Containerlab)

O *testbed* é orquestrado no **Containerlab** (nome do laboratório: `seg`, prefixo de contêineres `clab-seg-*`) com uma *bridge* virtual L2 (`br-lan`) separando a rede local de sensores (**LAN `10.0.1.0/16`**) da rede do servidor (**WAN `10.0.2.0/24`**).

```text
                       ┌────────────────────────────────────────┐
                       │  Broker MQTT (clab-seg-mqtt)           │
                       │  Eclipse Mosquitto v2.x (max_conn=1024)│
                       │  eth1: 10.0.2.10/24 (Porta 1883/TCP)   │
                       └──────────────────┬─────────────────────┘
                                          │ WAN (10.0.2.0/24)
                       ┌──────────────────┴─────────────────────┐
                       │  Gateway IoT (clab-seg-gateway)        │
                       │  Imagem: ebpf-host:latest (XDP_SKB)    │
                       │  eth1 (WAN): 10.0.2.1/24               │
                       │  eth2 (LAN): 10.0.1.1/16  ◄── XDP Hook │
                       └──────────────────┬─────────────────────┘
                                          │
          ┌───────────────────────────────┴───────────────────────────────┐
          │                 Bridge Virtual L2: br-lan                     │
          │                   LAN (10.0.1.0/16)                           │
          └──┬──────────┬──────────┬──────────┬──────────┬──────────┬─────┘
             │          │          │          │          │          │
     ┌───────┴──┐ ┌─────┴────┐ ┌───┴──────┐ ┌─┴────────┐ ┌────────┐ ┌───────────┐
     │evento-1  │ │evento-2  │ │sensor-sub│ │jitter-1  │ │jitter-2│ │atacante   │
     │10.0.1.10 │ │10.0.1.11 │ │10.0.1.12 │ │10.0.1.13 │ │10.0.1.14│ │10.0.1.20  │
     │(QoS 1)   │ │(QoS 1)   │ │(iot/#)   │ │(QoS 1)   │ │(QoS 1) │ │  a .27    │
     └──────────┘ └──────────┘ └──────────┘ └──────────┘ └────────┘ │(SlowTT    │
                                                                    │1024 conn) │
                                                                    └───────────┘
```

### Detalhamento dos Nós e Perfis de Tráfego

| Contêiner | Imagem | IP / Interface | Perfil / Papel no Experimento |
| :--- | :--- | :--- | :--- |
| `clab-seg-gateway` | `ebpf-host:latest` | `eth1`: `10.0.2.1/24`<br>`eth2`: `10.0.1.1/16` | Roteador L3, ponto de anexação `xdpgeneric` (`eth2`), `iptables` e captura `tcpdump` (`eth1`). Volumes: `./scripts:/scripts`, `/sys/fs/bpf`, `/lib/modules`, `/usr/sbin/bpftool`. |
| `clab-seg-mqtt` | `ubuntu:22.04` | `eth1`: `10.0.2.10/24` | Broker Eclipse Mosquitto (`listener 1883`, `allow_anonymous true`, `max_connections 1024`, sem `max_keepalive`). |
| `clab-seg-sensor-evento-1` | `ubuntu:22.04` | `eth1`: `10.0.1.10/16` | Rajadas assíncronas de 5 mensagens `PUBLISH` (QoS 1) a cada `30 s` (`KeepAlive = 60 s`). |
| `clab-seg-sensor-evento-2` | `ubuntu:22.04` | `eth1`: `10.0.1.11/16` | Idem `sensor-evento-1` (tópico `iot/sensores/evento`). |
| `clab-seg-sensor-sub` | `ubuntu:22.04` | `eth1`: `10.0.1.12/16` | Assinante persistente (`SUBSCRIBE` em `iot/#`, QoS 1), sem `PUBLISH`, enviando `PINGREQ` a cada `60 s`. |
| `clab-seg-sensor-jitter-1` | `ubuntu:22.04` | `eth1`: `10.0.1.13/16` | Publicação periódica a cada `5 s` (QoS 1, tópico `iot/sensores/clima`, `KeepAlive = 30 s`). |
| `clab-seg-sensor-jitter-2` | `ubuntu:22.04` | `eth1`: `10.0.1.14/16` | Idem `sensor-jitter-1`. |
| `clab-seg-monitor-scheck`* | `ubuntu:22.04` | `eth1`: `10.0.1.15/16` | Nó auxiliar provisionado em `topologia.yml`/`setup.sh` (inativo na bateria oficial das 6 métricas). |
| `clab-seg-atacante` | `ubuntu:22.04` | `eth1`: `10.0.1.20`–`10.0.1.27/16` | Botnet distribuída em 8 IPs executando `slowtt_attack.py -c 1024 -wt 45` (`KeepAlive = 65535 s`, *ramp-up* `time.sleep(0.15)` = **`1,20 s/IP`**). |

*\*Na topologia descrita no artigo, contabilizam-se os 8 contêineres ativos no experimento (`mqtt`, `gateway`, 5 clientes legítimos e `atacante`).*

### Cenários de Carga Avaliados

1. **`legitimo`**: apenas os 5 sensores legítimos ativos (mede *overhead* basal e falsos positivos sem ataque).
2. **`atacante`**: apenas a botnet SlowTT (mede a eficiência pura de contenção).
3. **`todos` (misto)**: execução simultânea dos 5 sensores legítimos (iniciando `sensor-sub` 2 s antes dos publicadores) e da botnet SlowTT.

---

## 3. Estrutura do Repositório

```text
XDP_DFA-MQTT/
├── topologia.yml                # Topologia Containerlab (seg, br-lan e nós)
├── ebpf-host/                   # (Opcional) Dockerfile da imagem ebpf-host:latest
├── README.md                    # Esta documentação
└── scripts/
    ├── xdp_monitor_dfa.c        # Programa eBPF/XDP proposto (DFA + LRU + Fast-Path)
    ├── xdp_stateful.c           # Baseline heurístico eBPF/XDP (cego ao SUBSCRIBE)
    ├── xdp_stateless.c          # Filtro volumétrico auxiliar (rate-limit L3/L4)
    ├── compile.sh               # Compila os arquivos .c em bytecodes .o (clang -target bpf)
    ├── setup.sh                 # Cria br-lan, sobe Containerlab e instala dependências
    ├── load_xdp.sh              # Aplica/limpa modos: dfa | stateful | stateless | iptables | off
    ├── mosquitto.conf           # Configuração do Eclipse Mosquitto (1883, max_connections 1024)
    ├── sensor.py                # Cliente MQTT unificado (--perfil evento|sub|jitter --qos 0|1)
    ├── slowtt_attack.py         # Gerador distribuído do ataque SlowTT (8 IPs, slow-ramp)
    ├── rodar_experimento.sh     # Executa 1 ensaio (defesa + cenário + duração) e coleta logs
    ├── run_all.sh               # Orquestra os 12 ensaios (4 defesas × 3 cenários) + gráficos
    ├── gerar_relatorio.py       # Consolida CSVs e PCAP em relatorio_final_<defesa>_<cenario>.md
    ├── gerar_graficos.py        # Gera gráfico temporal a partir dos CSVs da rodada
    └── limpar.sh                # Limpeza de logs/arquivos temporários
```

---

## 4. Métricas Avaliadas

Cada ensaio gera automaticamente o arquivo `relatorio_final_<defesa>_<cenario>.md` consolidando **6 métricas essenciais**:

| # | Métrica | Fonte de Coleta | Cálculo / Interpretação |
| :--- | :--- | :--- | :--- |
| 1 | **`Nconn` (Exaustão de Soquetes)** | `/proc/<MQTT_PID>/net/tcp` a cada `1 s` (`nconn_series.csv`) | Pico de soquetes TCP em estado `ESTABLISHED` na porta `1883` (`0x075B`). O broker suporta até `1.024`. |
| 2 | **CPU e RAM (Pico de Hardware)** | `docker stats --no-stream` a cada `1 s` (`recursos_series.csv`) | Pico de uso de CPU (%) e memória RAM (MiB) no Gateway e no Broker. *(Em vCPU única compartilhada, rajadas curtas podem exceder 100% na contabilização do Docker).* |
| 3 | **PDR / Sucesso do Atacante (%)** | `ataque_tentativas.csv` | `(conexões estabelecidas / tentativas) × 100`. Valores próximos de `0%` indicam bloqueio eficaz na borda. *(Nota: sobre o total planejado de `1.024` conexões da botnet, 64 conexões equivalem a `6,25%`).* |
| 4 | **Perda de Telemetria / Falso Positivo (%)** | `envios_evento.csv`, `envios_jitter.csv` e `latencia_mensagens.csv` | $\frac{M_{\text{enviadas}} - M_{\text{recebidas}}}{M_{\text{enviadas}}} \times 100$. Mede o dano colateral aos sensores legítimos (`0,00%` = zero falsos positivos). |
| 5 | **Latência Fim-a-Fim (Média e P95, ms)** | `latencia_mensagens.csv` (QoS 1) | `timestamp_recebimento - ts_envio` (em ms), reportando média e percentil 95. |
| 6 | **Vazão / Throughput (kbps e pps)** | `captura_<defesa>_<cenario>.pcap` (`tcpdump` na `eth1` do Gateway) | Largura de banda média `(bytes × 8) / (duração × 1000)` e taxa de pacotes `pacotes / duração`. |

Além das 6 métricas primárias, avalia-se a **pegada estática dos mapas BPF** no kernel (~1,64 MiB para os mapas `LRU_HASH` pré-alocados).

---

## 5. Resultados Consolidados (600 s — Ataque *Slow-Ramp*)

Resultados obtidos na bateria oficial de **12 ensaios de 10 minutos (`600 s`)** com ataque *slow-ramp* (`time.sleep(0.15)` = `1,20 s/IP`, `BLOCK_TTL_NS = 900 s`, `γ = 2`, `8` sessões ociosas/IP):

| Defesa | Cenário | $N_{\text{conn}}$ | Sucesso Botnet | Perda Legítima | Latência Méd. / P95 (ms) | Vazão (kbps) | Pico CPU GW |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **OFF** | Legítimo | 5 | — | 0,00% | 10,59 / 24,80 | 3,83 | 2,76% |
| **OFF** | Atacante | 1024 | 100,00% | — | — | 50,49 | 3,61% |
| **OFF** | Todos | 1024 | 99,51% | 0,00% | 17,23 / 49,67 | 51,01 | 36,39% |
| **IPTABLES** | Legítimo | 5 | — | 0,00% | 12,37 / 34,89 | 3,85 | 48,06% |
| **IPTABLES** | Atacante | 444 | 43,36% | — | — | 24,48 | 45,35% |
| **IPTABLES** | Todos | 439 | 42,29% | 0,00% | 17,04 / 56,78 | 7,81 | 46,58% |
| **STATEFUL** | Legítimo | 5 | — | 71,33% | 12,72 / 25,68 | 2,57 | 0,86% |
| **STATEFUL** | Atacante | 72 | 6,25%\* | — | — | 0,15 | 56,91% |
| **STATEFUL** | Todos | 77 | 6,25% | 71,65% | 16,50 / 49,01 | 3,13 | 106,31% |
| **DFA** | Legítimo | **5** | — | **0,00%** | 14,46 / 42,83 | 3,77 | **0,68%** |
| **DFA** | Atacante | **72** | **6,25%** | — | — | 2,51 | 40,84% |
| **DFA** | Todos | **77** | **6,25%** | **0,00%** | **15,66 / 36,46** | 4,37 | 37,94% |

*\*Em `STATEFUL | ATACANTE`, o relatório bruto exibiu `84,21% (64/76)` devido ao descarte de `SYN`s antes do registro completo das tentativas no CSV; em relação às `1.024` conexões da botnet, o sucesso efetivo foi de `64/1024 = 6,25%` (`72` = `64` retidas + `8` conexões transitórias de gatilho; no cenário `Todos`, somam-se os `5` sensores = `77`).*

---

## 6. Guia Completo de Instalação e Execução (10 min por ensaio)

### Pré-requisitos do Host

- **Sistema Operacional:** Linux Ubuntu/Lubuntu (x86_64, testado em Lubuntu 25.04 / kernel com suporte a eBPF/XDP).
- **Recursos mínimos usados no experimento:** 1 vCPU, 2 GB de RAM e espaço em disco livre (~100 GB recomendados na VM para imagens e capturas PCAP).
- **Acesso:** usuário com permissão `sudo` / `root`.

### Passo 1 — Instalar Docker

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git docker.io
sudo systemctl enable --now docker
docker --version
```

*(Opcional: para usar Docker sem `sudo`, execute `sudo usermod -aG docker $USER` e reabra a sessão).*

### Passo 2 — Instalar Containerlab

Instale via script oficial do Containerlab (testado no ambiente com Containerlab `v0.40+` / `v0.82.0`):

```bash
bash -c "$(curl -sL [https://get.containerlab.dev](https://get.containerlab.dev))"
containerlab version
```

### Passo 3 — Instalar Dependências de Compilação e Análise no Host

O `compile.sh` e os scripts `gerar_relatorio.py` / `gerar_graficos.py` executam **no host**, portanto instale as dependências diretamente na máquina principal:

```bash
sudo apt-get update
sudo apt-get install -y \
  clang llvm libbpf-dev libelf-dev libpcap-dev linux-libc-dev \
  gcc-multilib build-essential linux-headers-$(uname -r) \
  iproute2 tcpdump tshark tmux \
  python3 python3-pip python3-pandas python3-matplotlib
```

*(Caso `bpftool` não esteja disponível em `/usr/sbin/bpftool`, instale também `linux-tools-common` e `linux-tools-$(uname -r)`).*

Verifique se o sistema de arquivos BPF (`bpffs`) está montado:

```bash
mount | grep bpf || sudo mount -t bpf bpf /sys/fs/bpf
which bpftool tshark clang
```

### Passo 4 — Clonar o Repositório

```bash
git clone [https://github.com/marcioclay/XDP_DFA-MQTT.git](https://github.com/marcioclay/XDP_DFA-MQTT.git)
cd XDP_DFA-MQTT
```

### Passo 5 — Criar/Construir a Imagem Docker `ebpf-host:latest`

Baixe a imagem base utilizada pelos sensores, broker e atacante:

```bash
sudo docker pull ubuntu:22.04
```

Se o repositório contiver a pasta/arquivo `Dockerfile` do `ebpf-host`, construa a imagem diretamente:

```bash
sudo docker build -t ebpf-host:latest ./ebpf-host
```

> **Dockerfile de referência (caso não exista no diretório local):**
> ```dockerfile
> FROM ubuntu:22.04
> ENV DEBIAN_FRONTEND=noninteractive
> RUN apt-get -o Acquire::ForceIPv4=true update && \
>     apt-get -o Acquire::ForceIPv4=true install -y \
>       iproute2 iptables tcpdump tshark iputils-ping \
>       clang llvm libbpf-dev libelf-dev linux-libc-dev gcc-multilib \
>       python3 python3-pip python3-paho-mqtt && \
>     rm -rf /var/lib/apt/lists/*
> CMD ["/bin/bash"]
> ```
> Salve em `./ebpf-host/Dockerfile` e execute o `docker build -t ebpf-host:latest ./ebpf-host`.

Confirme se a imagem foi criada:

```bash
sudo docker images | grep -E "ebpf-host|ubuntu"
```

### Passo 6 — Permissões e Compilação dos Programas eBPF/XDP

Sempre use `bash` (e não `sh`) para evitar erros de sintaxe do `dash`:

```bash
cd scripts
chmod +x *.sh
bash compile.sh
```

**Saída esperada:** `[✓] Compilação concluída com sucesso!` e os binários `xdp_monitor_dfa.o`, `xdp_stateful.o` e `xdp_stateless.o` listados na pasta `scripts/`.

### Passo 7 — Subir a Topologia Containerlab (`setup.sh`)

```bash
bash setup.sh
```

O script `setup.sh`:
1. Remove instâncias antigas do laboratório `seg` (se existirem).
2. Cria a *bridge* virtual `br-lan` no host.
3. Executa `clab deploy -t ../topologia.yml --reconfigure`.
4. Configura `net.ipv4.ip_forward=1`, NAT/MTU clamping, DNS/IPv4 (`Acquire::ForceIPv4=true`), Mosquitto (`max_connections 1024`) e dependências Python nos sensores e atacante.

#### Checklist Rápido Antes de Rodar (Pre-Flight)

```bash
# 1. Confirmar volume /scripts e permissão do mosquitto.conf
sudo docker exec clab-seg-mqtt ls -la /scripts/mosquitto.conf

# 2. Confirmar que o Mosquitto está ouvindo na porta 1883
sudo docker exec clab-seg-mqtt ss -tlnp | grep 1883

# 3. Confirmar ausência de max_keepalive no mosquitto.conf (permite KeepAlive=65535 do SlowTT)
grep -n "max_keepalive" mosquitto.conf || echo "[OK] Sem max_keepalive"

# 4. Testar conectividade ponta a ponta (Sensor -> Gateway -> Broker)
sudo docker exec clab-seg-sensor-sub python3 -c "import socket; s=socket.create_connection(('10.0.2.10', 1883), timeout=3); print('CONECTOU_MQTT_OK'); s.close()"

# 5. Validar parâmetros simétricos (TTL 900 s, slow-ramp 0.15 s, janela iptables 10 s)
grep -n "900ULL" xdp_monitor_dfa.c xdp_stateful.c
grep -n "SLOWTT_" load_xdp.sh
grep -n "time.sleep(0.15)" slowtt_attack.py

# 6. Confirmar que run_all.sh está configurado para 600 s (10 minutos)
grep -n "DURACAO_PADRAO" run_all.sh
```

*(Caso `DURACAO_PADRAO` esteja em `300`, altere para `DURACAO_PADRAO=600` com `sed -i 's/DURACAO_PADRAO=300/DURACAO_PADRAO=600/' run_all.sh`).*

### Passo 8 — Executar `run_all.sh` (10 minutos por ensaio)

O `run_all.sh` executa **4 defesas × 3 cenários = 12 ensaios de 600 s** (~**2 horas** no total), gerando o relatório `.md`, o `.pcap` e o gráfico `.png` de cada rodada antes de iniciar a próxima.

Recomenda-se executar em sessão persistente (`tmux` ou `nohup`):

**Opção A — Usando `nohup` (recomendado):**
```bash
nohup bash ./run_all.sh > execucao_10min.log 2>&1 &
tail -f execucao_10min.log
```
*(Pressione `Ctrl+C` para sair da visualização do log sem interromper os testes).*

**Opção B — Usando `tmux`:**
```bash
tmux new -s experimentos
bash ./run_all.sh
# Para desanexar sem parar: Ctrl+B e depois D
# Para voltar à sessão: tmux attach -t experimentos
```

**Opção C — Rodar apenas 1 ensaio isolado (ex.: validação rápida de 60 s ou 600 s):**
```bash
bash ./rodar_experimento.sh --dfa --todos --duracao 60
python3 gerar_graficos.py
```

#### Arquivos Gerados ao Final

Para cada `<defesa>` ∈ `{off, iptables, stateful, dfa}` e `<cenario>` ∈ `{legitimo, atacante, todos}`:
- `relatorio_final_<defesa>_<cenario>.md` (relatório com as 6 métricas essenciais)
- `captura_<defesa>_<cenario>.pcap` (captura de pacotes na `eth1` do Gateway)
- `grafico_<defesa>_<cenario>.png` (série temporal de `Nconn`, CPU e métricas)

*(Arquivos CSV intermediários — `nconn_series.csv`, `recursos_series.csv`, `latencia_mensagens.csv`, `envios_evento.csv`, `envios_jitter.csv` e `ataque_tentativas.csv` — são sobrescritos intencionalmente a cada rodada no passo `[1/7]` do `rodar_experimento.sh`).*

---

## 7. Inspeção dos Mapas eBPF e Validação

Com o modo `dfa` carregado (`./load_xdp.sh dfa`), é possível auditar o filtro diretamente no kernel:

```bash
# Confirmar programa XDP anexado em modo genérico na interface LAN (eth2)
sudo docker exec clab-seg-gateway ip link show dev eth2
sudo docker exec clab-seg-gateway bpftool prog show

# Inspecionar mapas do DFA
sudo docker exec clab-seg-gateway bpftool map dump name dfa_session_map
sudo docker exec clab-seg-gateway bpftool map dump name ip_idle_sessions_map
sudo docker exec clab-seg-gateway bpftool map dump name blocked_tuples_map
sudo docker exec clab-seg-gateway bpftool map dump name blocked_ips_map

# Acompanhar conexões ativas em tempo real durante um ensaio
tail -f nconn_series.csv
```

---

## 8. Limpeza do Ambiente e Resolução de Problemas (*Troubleshooting*)

### Destruir o Laboratório e Limpar Resíduos

```bash
sudo clab destroy -t ../topologia.yml --cleanup
sudo rm -rf /sys/fs/bpf/*
bash ./limpar.sh   # se aplicável, para zerar logs/arquivos temporários
```

### Problemas Comuns

| Sintoma / Erro | Causa | Solução |
| :--- | :--- | :--- |
| `Bad substitution` / `clang: not found` | Script executado com `sh` (`dash`) em vez de `bash`, ou toolchain ausente | Execute com `bash compile.sh` e instale os pacotes do Passo 3 |
| `'asm/types.h' file not found` ou `'bpf/bpf_endian.h' file not found` | Cabeçalhos `gcc-multilib` / `libbpf-dev` ausentes | `sudo apt-get install -y gcc-multilib linux-libc-dev libbpf-dev` e `ln -s /usr/include/x86_64-linux-gnu/asm /usr/include/asm` |
| `The 'seg' lab has already been deployed` | Contêineres fantasmas de topologia anterior | `sudo docker rm -f $(sudo docker ps -aq --filter name=clab-seg)` e `sudo rm -rf ../clab-seg /sys/fs/bpf/*` |
| `apt-get` trava dentro dos contêineres | Rota IPv6 ausente no Docker ou divergência de MTU | Garantir `Acquire::ForceIPv4 "true";` e `nameserver 8.8.8.8` (já no `setup.sh`); se travar em `ca-certificates`, ajustar `"mtu"` em `/etc/docker/daemon.json` |
| `tshark não encontrado` ao gerar relatório | `tshark` instalado apenas no contêiner, não no host | `sudo apt-get install -y tshark` no host principal |
| Mosquitto não abre porta `1883` / `Address already in use` | Processo residual ou permissão no `mosquitto.conf` | `sudo docker exec clab-seg-mqtt pkill -9 mosquitto` e `chmod 644 mosquitto.conf` |
| `OFF \| ATACANTE` retorna `Nconn = 1` | `max_keepalive 60` ativo no `mosquitto.conf` rejeitando `65535` | Remova qualquer diretiva `max_keepalive` do `mosquitto.conf` |
| `BrokenPipeError` no passo `[7/7]` | Subshell de amostragem encerrado por `kill` | Aviso inofensivo — não afeta CSVs nem o relatório `.md` |

> **Dica de `.gitignore`:** recomende manter fora do controle de versão os arquivos pesados ou temporários (`*.pcap`, `*.log`, `*.o`, `nconn_series.csv`, `recursos_series.csv`, `latencia_mensagens.csv`, `envios_*.csv`, `ataque_tentativas.csv`, `clab-seg/`).

---

## 9. Escopo, Limitações e Trabalhos Futuros

- **Tráfego em texto claro (`1883/TCP`):** voltado a segmentos locais isolados de OT/IIoT. A inspeção de MQTT sobre TLS (`8883`) exige ganchos eBPF pós-decifragem no kernel (ex.: `kTLS` com `sock_ops`/`sk_msg`) ou descarregamento em SmartNICs/DPUs.
- **Modo XDP genérico (`XDP_SKB`):** utilizado no Containerlab porque interfaces virtuais `veth` não suportam XDP nativo. O código é portável para hardware físico compatível com `XDP_DRV`.
- **Cenários sob NAT:** o protótipo já indexa sessões pela tupla `(src_ip, src_port)`, porém ainda popula `blocked_ips_map` por IP ao exceder limiares. Avaliar mitigação estritamente por 4-tupla e cotas adaptativas sob NAT compartilhado está planejado como trabalho futuro.
- **Evolução comportamental:** integração futura com modelos de ML em espaço de usuário alimentados por estatísticas exportadas dos mapas BPF.

---

## 10. Como Citar

```bibtex
@inproceedings{castelobranco2027xdp_dfa,
  author    = {Castelo Branco, M{\'a}rcio Clay and Monteiro, Maxwell and Dominicini, Cristina Klippel},
  title     = {eBPF/XDP-Based Deterministic Finite Automaton for Slow DoS Attack Mitigation on IoT Edge Gateways},
  booktitle = {Proceedings of the 41st International Conference on Advanced Information Networking and Applications (AINA 2027)},
  series    = {Lecture Notes in Networks and Systems},
  publisher = {Springer},
  year      = {2027},
  note      = {Submitted manuscript}
}
```

---

## 11. Referências Principais

- **Vaccari, I., Aiello, M., Cambiaso, E. (2020).** *SlowTT: A slow denial of service against IoT networks.* Information, 11(9), 452.
- **Vaccari, I., Aiello, M., Cambiaso, E. (2020).** *SlowITe, a novel denial of service attack affecting MQTT.* Sensors, 20(10), 2932.
- **Tolay, A. (2025).** *eBPF-based real-time DDoS mitigation for IoT edge devices.* arXiv:2508.00851.
- **Kostopoulos, S., Tsakonas, P., Markakis, E. K. (2026).** *eBPF-based cybersecurity mechanisms: A systematic literature review.* Journal of Network and Computer Applications.
- **Alves, L. V. R. (2020).** *Aplicação de autômatos sincronizáveis na segurança de sistemas a eventos discretos.* Tese de Doutorado, UFMG.

---

## Licença

Defina o arquivo `LICENSE` na raiz do repositório (sugestão: licença **MIT** para facilitar reprodução acadêmica).
