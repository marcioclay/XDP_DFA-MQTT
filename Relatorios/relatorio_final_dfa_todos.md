# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** DFA | **Cenário:** TODOS

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 77 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 37.94% | RAM: 8.10 MiB
* **Broker (Alvo):** CPU: 135.20% | RAM: 13.69 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 6.25% (64 conexões de 1024 tentativas)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** 0.00% (451 entregues de 451 enviadas)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** Média: 15.66 ms | P95: 36.46 ms

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 4.37 kbps
* **Pacotes por Segundo:** 5.40 pps
