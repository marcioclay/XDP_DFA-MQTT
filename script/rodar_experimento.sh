#!/bin/bash
# ==============================================================================
# rodar_experimento.sh - Foco EXCLUSIVO em 6 Métricas (Frota Expandida)
# ==============================================================================
set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

DEFESA="dfa"
CENARIO="todos"
DURACAO=600

while [[ "$#" -gt 0 ]]; do
    case $1 in
        --off|--iptables|--stateless|--stateful|--dfa) DEFESA="${1:2}" ;;
        --legitimo|--atacante|--todos) CENARIO="${1:2}" ;;
        --duracao) DURACAO="$2"; shift ;;
        *) echo "Parâmetro desconhecido: $1"; exit 1 ;;
    esac
    shift
done

NOME_PCAP="captura_${DEFESA}_${CENARIO}.pcap"
CONTAINER_PCAP="/scripts/${NOME_PCAP}"

NCONN_CSV="${SCRIPT_DIR}/nconn_series.csv"
RECURSOS_CSV="${SCRIPT_DIR}/recursos_series.csv"
LATENCIA_CSV="${SCRIPT_DIR}/latencia_mensagens.csv"
ENVIOS_EVENTO_CSV="${SCRIPT_DIR}/envios_evento.csv"
ENVIOS_JITTER_CSV="${SCRIPT_DIR}/envios_jitter.csv"
TENTATIVAS_ATAQUE_CSV="${SCRIPT_DIR}/ataque_tentativas.csv"

echo "======================================================="
echo " 🚀 EXECUTANDO EXPERIMENTO - FROTA EXPANDIDA"
echo " Defesa:  ${DEFESA^^} | Cenário: ${CENARIO^^} | Duração: ${DURACAO}s"
echo "======================================================="

echo "[1/7] Limpando ambiente, processos e garantindo rotas..."
for node in clab-seg-atacante clab-seg-sensor-evento-1 clab-seg-sensor-evento-2 clab-seg-sensor-jitter-1 clab-seg-sensor-jitter-2 clab-seg-monitor-scheck; do
    docker exec "$node" pkill -9 -f python3 2>/dev/null || true
done
sleep 1
docker exec clab-seg-sensor-sub pkill -9 -f python3 2>/dev/null || true
docker exec clab-seg-gateway pkill -9 -f tcpdump 2>/dev/null || true
docker exec clab-seg-mqtt pkill -9 -f mosquitto 2>/dev/null || true
sleep 1

# Garante conectividade interna antes de iniciar o ensaio
sudo iptables -C FORWARD -i br-lan -o br-lan -j ACCEPT 2>/dev/null || sudo iptables -I FORWARD -i br-lan -o br-lan -j ACCEPT

docker exec clab-seg-gateway bash -c '
    sysctl -w net.ipv4.ip_forward=1 >/dev/null && \
    ip link set dev eth2 up && ip link set dev eth1 up && \
    ip addr add 10.0.1.1/16 dev eth2 2>/dev/null || true && \
    ip addr add 10.0.2.1/24 dev eth1 2>/dev/null || true
'

docker exec clab-seg-mqtt bash -c '
    ip link set dev eth1 up && \
    ip addr add 10.0.2.10/24 dev eth1 2>/dev/null || true && \
    ip route replace default via 10.0.2.1 dev eth1 && \
    chown -R mosquitto:mosquitto /var/log/mosquitto /var/run/mosquitto 2>/dev/null || true && \
    mosquitto -c /etc/mosquitto/mosquitto.conf -d
'

for pair in "clab-seg-sensor-evento-1:10" "clab-seg-sensor-evento-2:11" "clab-seg-sensor-sub:12" "clab-seg-sensor-jitter-1:13" "clab-seg-sensor-jitter-2:14" "clab-seg-monitor-scheck:15"; do
    node="${pair%%:*}"
    ip_last="${pair##*:}"
    docker exec "$node" bash -c "
        ip link set dev eth1 up && \
        ip addr add 10.0.1.${ip_last}/16 dev eth1 2>/dev/null || true && \
        ip route replace 10.0.2.0/24 via 10.0.1.1 dev eth1 && \
        ip route replace default via 10.0.1.1 dev eth1
    "
done

docker exec clab-seg-atacante bash -c '
    ip link set dev eth1 up && \
    for i in {20..27}; do ip addr add 10.0.1.$i/16 dev eth1 2>/dev/null || true; done && \
    ip route replace 10.0.2.0/24 via 10.0.1.1 dev eth1 && \
    ip route replace default via 10.0.1.1 dev eth1
'

rm -f "${LATENCIA_CSV}" "${ENVIOS_EVENTO_CSV}" "${ENVIOS_JITTER_CSV}" "${TENTATIVAS_ATAQUE_CSV}"
rm -f "${NCONN_CSV}" "${RECURSOS_CSV}" "${SCRIPT_DIR}/${NOME_PCAP}"
sleep 1

