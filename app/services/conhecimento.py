import asyncio
import json
from typing import Protocol

import anyio
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import McpError
from pydantic import BaseModel, ValidationError


class FalhaConhecimento(Exception):
    pass


class ChunkConhecimento(BaseModel):
    id: int
    content: str
    source: str
    chunk_index: int
    similarity: float


class BuscadorConhecimento(Protocol):
    async def buscar(self, embedding: list[float]) -> list[dict[str, object]]: ...


class ClienteMCPConhecimento:
    def __init__(self, url: str, timeout: float = 30.0) -> None:
        self.url = url
        self.timeout = timeout

    async def buscar(self, embedding: list[float]) -> list[dict[str, object]]:
        try:
            async with asyncio.timeout(self.timeout):
                async with httpx.AsyncClient(timeout=self.timeout) as http_client:
                    async with streamable_http_client(
                        self.url,
                        http_client=http_client,
                    ) as (read_stream, write_stream, _):
                        async with ClientSession(read_stream, write_stream) as session:
                            await session.initialize()
                            resultado = await session.call_tool(
                                "search_knowledge_chunks",
                                {"embedding": embedding},
                            )
            if resultado.isError:
                raise FalhaConhecimento()
            texto = next(
                (
                    bloco.text
                    for bloco in resultado.content
                    if hasattr(bloco, "text")
                ),
                None,
            )
            if texto is None:
                raise FalhaConhecimento()
            chunks = json.loads(texto)
            if not isinstance(chunks, list) or len(chunks) > 3:
                raise FalhaConhecimento()
            return [
                ChunkConhecimento.model_validate(chunk).model_dump()
                for chunk in chunks
            ]
        except (
            McpError,
            anyio.EndOfStream,
            anyio.ClosedResourceError,
            httpx.HTTPError,
            OSError,
            TimeoutError,
            ValidationError,
            ValueError,
        ) as exc:
            raise FalhaConhecimento() from exc
