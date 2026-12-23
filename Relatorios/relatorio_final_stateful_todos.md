# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** STATEFUL | **Cenário:** TODOS

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 77 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 106.31% | RAM: 6.81 MiB
* **Broker (Alvo):** CPU: 141.39% | RAM: 13.01 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 6.25% (64 conexões de 1024 tentativas)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** 71.65% (127 entregues de 448 enviadas)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** Média: 16.50 ms | P95: 49.01 ms

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 3.13 kbps
* **Pacotes por Segundo:** 3.92 pps
