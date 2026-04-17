"""Exemplo base: Agente de execução para Google Ads com FastAPI + OpenAI tool calling.

Requisitos:
- pip install fastapi uvicorn openai pydantic python-dotenv
- pip install google-ads

Observação:
Este arquivo é um esqueleto de produção inicial. As funções de mutação do Google Ads
estão simplificadas para focar na arquitetura de execução segura.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

app = FastAPI(title="Google Ads Jarvis", version="0.1.0")
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# ----------------------------
# Configurações de segurança
# ----------------------------
MAX_BUDGET_INCREASE_PCT = 20.0
ALLOWED_CUSTOMERS = {os.environ.get("GOOGLE_ADS_CUSTOMER_ID", "")}


class ExecuteRequest(BaseModel):
    instruction: str = Field(..., description="Comando operacional em linguagem natural")
    context: dict[str, Any] = Field(default_factory=dict)
    operator_id: str = Field(default="system")


class ExecuteResponse(BaseModel):
    status: str
    summary: str
    actions: list[dict[str, Any]]
    timestamp_utc: str


def guard_customer(customer_id: str) -> None:
    if customer_id not in ALLOWED_CUSTOMERS:
        raise HTTPException(status_code=403, detail=f"customer_id não permitido: {customer_id}")


def guard_budget_increase(percent: float) -> None:
    if percent <= 0 or percent > MAX_BUDGET_INCREASE_PCT:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Aumento de orçamento inválido ({percent}%). "
                f"Máximo permitido: {MAX_BUDGET_INCREASE_PCT}%"
            ),
        )


def update_campaign_bid_modifier(
    customer_id: str,
    campaign_id: str,
    bid_modifier_percent: float,
) -> dict[str, Any]:
    """Placeholder para mutação real da Google Ads API."""
    guard_customer(customer_id)
    if abs(bid_modifier_percent) > 50:
        raise HTTPException(status_code=422, detail="bid modifier fora da política (±50%)")

    # Aqui entra o código real com Google Ads API (CampaignBidModifierService, etc.)
    return {
        "tool": "update_campaign_bid_modifier",
        "customer_id": customer_id,
        "campaign_id": campaign_id,
        "bid_modifier_percent": bid_modifier_percent,
        "result": "applied",
    }


def increase_campaign_budget(
    customer_id: str,
    campaign_id: str,
    increase_percent: float,
) -> dict[str, Any]:
    """Placeholder para mutação real de budget via Google Ads API."""
    guard_customer(customer_id)
    guard_budget_increase(increase_percent)

    # Aqui entraria CampaignBudgetService.mutate_campaign_budgets(...)
    return {
        "tool": "increase_campaign_budget",
        "customer_id": customer_id,
        "campaign_id": campaign_id,
        "increase_percent": increase_percent,
        "result": "applied",
    }


def query_campaign_performance(
    customer_id: str,
    campaign_id: str,
    lookback_hours: int,
) -> dict[str, Any]:
    """Placeholder para leitura via GAQL."""
    guard_customer(customer_id)
    if lookback_hours <= 0 or lookback_hours > 168:
        raise HTTPException(status_code=422, detail="lookback_hours deve estar entre 1 e 168")

    # Aqui entraria GoogleAdsService.search_stream(...) com GAQL.
    return {
        "tool": "query_campaign_performance",
        "customer_id": customer_id,
        "campaign_id": campaign_id,
        "lookback_hours": lookback_hours,
        "metrics": {
            "impressions": 12000,
            "clicks": 420,
            "conversions": 31,
            "cost_micros": 258000000,
        },
    }


TOOLS = [
    {
        "type": "function",
        "name": "update_campaign_bid_modifier",
        "description": "Ajusta bid modifier percentual da campanha quando necessário.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "campaign_id": {"type": "string"},
                "bid_modifier_percent": {"type": "number"},
            },
            "required": ["customer_id", "campaign_id", "bid_modifier_percent"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "increase_campaign_budget",
        "description": "Aumenta orçamento da campanha respeitando limites de risco.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "campaign_id": {"type": "string"},
                "increase_percent": {"type": "number"},
            },
            "required": ["customer_id", "campaign_id", "increase_percent"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "query_campaign_performance",
        "description": "Consulta performance recente para embasar decisão de automação.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "campaign_id": {"type": "string"},
                "lookback_hours": {"type": "integer"},
            },
            "required": ["customer_id", "campaign_id", "lookback_hours"],
            "additionalProperties": False,
        },
    },
]


def execute_tool(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    if tool_name == "update_campaign_bid_modifier":
        return update_campaign_bid_modifier(**args)
    if tool_name == "increase_campaign_budget":
        return increase_campaign_budget(**args)
    if tool_name == "query_campaign_performance":
        return query_campaign_performance(**args)

    raise HTTPException(status_code=400, detail=f"Tool não suportada: {tool_name}")


@app.post("/agent/execute", response_model=ExecuteResponse)
def agent_execute(payload: ExecuteRequest) -> ExecuteResponse:
    system_prompt = (
        "Você é um agente operacional de Google Ads. "
        "Sempre escolha tools quando houver ação objetiva. "
        "Nunca invente resultados: use apenas dados retornados pelas tools."
    )

    response = client.responses.create(
        model="gpt-5-mini",
        instructions=system_prompt,
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            f"Instruction: {payload.instruction}\n"
                            f"Context: {json.dumps(payload.context, ensure_ascii=False)}"
                        ),
                    }
                ],
            }
        ],
        tools=TOOLS,
    )

    actions: list[dict[str, Any]] = []

    for item in response.output:
        if item.type == "function_call":
            args = json.loads(item.arguments)
            result = execute_tool(item.name, args)
            actions.append({"tool": item.name, "args": args, "result": result})

    if not actions:
        summary = "Nenhuma ação executável foi identificada; revise instrução/contexto."
        status = "no_action"
    else:
        summary = f"{len(actions)} ação(ões) executada(s) com sucesso."
        status = "ok"

    return ExecuteResponse(
        status=status,
        summary=summary,
        actions=actions,
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
