# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** IPTABLES | **Cenário:** TODOS

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 439 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 46.58% | RAM: 9.44 MiB
* **Broker (Alvo):** CPU: 96.49% | RAM: 16.89 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 42.29% (433 conexões de 1024 tentativas)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** 0.00% (445 entregues de 445 enviadas)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** Média: 17.04 ms | P95: 56.78 ms

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 7.81 kbps
* **Pacotes por Segundo:** 10.25 pps
