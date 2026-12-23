#!/bin/bash
set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"
TOPOLOGIA_FILE="$PROJECT_DIR/topologia.yml"

echo "[0/6] Limpando instâncias anteriores do Containerlab..."
sudo clab destroy -t "$TOPOLOGIA_FILE" --cleanup 2>/dev/null || true
docker rm -f $(docker ps -aq -f name=clab-seg) 2>/dev/null || true

echo "[1/6] Criando a bridge 'br-lan' no host..."
if ! ip link show br-lan > /dev/null 2>&1; then
    sudo ip link add name br-lan type bridge
    sudo ip link set dev br-lan up
fi

echo "[2/6] Subindo a topologia no Containerlab..."
sudo clab deploy -t "$TOPOLOGIA_FILE" --reconfigure

echo "[3/6] Configurando Gateway (Instalando pacotes, NAT e MTU)..."
docker exec clab-seg-gateway bash -c '
    echo "nameserver 8.8.8.8" > /etc/resolv.conf && \
    echo "Acquire::ForceIPv4 \"true\";" > /etc/apt/apt.conf.d/99force-ipv4 && \
    export DEBIAN_FRONTEND=noninteractive && \
    apt-get update -qq && \
    apt-get install -y -qq iptables tcpdump tshark python3 python3-pip python3-paho-mqtt && \
    sysctl -w net.ipv4.ip_forward=1 && \
    iptables -P FORWARD ACCEPT && \
    iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE && \
    iptables -t mangle -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
'

echo "[4/6] Configurando Broker MQTT..."
docker exec clab-seg-mqtt bash -c '
    echo "nameserver 8.8.8.8" > /etc/resolv.conf && \
    echo "Acquire::ForceIPv4 \"true\";" > /etc/apt/apt.conf.d/99force-ipv4 && \
    export DEBIAN_FRONTEND=noninteractive && \
    apt-get update -qq && \
    apt-get install -y -qq iproute2 mosquitto mosquitto-clients tshark python3 python3-pip && \
    mkdir -p /etc/mosquitto /var/log/mosquitto /var/run/mosquitto && \
    cp /scripts/mosquitto.conf /etc/mosquitto/mosquitto.conf && \
    chmod 644 /etc/mosquitto/mosquitto.conf && \
    mosquitto -c /etc/mosquitto/mosquitto.conf -d
'

echo "[5/6] Configurando a Frota Expandida (6 Nós de Medição)..."
for sensor in clab-seg-sensor-evento-1 clab-seg-sensor-evento-2 clab-seg-sensor-sub clab-seg-sensor-jitter-1 clab-seg-sensor-jitter-2 clab-seg-monitor-scheck; do
    echo " -> Instalando dependências em $sensor..."
    docker exec "$sensor" bash -c '
        echo "nameserver 8.8.8.8" > /etc/resolv.conf && \
        echo "Acquire::ForceIPv4 \"true\";" > /etc/apt/apt.conf.d/99force-ipv4 && \
        export DEBIAN_FRONTEND=noninteractive && \
        apt-get update -qq && \
        apt-get install -y -qq iproute2 python3 python3-pip python3-paho-mqtt mosquitto-clients iputils-ping
    '
done

echo "[6/6] Configurando Atacante Distribuído (8 IPs na Botnet)..."
docker exec clab-seg-atacante bash -c '
    echo "nameserver 8.8.8.8" > /etc/resolv.conf && \
    echo "Acquire::ForceIPv4 \"true\";" > /etc/apt/apt.conf.d/99force-ipv4 && \
    export DEBIAN_FRONTEND=noninteractive && \
    apt-get update -qq && \
    apt-get install -y -qq iproute2 iptables python3 hping3 iperf3 iputils-ping && \
    for i in {21..27}; do ip addr add 10.0.1.$i/16 dev eth1 2>/dev/null || true; done
'

echo ""
echo "======================================================="
echo "[✓] Ambiente Multi-Bot com Frota Expandida pronto!"
echo "======================================================="
