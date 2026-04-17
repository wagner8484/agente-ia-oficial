# Google Ads Jarvis com OpenAI Tool Calling + FastAPI

Este guia descreve uma arquitetura prática para criar um agente que **executa ações de verdade** em campanhas Google Ads (não apenas responde texto).

## Objetivo

Construir um serviço que:

1. Recebe intenção do operador (ou evento automático de CRM/estoque/clima).
2. Usa o modelo da OpenAI com **tool calling nativo** para decidir a ação.
3. Executa a ação no backend (Google Ads API, APIs externas e regras de negócio).
4. Retorna resultado auditável (log + status + impacto esperado).

## Arquitetura recomendada

- **FastAPI**: camada HTTP e orquestração.
- **OpenAI Responses API** (com tools): raciocínio + seleção de ação.
- **Google Ads API**: alterações reais de campanha.
- **Worker/Queue (opcional)**: ações pesadas/assíncronas.
- **Banco de dados**: trilha de auditoria de chamadas, execução, rollback.

Fluxo resumido:

1. `POST /agent/execute` com contexto operacional.
2. Modelo recebe contexto + schema das tools.
3. Modelo chama função adequada (ex.: `increase_campaign_budget`).
4. Backend valida limites de segurança.
5. Backend executa Google Ads mutation.
6. Backend retorna resposta consolidada com IDs de operação.

## Segurança obrigatória (guardrails)

Antes de qualquer mutação em mídia paga:

- Limites por operação (ex.: no máximo +20% de orçamento por execução).
- Janela de execução (horário comercial / timezone da conta).
- Allowlist de customer_id e campaign_id.
- Circuit breaker (pausar automações quando taxa de erro subir).
- Dry-run para ambiente de homologação.
- Auditoria com `request_id`, `operator`, `tool_name`, `before`, `after`.

## Ferramentas (tool schemas) sugeridas

- `increase_campaign_budget`
- `update_campaign_bid_modifier`
- `pause_ad_group`
- `resume_ad_group`
- `add_keywords_bulk`
- `query_campaign_performance`

Cada schema deve validar:

- tipos;
- ranges;
- campos obrigatórios;
- unidades (porcentagem/valor monetário);
- timezone e período.

## Estratégia de execução “Jarvis”

1. O modelo **escolhe** tool.
2. O backend **não confia cegamente**: valida política de risco.
3. Se aprovado, executa.
4. Se reprovado, retorna bloqueio + motivo + alternativa segura.

## Eventos automáticos (triggers)

Exemplos:

- CRM detecta queda de leads > 30% nas últimas 2h.
- API de estoque informa ruptura.
- API de clima sinaliza chuva extrema na região-alvo.

Esses eventos podem chamar `POST /agent/execute` com metadados para o modelo decidir a ação correta.

## Próximos passos

1. Subir endpoint FastAPI base.
2. Configurar credenciais (OpenAI + Google Ads OAuth2).
3. Implementar 2 tools críticas primeiro (`query` + `adjust bid`).
4. Adicionar logs e rollback.
5. Evoluir para automações por evento.

Consulte o arquivo `examples/fastapi_google_ads_jarvis.py` para um esqueleto funcional inicial.
