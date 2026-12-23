# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** OFF | **Cenário:** LEGITIMO

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 5 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 2.76% | RAM: 9.76 MiB
* **Broker (Alvo):** CPU: 130.98% | RAM: 14.34 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** — (Sem ataque no cenário)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** 0.00% (443 entregues de 443 enviadas)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** Média: 10.59 ms | P95: 24.80 ms

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 3.83 kbps
* **Pacotes por Segundo:** 4.62 pps