echo "[2/7] Aplicando defesa no Gateway ($DEFESA)..."
"${SCRIPT_DIR}/load_xdp.sh" "$DEFESA"

echo "[3/7] Iniciando tcpdump (Vazão) e Amostragens (Nconn, CPU/RAM)..."
docker exec -d clab-seg-gateway bash -c "tcpdump -U -i eth1 -n 'tcp port 1883' -w ${CONTAINER_PCAP} >/dev/null 2>&1"

echo "timestamp,nconn_estab" > "${NCONN_CSV}"
echo "timestamp,cpu_broker,ram_broker,cpu_gateway,ram_gateway" > "${RECURSOS_CSV}"

(
    trap "exit 0" TERM INT
    while true; do
        t_inicio=$(date +%s.%N)
        TS=$(date +%H:%M:%S)
        
        MQTT_PID=$(docker inspect -f "{{.State.Pid}}" clab-seg-mqtt 2>/dev/null || echo "0")
        NCONN=$(awk '$2 ~ /:075B$/ && $4 == "01"' /proc/${MQTT_PID}/net/tcp 2>/dev/null | wc -l || echo "0")
        echo "${TS},${NCONN}" >> "${NCONN_CSV}"
        
        STATS_MQTT=$(docker stats --no-stream --format '{{.CPUPerc}}|{{.MemUsage}}' clab-seg-mqtt 2>/dev/null || echo "0%|0MB")
        STATS_GW=$(docker stats --no-stream --format '{{.CPUPerc}}|{{.MemUsage}}' clab-seg-gateway 2>/dev/null || echo "0%|0MB")
        
        CPU_MQTT=$(echo "$STATS_MQTT" | cut -d'|' -f1)
        RAM_MQTT=$(echo "$STATS_MQTT" | cut -d'|' -f2 | cut -d'/' -f1 | xargs)
        CPU_GW=$(echo "$STATS_GW" | cut -d'|' -f1)
        RAM_GW=$(echo "$STATS_GW" | cut -d'|' -f2 | cut -d'/' -f1 | xargs)
        
        echo "${TS},${CPU_MQTT},${RAM_MQTT},${CPU_GW},${RAM_GW}" >> "${RECURSOS_CSV}"
        
        t_fim=$(date +%s.%N)
        dormir=$(awk -v s="$t_inicio" -v e="$t_fim" "BEGIN { d = 1 - (e - s); print (d > 0 ? d : 0) }")
        sleep "$dormir"
    done
) &
AMOSTRAGEM_PID=$!

if [[ "$CENARIO" == "legitimo" || "$CENARIO" == "todos" ]]; then
    echo "[4/7] Disparando Frota Expandida de Sensores Legítimos..." 
    docker exec -d clab-seg-sensor-sub python3 /scripts/sensor.py --perfil sub
    sleep 2
    docker exec -d clab-seg-sensor-evento-1 python3 /scripts/sensor.py --perfil evento
    docker exec -d clab-seg-sensor-evento-2 python3 /scripts/sensor.py --perfil evento
    docker exec -d clab-seg-sensor-jitter-1 python3 /scripts/sensor.py --perfil jitter
    docker exec -d clab-seg-sensor-jitter-2 python3 /scripts/sensor.py --perfil jitter
fi

if [[ "$CENARIO" == "atacante" || "$CENARIO" == "todos" ]]; then
    echo "[5/7] Disparando Ataque SlowTT Distribuído (Multi-Bot)..." 
    docker exec -d clab-seg-atacante bash -c "python3 /scripts/slowtt_attack.py -c 1024 -wt 45"
else
    echo "[5/7] Cenário legítimo: ataque SlowTT não disparado."
fi

echo "[6/7] Aguardando o tempo do experimento ($DURACAO segundos)..."
sleep "$DURACAO"

echo "[7/7] Encerrando captura e gerando o relatório final..."
kill "$AMOSTRAGEM_PID" 2>/dev/null || true
wait "$AMOSTRAGEM_PID" 2>/dev/null || true

for node in clab-seg-atacante clab-seg-sensor-evento-1 clab-seg-sensor-evento-2 clab-seg-sensor-jitter-1 clab-seg-sensor-jitter-2 clab-seg-monitor-scheck; do
    docker exec "$node" pkill -9 -f python3 2>/dev/null || true
done
sleep 1
docker exec clab-seg-sensor-sub pkill -9 -f python3 2>/dev/null || true
sleep 1

docker exec clab-seg-gateway pkill -f tcpdump 2>/dev/null || true
sleep 2

python3 "${SCRIPT_DIR}/gerar_relatorio.py" "$DEFESA" "$CENARIO"
