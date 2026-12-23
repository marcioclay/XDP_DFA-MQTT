# XDP_DFA-MQTT

Repositório com o protótipo, os scripts experimentais, as métricas e os relatórios do artigo **"eBPF/XDP-Based Deterministic Finite Automaton for Slow DoS Attack Mitigation on IoT Edge Gateways"**. Os detalhes teóricos, metodológicos e a análise dos resultados encontram-se no artigo completo disponibilizado neste repositório.

---

## 1. Estrutura do Repositório

```text
XDP_DFA-MQTT/
├── Metricas/                # Dados e métricas coletadas nos ensaios
├── Relatorios/              # Relatórios gerados ao final das execuções
├── ebpf-host/               # Imagem Docker do Gateway eBPF/XDP
│   ├── Dockerfile
│   ├── README.md
│   └── make-image.sh        # Script para construir a imagem ebpf-host:latest
├── script/                  # Códigos-fonte e scripts de automação
│   ├── xdp_monitor_dfa.c    # Programa eBPF/XDP (DFA)
│   ├── xdp_stateful.c       # Programa eBPF/XDP (heurístico stateful)
│   ├── xdp_stateless.c      # Programa eBPF/XDP (stateless)
│   ├── compile.sh           # Compilação dos arquivos .c para bytecodes .o
│   ├── setup.sh             # Deploy da topologia e instalação de dependências
│   ├── load_xdp.sh          # Ativação dos modos (dfa, stateful, stateless, iptables, off)
│   ├── mosquitto.conf       # Configuração do broker Eclipse Mosquitto
│   ├── sensor.py            # Clientes MQTT legítimos (evento, sub, jitter)
│   ├── slowtt_attack.py     # Gerador do ataque SlowTT
│   ├── rodar_experimento.sh # Executa um ensaio individual
│   ├── run_all.sh           # Executa a bateria completa (4 defesas × 3 cenários)
│   ├── gerar_relatorio.py   # Gera os relatórios em Markdown
│   └── gerar_graficos.py    # Gera os gráficos temporais em PNG
├── README.md
└── topologia.yml            # Definição da topologia no Containerlab
```

---

## 2. Topologia Utilizada (Containerlab)

```text
                       ┌────────────────────────────────────┐
                       │  Broker MQTT (clab-seg-mqtt)       │
                       │  eth1: 10.0.2.10/24 (Porta 1883)   │
                       └──────────────────┬─────────────────┘
                                          │ WAN (10.0.2.0/24)
                       ┌──────────────────┴─────────────────┐
                       │  Gateway (clab-seg-gateway)        │
                       │  Imagem: ebpf-host:latest          │
                       │  eth1 (WAN): 10.0.2.1/24           │
                       │  eth2 (LAN): 10.0.1.1/16  ◄─ XDP   │
                       └──────────────────┬─────────────────┘
                                          │
          ┌───────────────────────────────┴───────────────────────────────┐
          │                 Bridge Virtual L2: br-lan                     │
          │                   LAN (10.0.1.0/16)                           │
          └──┬──────────┬──────────┬──────────┬──────────┬──────────┬─────┘
             │          │          │          │          │          │
     ┌───────┴──┐ ┌─────┴────┐ ┌───┴──────┐ ┌─┴────────┐ ┌────────┐ ┌──────────┐
     │evento-1  │ │evento-2  │ │sensor-sub│ │jitter-1  │ │jitter-2│ │atacante  │
     │10.0.1.10 │ │10.0.1.11 │ │10.0.1.12 │ │10.0.1.13 │ │10.0.1.14│ │10.0.1.20 │
     └──────────┘ └──────────┘ └──────────┘ └──────────┘ └────────┘ │ a .27    │
                                                                    └──────────┘
```

- **Gateway (`clab-seg-gateway`):** imagem `ebpf-host:latest`, atua como roteador L3 e ponto de aplicação dos filtros (`eth2`) e captura de pacotes (`eth1`).
- **Broker (`clab-seg-mqtt`):** imagem `ubuntu:22.04` com Eclipse Mosquitto na porta `1883/TCP` (`max_connections 1024`).
- **Sensores legítimos:** `ubuntu:22.04` executando `sensor.py` (`evento-1`, `evento-2`, `sub`, `jitter-1`, `jitter-2`).
- **Atacante (`clab-seg-atacante`):** `ubuntu:22.04` com múltiplos IPs secundários (`10.0.1.20` a `10.0.1.27`) executando `slowtt_attack.py`.

---

## 3. Como Executar o Protótipo

