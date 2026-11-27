#!/usr/bin/env python3
"""
sensor.py (v4 - com suporte a QoS via argumento)

- Adicionado suporte ao argumento --qos (0 ou 1) na linha de comando.
- O QoS configurado é aplicado em todas as chamadas de publicações MQTT.
"""
import time
import random
import sys
import os
import csv
import argparse
import paho.mqtt.client as mqtt

BROKER_HOST = "10.0.2.10"
BROKER_PORT = 1883
LATENCIA_CSV = "/scripts/latencia_mensagens.csv"
ENVIOS_CSV_POR_PERFIL = {
    "evento": "/scripts/envios_evento.csv",
    "jitter": "/scripts/envios_jitter.csv",
}


def montar_payload(seq, conteudo):
    return f"seq={seq};ts={time.time():.6f};data={conteudo}"


def parsear_payload(payload_str):
    try:
        partes = dict(p.split("=", 1) for p in payload_str.split(";", 2) if "=" in p)
        seq = int(partes.get("seq")) if "seq" in partes else None
        ts = float(partes.get("ts")) if "ts" in partes else None
        data = partes.get("data", payload_str)
        return seq, ts, data
    except Exception:
        return None, None, payload_str


def init_csv_com_header(caminho, header):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)


def log_latencia(topico, seq, ts_envio, latencia_ms):
    with open(LATENCIA_CSV, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([f"{time.time():.6f}", topico, seq, ts_envio, f"{latencia_ms:.3f}"])


def log_envio(perfil, topico, seq, ts_envio):
    caminho = ENVIOS_CSV_POR_PERFIL[perfil]
    with open(caminho, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([topico, seq, f"{ts_envio:.6f}"])


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"[{userdata['id']}] Conectado ao Broker MQTT com sucesso!")
        if userdata['perfil'] == 'sub':
            client.subscribe("iot/#")
            print(f"[{userdata['id']}] Inscreveu-se no tópico 'iot/#'")
    else:
        print(f"[{userdata['id']}] Falha na conexão. Código: {rc}")


def on_message(client, userdata, msg):
    payload_str = msg.payload.decode(errors="replace")
    print(f"[{userdata['id']}] [MENSAGEM RECEBIDA] {msg.topic}: {payload_str}")

    if userdata['perfil'] != 'sub':
        return

    seq, ts_envio, _dado = parsear_payload(payload_str)
    if seq is None or ts_envio is None:
        return

    ts_recebimento = time.time()
    latencia_ms = (ts_recebimento - ts_envio) * 1000.0
    log_latencia(msg.topic, seq, ts_envio, latencia_ms)


def executar_sensor_evento(client, qos):
    topic = "iot/sensores/evento"
    perfil = "evento"

    total_enviadas = 0
    seq = 0

    seq += 1
    ts = time.time()
    client.publish(topic, montar_payload(seq, "STATUS: OK (Inicializado)"), qos=qos)
    log_envio(perfil, topic, seq, ts)
    print(f"[sensor_evento] Mensagem inicial enviada [seq={seq}, qos={qos}]. Entrando em modo standby...")

    ciclos = 0
    try:
        while True:
            time.sleep(30)
            ciclos += 1
            if ciclos % 2 == 0:
                print("[sensor_evento] ⚠️ EVENTO DETECTADO! Disparando rajada de alertas...")
                for i in range(1, 6):
                    seq += 1
                    conteudo = f"ALERTA_EMERGENCIA_INCENDIO_#{i}"
                    ts = time.time()
                    payload = montar_payload(seq, conteudo)
                    client.publish(topic, payload, qos=qos)
                    log_envio(perfil, topic, seq, ts)
                    total_enviadas += 1
                    print(f"  -> Publicado [seq={seq}, Total Enviadas: {total_enviadas}, qos={qos}]: {conteudo}")
                    time.sleep(0.2)
            else:
                print("[sensor_evento] Mantendo sessão em silêncio (Keep-Alive)...")
    except KeyboardInterrupt:
        print(f"\n[Estatísticas Finais - sensor_evento]")
        print(f"Total de Mensagens Enviadas: {total_enviadas} (última seq={seq})")


def executar_sensor_jitter(client, qos):
    topic = "iot/sensores/clima"
    perfil = "jitter"
    seq = 0
    total_enviadas = 0

    try:
        while True:
            temp = round(random.uniform(22.0, 35.0), 2)
            umid = round(random.uniform(45.0, 85.0), 2)
            seq += 1
            conteudo = f"temp={temp}C,umid={umid}%"
            ts = time.time()
            payload = montar_payload(seq, conteudo)

            client.publish(topic, payload, qos=qos)
            log_envio(perfil, topic, seq, ts)
            total_enviadas += 1
            print(f"[sensor_jitter] [seq={seq}] Publicado [Total Enviadas: {total_enviadas}, qos={qos}]: {conteudo}")

            atraso = random.randint(3, 18)
            print(f"  -> Jitter de rede: aguardando {atraso}s...")
            time.sleep(atraso)
    except KeyboardInterrupt:
        print(f"\n[Estatísticas Finais - sensor_jitter]")
        print(f"Total de Mensagens Enviadas: {total_enviadas} (última seq={seq})")


def main():
    parser = argparse.ArgumentParser(description="Cliente IoT MQTT Unificado com Métricas e QoS")
    parser.add_argument("--perfil", choices=["evento", "sub", "jitter"], required=True, help="Perfil de tráfego do sensor")
    parser.add_argument("--qos", type=int, choices=[0, 1], default=1, help="Nível de QoS MQTT (0 ou 1)")
    args = parser.parse_args()

    if args.perfil == "sub":
        init_csv_com_header(LATENCIA_CSV, ["timestamp_recebimento", "topico", "seq", "ts_envio", "latencia_ms"])
    else:
        init_csv_com_header(ENVIOS_CSV_POR_PERFIL[args.perfil], ["topico", "seq", "ts_envio"])

    client_id = f"sensor_{args.perfil}_01"
    client = mqtt.Client(client_id=client_id, clean_session=True, userdata={'id': client_id, 'perfil': args.perfil})
    client.on_connect = on_connect
    client.on_message = on_message

    try:
        if args.perfil == "sub":
            client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
            client.loop_forever()
        elif args.perfil == "evento":
            client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
            client.loop_start()
            executar_sensor_evento(client, args.qos)
        elif args.perfil == "jitter":
            client.connect(BROKER_HOST, BROKER_PORT, keepalive=30)
            client.loop_start()
            executar_sensor_jitter(client, args.qos)

    except KeyboardInterrupt:
        print(f"\n[{client_id}] Encerrando conexao...")
        client.disconnect()
    except Exception as e:
        print(f"[{client_id}] Erro: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

