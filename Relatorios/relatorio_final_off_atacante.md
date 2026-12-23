# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** OFF | **Cenário:** ATACANTE

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 1024 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 3.61% | RAM: 9.88 MiB
* **Broker (Alvo):** CPU: 108.96% | RAM: 18.36 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 100.00% (1024 conexões de 1024 tentativas)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** — (Sem sensores no cenário)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** —

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 50.49 kbps
* **Pacotes por Segundo:** 74.97 pps
