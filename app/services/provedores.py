import asyncio
from typing import Protocol

from openai import APIError, AsyncOpenAI

class ProvedorAtendimento(Protocol):
    async def gerar(
        self,
        pergunta: str,
        historico: list[tuple[str, str]],
    ) -> str: ...


class FalhaProvedor(Exception):
    pass


class ProvedorSimulado:
    modo = "simulado"

    async def gerar(
        self,
        pergunta: str,
        historico: list[tuple[str, str]],
    ) -> str:
        contexto = " Com contexto anterior." if historico else ""
        return f"[Simulação] Sua pergunta sobre {pergunta} foi recebida.{contexto}"


class ProvedorOpenAI:
    modo = "openai"
    instrucoes = (
        "Você é um atendente educacional. Responda em português, de forma clara e "
        "concisa. Se perguntarem sobre informações institucionais específicas, "
        "como preços ou datas de turmas, oriente o aluno a confirmar diretamente "
        "com a instituição."
    )

    def __init__(
        self,
        api_key: str,
        modelo: str,
        cliente: AsyncOpenAI | None = None,
    ) -> None:
        self.modelo = modelo
        self.cliente = cliente or AsyncOpenAI(
            api_key=api_key,
            timeout=30.0,
            max_retries=0,
        )

    async def gerar(
        self,
        pergunta: str,
        historico: list[tuple[str, str]],
    ) -> str:
        entradas = []
        for pergunta_anterior, resposta_anterior in historico:
            entradas.extend(
                [
                    {"role": "user", "content": pergunta_anterior},
                    {"role": "assistant", "content": resposta_anterior},
                ]
            )
        entradas.append({"role": "user", "content": pergunta})

        try:
            resultado = await self.cliente.responses.create(
                model=self.modelo,
                instructions=self.instrucoes,
                input=entradas,
            )
        except (APIError, asyncio.TimeoutError) as exc:
            raise FalhaProvedor() from exc

        resposta = resultado.output_text
        if not resposta or not resposta.strip():
            raise FalhaProvedor()
        return resposta.strip()
