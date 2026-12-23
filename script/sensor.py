#!/usr/bin/env python3
import argparse
import csv
import fcntl
import os
import socket
import sys
import time
import paho.mqtt.client as mqtt

BROKER_HOST = "10.0.2.10"
BROKER_PORT = 1883
LATENCIA_CSV = "/scripts/latencia_mensagens.csv"
ENVIOS_CSV_POR_PERFIL = {
    "evento": "/scripts/envios_evento.csv",
    "jitter": "/scripts/envios_jitter.csv",
}

running = True


def montar_payload(seq, conteudo):
    return f"seq={seq};ts={time.time():.6f};data={conteudo}"


def parsear_payload(payload_str):
    try:
        partes = dict(p.split("=", 1) for p in payload_str.split(";", 2) if "=" in p)
        return int(partes.get("seq")), float(partes.get("ts")), partes.get("data", payload_str)
    except Exception:
        return None, None, payload_str


def init_csv_com_header(caminho, header):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, mode="a+", newline="", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.seek(0)
            if not f.read(1):
                csv.writer(f).writerow(header)
                f.flush()
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def append_csv_row(caminho, row):
    with open(caminho, mode="a", newline="", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            csv.writer(f).writerow(row)
            f.flush()
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def log_latencia(topico, seq, ts_envio, latencia_ms):
    append_csv_row(
        LATENCIA_CSV,
        [f"{time.time():.6f}", topico, seq, f"{ts_envio:.6f}", f"{latencia_ms:.3f}"],
    )


def log_envio(perfil, topico, seq, ts_envio):
    append_csv_row(
        ENVIOS_CSV_POR_PERFIL[perfil],
        [topico, seq, f"{ts_envio:.6f}"],
    )


def on_connect(client, userdata, flags, rc):
    if rc == 0 and userdata.get("perfil") == "sub":
        client.subscribe("iot/#", qos=1)


def on_message(client, userdata, msg):
    if userdata.get("perfil") != "sub":
        return
    payload_str = msg.payload.decode(errors="replace")
    seq, ts_envio, _ = parsear_payload(payload_str)
    if seq is not None and ts_envio is not None:
        latencia_ms = max(0.0, (time.time() - ts_envio) * 1000.0)
        log_latencia(msg.topic, seq, ts_envio, latencia_ms)


def executar_sensor_evento(client, qos):
    topic = "iot/sensores/evento"
    perfil = "evento"
    seq = 0
    try:
        while running:
            for i in range(1, 6):
                if not running:
                    return
                seq += 1
                ts = time.time()
                client.publish(topic, montar_payload(seq, f"ALERTA_#{i}"), qos=qos)
                log_envio(perfil, topic, seq, ts)
                time.sleep(0.2)
            for _ in range(30):
                if not running:
                    return
                time.sleep(1)
    except KeyboardInterrupt:
        pass


def executar_sensor_jitter(client, qos):
    topic = "iot/sensores/clima"
    perfil = "jitter"
    seq = 0
    try:
        while running:
            seq += 1
            ts = time.time()
            client.publish(topic, montar_payload(seq, "temp=25.0C"), qos=qos)
            log_envio(perfil, topic, seq, ts)
            for _ in range(5):
                if not running:
                    return
                time.sleep(1)
    except KeyboardInterrupt:
        pass


def criar_cliente_mqtt(client_id, perfil):
    try:
        from paho.mqtt.enums import CallbackAPIVersion
        return mqtt.Client(
            callback_api_version=CallbackAPIVersion.VERSION1,
            client_id=client_id,
            clean_session=True,
            userdata={"id": client_id, "perfil": perfil},
        )
    except ImportError:
        return mqtt.Client(
            client_id=client_id,
            clean_session=True,
            userdata={"id": client_id, "perfil": perfil},
        )


def main():
    global running
    parser = argparse.ArgumentParser()
    parser.add_argument("--perfil", choices=["evento", "sub", "jitter"], required=True)
    parser.add_argument("--qos", type=int, choices=[0, 1], default=1)
    args = parser.parse_args()

    if args.perfil == "sub":
        init_csv_com_header(
            LATENCIA_CSV,
            ["timestamp_recebimento", "topico", "seq", "ts_envio", "latencia_ms"],
        )
    else:
        init_csv_com_header(
            ENVIOS_CSV_POR_PERFIL[args.perfil],
            ["topico", "seq", "ts_envio"],
        )

    client_id = f"sensor_{socket.gethostname()}_{args.perfil}_{os.getpid()}"
    client = criar_cliente_mqtt(client_id, args.perfil)
    client.on_connect = on_connect
    client.on_message = on_message

    keepalive = 30 if args.perfil == "jitter" else 60
    client.connect(BROKER_HOST, BROKER_PORT, keepalive=keepalive)

    try:
        if args.perfil == "sub":
            client.loop_forever()
        elif args.perfil == "evento":
            client.loop_start()
            executar_sensor_evento(client, args.qos)
        elif args.perfil == "jitter":
            client.loop_start()
            executar_sensor_jitter(client, args.qos)
    except KeyboardInterrupt:
        running = False
    finally:
        running = False
        try:
            client.loop_stop()
            client.disconnect()
        except Exception:
            pass
        sys.exit(0)


if __name__ == "__main__":
    main()
