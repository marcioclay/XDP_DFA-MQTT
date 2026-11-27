#!/bin/bash
set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"
TOPOLOGIA_FILE="$PROJECT_DIR/topologia.yml"

# CORRIGIDO: entra em PROJECT_DIR antes de qualquer comando do Containerlab.
# O bind "./scripts:/scripts" do topologia.yml é resolvido pelo clab de
# forma relativa ao diretório de onde o comando é executado, não ao
# diretório onde o topologia.yml está. Sem este "cd", rodar o script de
# dentro da própria pasta scripts/ (em vez de PROJECT_DIR) faz o clab
# montar uma pasta vazia em /scripts em todos os containers, e qualquer
# comando que dependa de um arquivo ali (mosquitto.conf, sensor.py,
# slowtt_attack.py, etc.) falha silenciosamente ou com erro de "arquivo
# não encontrado".
cd "$PROJECT_DIR"

echo "[0/6] Limpando instâncias anteriores do Containerlab (se houver)..."
sudo clab destroy -t "$TOPOLOGIA_FILE" --cleanup 2>/dev/null || true
sudo clab destroy -n seg --cleanup 2>/dev/null || true

echo "[1/6] Criando a bridge 'br-lan' no host..."
if ! ip link show br-lan > /dev/null 2>&1; then
    sudo ip link add name br-lan type bridge
    sudo ip link set dev br-lan up
fi

echo "[2/6] Subindo a topologia no Containerlab..."
sudo clab deploy -t "$TOPOLOGIA_FILE" --reconfigure

echo "[3/6] Configurando rede e dependências no Gateway..."
docker exec clab-seg-gateway bash -c "
    sysctl -w net.ipv4.ip_forward=1 && \
    ip addr add 10.0.1.1/24 dev eth2 2>/dev/null || true && \
    ip addr add 10.0.2.1/24 dev eth1 2>/dev/null || true && \
    apt-get update -qq && \
    apt-get install -y -qq iptables tcpdump tshark python3 python3-pip python3-paho-mqtt 2>/dev/null || true
"
# CORRIGIDO: eth2 = LAN (10.0.1.0/24, liga a br-lan) e eth1 = DMZ
# (10.0.2.0/24, liga ao broker), conforme topologia.yml. A versão
# anterior colocava as duas IPs em eth0, que não é nenhum dos dois links
# definidos na topologia (eth0 é a interface de gerência automática do
# Containerlab) - isso deixava eth1 e eth2 sem IP, o gateway incapaz de
# rotear entre LAN e DMZ, o broker inalcançável, e o XDP (anexado em
# eth2 pelo load_xdp.sh) filtrando uma interface sem tráfego algum.

echo "[4/6] Configurando Broker MQTT (Cópia interna para ignorar restrições do vboxsf)..."
docker exec clab-seg-mqtt bash -c "
    export DEBIAN_FRONTEND=noninteractive && \
    apt-get update -qq && \
    apt-get install -y -qq iproute2 mosquitto mosquitto-clients tshark python3 python3-pip && \
    ip addr add 10.0.2.10/24 dev eth1 2>/dev/null || true && \
    ip route replace default via 10.0.2.1 && \
    mkdir -p /etc/mosquitto /var/log/mosquitto /var/run/mosquitto && \
    cp /scripts/mosquitto.conf /etc/mosquitto/mosquitto.conf && \
    chmod 644 /etc/mosquitto/mosquitto.conf && \
    mosquitto -c /etc/mosquitto/mosquitto.conf -d
"

echo "[5/6] Configurando a Frota Expandida de Sensores Legítimos e Monitor..."
for sensor in clab-seg-sensor-evento-1 clab-seg-sensor-evento-2 clab-seg-sensor-sub clab-seg-sensor-jitter-1 clab-seg-sensor-jitter-2 clab-seg-monitor-scheck; do
    ip_last=""
    case $sensor in
        "clab-seg-sensor-evento-1") ip_last="10" ;;
        "clab-seg-sensor-evento-2") ip_last="11" ;;
        "clab-seg-sensor-sub")      ip_last="12" ;;
        "clab-seg-sensor-jitter-1") ip_last="13" ;;
        "clab-seg-sensor-jitter-2") ip_last="14" ;;
        "clab-seg-monitor-scheck")  ip_last="15" ;;
    esac

    docker exec $sensor bash -c "
        export DEBIAN_FRONTEND=noninteractive && \
        apt-get update -qq && \
        apt-get install -y -qq iproute2 python3 python3-pip python3-paho-mqtt mosquitto-clients iputils-ping && \
        ip addr add 10.0.1.$ip_last/24 dev eth1 2>/dev/null || true && \
        ip route replace default via 10.0.1.1
    "
done

echo "[6/6] Configurando Atacante com Pool Multi-Bot (10.0.1.20 ate 10.0.1.50)..."
docker exec clab-seg-atacante bash -c "
    export DEBIAN_FRONTEND=noninteractive && \
    apt-get update -qq && \
    apt-get install -y -qq iproute2 iptables python3 hping3 iperf3 iputils-ping && \
    ip addr add 10.0.1.20/24 dev eth1 2>/dev/null || true && \
    for i in \$(seq 21 50); do ip addr add 10.0.1.\$i/24 dev eth1 2>/dev/null || true; done && \
    ip route replace default via 10.0.1.1
"

echo ""
echo "======================================================="
echo "[✓] Ambiente Multi-Bot com Frota Expandida pronto!"
echo "======================================================="
