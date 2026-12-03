from datetime import datetime, timezone
from typing import Protocol
from uuid import UUID

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from pymongo.errors import PyMongoError


class FalhaRepositorioConversas(Exception):
    pass


class RepositorioConversas(Protocol):
    async def inicializar(self) -> None: ...

    async def conversa_pertence_ao_usuario(
        self,
        usuario_id: str,
        conversa_id: UUID,
    ) -> bool: ...

    async def obter_historico(
        self,
        usuario_id: str,
    ) -> list[tuple[str, str]]: ...

    async def adicionar(
        self,
        usuario_id: str,
        conversa_id: UUID,
        pergunta: str,
        resposta: str,
    ) -> None: ...

    async def fechar(self) -> None: ...


class ConversaRepository:
    def __init__(self, uri: str, database: str) -> None:
        self._cliente = AsyncMongoClient(uri, serverSelectionTimeoutMS=5000)
        self._interacoes = self._cliente[database]["interacoes"]

    async def inicializar(self) -> None:
        try:
            await self._cliente.admin.command("ping")
            await self._interacoes.create_index(
                [
                    ("usuario_id", ASCENDING),
                    ("concluida_em", DESCENDING),
                    ("_id", DESCENDING),
                ],
                name="usuario_recencia",
            )
        except PyMongoError as exc:
            raise FalhaRepositorioConversas() from exc

    async def conversa_pertence_ao_usuario(
        self,
        usuario_id: str,
        conversa_id: UUID,
    ) -> bool:
        try:
            return (
                await self._interacoes.find_one(
                    {
                        "usuario_id": usuario_id,
                        "conversa_id": str(conversa_id),
                    },
                    {"_id": 1},
                )
                is not None
            )
        except PyMongoError as exc:
            raise FalhaRepositorioConversas() from exc

    async def obter_historico(
        self,
        usuario_id: str,
    ) -> list[tuple[str, str]]:
        try:
            cursor = (
                self._interacoes.find(
                    {"usuario_id": usuario_id},
                    {"_id": 0, "pergunta": 1, "resposta": 1},
                )
                .sort([("concluida_em", DESCENDING), ("_id", DESCENDING)])
                .limit(5)
            )
            interacoes = await cursor.to_list(length=5)
        except PyMongoError as exc:
            raise FalhaRepositorioConversas() from exc

        interacoes.reverse()
        return [
            (interacao["pergunta"], interacao["resposta"])
            for interacao in interacoes
        ]

    async def adicionar(
        self,
        usuario_id: str,
        conversa_id: UUID,
        pergunta: str,
        resposta: str,
    ) -> None:
        try:
            await self._interacoes.insert_one(
                {
                    "usuario_id": usuario_id,
                    "conversa_id": str(conversa_id),
                    "pergunta": pergunta,
                    "resposta": resposta,
                    "concluida_em": datetime.now(timezone.utc),
                }
            )
        except PyMongoError as exc:
            raise FalhaRepositorioConversas() from exc

    async def fechar(self) -> None:
        await self._cliente.close()
