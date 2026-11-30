# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** XDP | **Cenário:** TODOS

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 1024 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 46.46% | RAM: 75.38 MiB
* **Broker (Alvo):** CPU: 12.46% | RAM: 23.29 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 92.82% (1021 conexões de 1100 tentativas)
* **Fluxos Bloqueados na Borda (XDP):** 0 conexões contidas
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** 0.00% (111 entregues de 111 enviadas)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** Média: 99.70 ms | P95: 277.89 ms

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 148.12 kbps
* **Pacotes por Segundo:** 219.84 pps
