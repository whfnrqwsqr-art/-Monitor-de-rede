# Monitor de rede com mapa (MVP)

Monitoramento estilo The Dude: os dispositivos aparecem na posição real num mapa,
com a cor mudando ao vivo conforme o ping.

- **Verde**: ativo · **Amarelo**: atenção (perda de pacotes ou latência ≥ 100 ms) · **Vermelho**: fora do ar · **Cinza**: sem dados
- Ping assíncrono a cada 30 s, pensado para até ~1000 dispositivos
- Atualização em tempo real via WebSocket (sem recarregar a página)
- Clique em "+ Adicionar dispositivo" e depois no mapa para cadastrar
- Arraste um marcador para corrigir a posição (salva na hora)
- Clique no marcador para ver latência, perda e o gráfico das últimas 24 h
- Camadas de mapa e satélite (OpenStreetMap + Esri), sem chave de API

## Rodar com Docker (recomendado)

```bash
docker compose up -d --build
```

Abra http://IP-DO-SERVIDOR:8000

## Rodar sem Docker (Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
sudo .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

O ping usa ICMP "raw", que precisa de root. Para rodar **sem root**, libere o ping
não privilegiado e desligue o modo privilegiado:

```bash
sudo sysctl -w net.ipv4.ping_group_range="0 2147483647"
MONITOR_PRIVILEGED=0 uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Importar muitos dispositivos de uma vez

Monte um CSV como `exemplo_dispositivos.csv` (colunas `name,address,lat,lng,kind`) e rode,
com o servidor no ar:

```bash
python import_csv.py meus_dispositivos.csv http://localhost:8000
```

Tipos aceitos em `kind`: `router`, `switch`, `radio`, `olt`, `server`, `other`.

## Ajustes (variáveis de ambiente)

| Variável | Padrão | O que faz |
|---|---|---|
| `MONITOR_INTERVAL` | 30 | Segundos entre ciclos de ping |
| `MONITOR_PING_COUNT` | 3 | Pacotes por dispositivo em cada ciclo |
| `MONITOR_PING_TIMEOUT` | 1 | Tempo limite por pacote (s) |
| `MONITOR_WARN_RTT` | 100 | Latência (ms) a partir da qual fica amarelo |
| `MONITOR_DOWN_AFTER` | 2 | Ciclos seguidos sem resposta até ficar vermelho |
| `MONITOR_CONCURRENCY` | 200 | Pings simultâneos |
| `MONITOR_PRIVILEGED` | 1 | 1 = raw socket (root); 0 = ping não privilegiado |
| `MONITOR_HISTORY_DAYS` | 7 | Dias de histórico guardados |
| `MONITOR_DB` | data/monitor.db | Arquivo do banco SQLite |

## API

| Método | Rota | Uso |
|---|---|---|
| GET | `/api/devices` | Lista dispositivos com status |
| POST | `/api/devices` | Cria `{name, address, lat, lng, kind, enabled}` |
| PATCH | `/api/devices/{id}` | Altera campos (ex.: só `lat`/`lng`) |
| DELETE | `/api/devices/{id}` | Remove o dispositivo e o histórico |
| GET | `/api/devices/{id}/history?hours=24` | Histórico de latência/perda |
| WS | `/ws` | Envia `snapshot`, `status`, `device` e `deleted` |

A documentação interativa fica em http://localhost:8000/docs

## Estrutura

```
app/main.py          API REST + WebSocket
app/poller.py        Coletor de ping (regras de verde/amarelo/vermelho)
app/db.py            Banco SQLite
app/static/index.html  Mapa (Leaflet)
import_csv.py        Importação em massa
```

## Trocar para Google Maps depois

Todo o código do mapa fica num bloco marcado em `index.html`
("Mapa (trocar este bloco para usar Google Maps)"): criação do mapa, das camadas e
dos marcadores. Com uma chave de API do Google (e um Map ID), basta trocar esse bloco
pela Google Maps JavaScript API, usando `AdvancedMarkerElement` com `gmpDraggable`.
O backend não muda.

## Próximas etapas

1. ~~MVP: cadastro, ping, mapa ao vivo~~ (este projeto)
2. Links entre dispositivos (linhas no mapa) + SNMP para tráfego
3. API do MikroTik: vizinhos, GPS, sinal wireless
4. Alertas (Telegram, e-mail, WhatsApp) e usuários

## Instalador para Windows (.exe)

O instalador precisa ser gerado num computador Windows (64 bits):

1. Instale o **Python 3.12** (https://www.python.org/downloads/, marque "Add python.exe to PATH")
   e o **Inno Setup 6** (https://jrsoftware.org/isdl.php).
2. Copie esta pasta para o Windows e dê dois cliques em `windows\build.bat`
   (ou rode no Prompt de Comando).
3. O instalador sai em `dist\MonitorRede-Setup-0.1.0.exe`.

O que o instalador faz:
- Instala em `C:\Program Files\MonitorRede`
- Faz o monitor iniciar junto com o Windows, em segundo plano (Agendador de Tarefas,
  conta SYSTEM, que tem permissão para o ping), e reiniciar sozinho se cair
- Opcionalmente libera a porta 8000 no Firewall para acesso de outros computadores
- Cria o atalho "Abrir Monitor de Rede" (abre http://localhost:8000)
- Guarda banco, configuração e log em `C:\ProgramData\MonitorRede`
  (`monitor.db`, `config.ini`, `monitor.log`). A desinstalação mantém o banco.

Para mudar porta, intervalo etc., edite `C:\ProgramData\MonitorRede\config.ini` e reinicie
o computador (ou, como administrador: `schtasks /End /TN MonitorRede` e
`schtasks /Run /TN MonitorRede`). Se mudar a porta, ajuste também a regra
"Monitor de Rede" do Firewall.

Se algo não funcionar, o primeiro lugar para olhar é `C:\ProgramData\MonitorRede\monitor.log`.
Antivírus às vezes desconfiam de executáveis gerados pelo PyInstaller; se isso acontecer,
adicione uma exceção para a pasta de instalação.

### Gerar o instalador pelo GitHub (sem precisar de um Windows)

1. Crie um repositório no GitHub e envie o conteúdo desta pasta (inclusive a pasta `.github`).
2. Abra a aba **Actions** do repositório: o fluxo "Gerar instalador Windows" roda sozinho
   (ou clique em "Run workflow").
3. Quando terminar (alguns minutos), abra a execução e baixe o artefato **MonitorRede-Setup**:
   é um .zip com o `MonitorRede-Setup-0.1.0.exe` dentro.
