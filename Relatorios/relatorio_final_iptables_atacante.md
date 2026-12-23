# 📊 Relatório das 6 Métricas Essenciais
**Defesa:** IPTABLES | **Cenário:** ATACANTE

### 1. Nconn (Exaustão de Soquetes)
* **Pico de Conexões no Broker:** 444 soquetes estabelecidos

### 2. Uso de CPU e RAM (Pico do Hardware)
* **Gateway (Filtro):** CPU: 45.35% | RAM: 9.42 MiB
* **Broker (Alvo):** CPU: 111.04% | RAM: 16.35 MiB

### 3. PDR do Atacante (Eficiência do Filtro)
* **Sucesso do Ataque (O que chegou vs Tentou):** 43.36% (444 conexões de 1024 tentativas)
*(Taxas próximas a 0% indicam que a defesa XDP descartou o ataque).*

### 4. Perda de Telemetria dos Sensores (Dano Colateral)
* **Perda de Dados Legítimos:** — (Sem sensores no cenário)

### 5. Latência (Atraso na Rede)
* **Tempo de Resposta MQTT (Fim-a-Fim):** —

### 6. Vazão (Throughput na Interface)
* **Largura de Banda:** 24.48 kbps
* **Pacotes por Segundo:** 34.55 pps
