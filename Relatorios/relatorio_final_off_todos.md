# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** OFF | **Cenário:** TODOS

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 1024 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 36.39% | RAM: 9.33 MiB
* **Broker (Alvo):** CPU: 90.81% | RAM: 17.68 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 99.51% (1019 conexões de 1024 tentativas)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** 0.00% (455 entregues de 455 enviadas)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** Média: 17.23 ms | P95: 49.67 ms

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 51.01 kbps
* **Pacotes por Segundo:** 74.66 pps
