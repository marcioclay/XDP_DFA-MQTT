# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** DFA | **Cenário:** LEGITIMO

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 5 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 0.68% | RAM: 7.85 MiB
* **Broker (Alvo):** CPU: 108.51% | RAM: 14.61 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** — (Sem ataque no cenário)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** 0.00% (445 entregues de 445 enviadas)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** Média: 14.46 ms | P95: 42.83 ms

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 3.77 kbps
* **Pacotes por Segundo:** 4.55 pps
