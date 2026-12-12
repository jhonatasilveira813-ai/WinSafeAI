# WinSafeAI — versão integrada

Filtro de cotações pré-jogo para vitória simples (mandante/visitante), com alertas opcionais pelo Telegram.

## Importante
Esta versão **filtra odds disponíveis**; ela não calcula probabilidade real de vitória, não é recomendação garantida e não faz apostas. O campo de indicador fica como "não calculado" até que exista um modelo validado com dados históricos e testes.

## Instalação no Windows / PowerShell

1. Faça uma cópia de segurança da pasta atual `WinSafeAI`.
2. Extraia os arquivos deste pacote para uma pasta nova ou substitua os arquivos correspondentes na pasta existente.
3. Preserve seu `.env` atual. **Não substitua por `.env.example`**, pois o `.env` contém suas credenciais privadas.
4. No terminal, com a pasta do projeto aberta:

```powershell
python -m pip install -r requirements.txt
python main.py
```

Se o ambiente virtual já estiver ativo, o prompt começa com `(.venv)`.

## Configuração do .env

Confira se existem suas chaves privadas e estas opções:

```ini
API_FOOTBALL_HOST=v3.football.api-sports.io
MIN_ODDS=1.20
MAX_ODDS=1.50
DEMO_MODE=false
TIMEZONE=America/Sao_Paulo
SCAN_DAYS_AHEAD=0
MAX_ODDS_PAGES=1
SEND_TELEGRAM=true
```

Não compartilhe o conteúdo completo do `.env`. Nunca envie API key ou token do Telegram em prints.

## Consumo da API

A chamada `/status` é usada para verificar a conta; a documentação da API informa que ela não consome a quota diária. Cada página consultada em `/odds` consome uma requisição. A consulta padrão é somente para a data atual e uma página, para limitar o uso do plano Free.

A API-Football informa que odds pré-jogo podem estar disponíveis de 1 a 14 dias antes do jogo, variam por competição e casa de apostas, e a resposta é paginada em 10 partidas por página. Por isso, ausência de resultados não significa necessariamente erro no programa.

## Telegram e duplicatas

O programa envia alertas somente se `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` e `SEND_TELEGRAM=true` estiverem configurados. As chaves dos alertas enviados ficam em `data/sent_alerts.json`. Para permitir novos alertas do zero, pare o programa e substitua o conteúdo desse arquivo por `[]`.

## Limitações atuais

- Mercado analisado: Match Winner / 1X2, apenas mandante ou visitante; empate é ignorado.
- Não avalia escalações, lesões, forma recente, estatísticas, valor esperado ou probabilidade.
- Não executa apostas.
- A melhor cotação é escolhida entre as casas retornadas pela API, mas a disponibilidade e a atualização dependem da cobertura do provedor.
- Execute manualmente primeiro; não configure agendamento automático antes de validar consumo e resultados.