### Pré-requisitos

- Linux Ubuntu/Lubuntu (`x86_64`) com suporte a eBPF/XDP no kernel.
- Usuário com acesso `sudo` / `root`.

### Passo 1 — Instalar Docker

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git docker.io
sudo systemctl enable --now docker
docker --version
```

### Passo 2 — Instalar Containerlab

```bash
bash -c "$(curl -sL [https://get.containerlab.dev](https://get.containerlab.dev))"
containerlab version
```

### Passo 3 — Instalar Dependências no Host

Os scripts de compilação (`compile.sh`), relatório (`gerar_relatorio.py`) e gráficos (`gerar_graficos.py`) rodam diretamente no host:

```bash
sudo apt-get update
sudo apt-get install -y \
  clang llvm libbpf-dev libelf-dev libpcap-dev linux-libc-dev \
  gcc-multilib build-essential linux-headers-$(uname -r) \
  iproute2 tcpdump tshark tmux \
  python3 python3-pip python3-pandas python3-matplotlib
```

Verifique se o `bpftool` está disponível e se o sistema de arquivos BPF está montado:

```bash
mount | grep bpf || sudo mount -t bpf bpf /sys/fs/bpf
which bpftool tshark clang
```

*(Caso `bpftool` não esteja instalado, instale `linux-tools-common` e `linux-tools-$(uname -r)`).*

### Passo 4 — Clonar o Repositório

```bash
git clone [https://github.com/marcioclay/XDP_DFA-MQTT.git](https://github.com/marcioclay/XDP_DFA-MQTT.git)
cd XDP_DFA-MQTT
```

### Passo 5 — Construir a Imagem Docker `ebpf-host:latest`

Baixe a imagem base dos demais nós e construa a imagem do gateway usando o script da pasta `ebpf-host`:

```bash
sudo docker pull ubuntu:22.04
cd ebpf-host
chmod +x make-image.sh
bash make-image.sh
cd ..
```

Confirme se a imagem foi criada:

```bash
sudo docker images | grep -E "ebpf-host|ubuntu"
```

*(Se preferir executar o build manualmente: `sudo docker build -t ebpf-host:latest ./ebpf-host` — consulte também `ebpf-host/README.md`).*

### Passo 6 — Compilar os Programas eBPF/XDP

Utilize `bash` (não `sh`) para executar os scripts:

```bash
cd script
chmod +x *.sh
bash compile.sh
```

Ao final, os arquivos objeto (`xdp_monitor_dfa.o`, `xdp_stateful.o` e `xdp_stateless.o`) serão listados na pasta `script/`.

### Passo 7 — Subir o Ambiente no Containerlab (`setup.sh`)

```bash
bash setup.sh
```

O script cria a bridge `br-lan`, executa `clab deploy -t ../topologia.yml --reconfigure`, ativa o roteamento no gateway e instala o Mosquitto e as bibliotecas Python nos contêineres.

### Passo 8 — Executar `run_all.sh` por 10 Minutos (`600 s`)

Antes de iniciar, confirme que a duração padrão em `run_all.sh` está definida como `600` segundos (10 minutos por ensaio):

```bash
grep -n "DURACAO_PADRAO" run_all.sh
```

Se estiver diferente de `600` (por exemplo, `300`), ajuste com:

```bash
sed -i 's/DURACAO_PADRAO=[0-9]\+/DURACAO_PADRAO=600/' run_all.sh
```

O `run_all.sh` executa os **12 ensaios** (`off`, `iptables`, `stateful`, `dfa` × `legitimo`, `atacante`, `todos`), levando cerca de **2 horas** no total (`12 × 600 s` + intervalos de coleta e limpeza). Recomenda-se rodar em sessão persistente:

**Com `nohup`:**

```bash
nohup bash ./run_all.sh > execucao_10min.log 2>&1 &
tail -f execucao_10min.log
```

**Ou com `tmux`:**

```bash
tmux new -s experimentos
bash ./run_all.sh
```

*(Para desanexar do `tmux` sem encerrar o teste: `Ctrl+B` e depois `D`.)*

Ao término de cada ensaio, são gerados os arquivos correspondentes na pasta de execução:
- `relatorio_final_<defesa>_<cenario>.md`
- `captura_<defesa>_<cenario>.pcap`
- `grafico_<defesa>_<cenario>.png`

*(Para rodar um único ensaio isolado de 10 minutos, use por exemplo: `bash ./rodar_experimento.sh --dfa --todos --duracao 600 && python3 gerar_graficos.py`.)*
