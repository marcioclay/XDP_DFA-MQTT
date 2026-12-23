# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** STATEFUL | **Cenário:** ATACANTE

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 72 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 56.91% | RAM: 13.00 MiB
* **Broker (Alvo):** CPU: 91.38% | RAM: 13.50 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 84.21% (64 conexões de 76 tentativas)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** — (Sem sensores no cenário)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** —

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 0.15 kbps
* **Pacotes por Segundo:** 0.21 pps
