import asyncio
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.conversas import ConversaRepository


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_MONGODB_INTEGRATION") != "1",
    reason="Requer MongoDB da stack Docker.",
)


def test_historico_mongodb_persiste_isola_e_limita_por_usuario():
    async def verificar():
        uri = os.environ["MONGODB_URI"]
        database = os.environ["MONGODB_DATABASE"]
        usuario_id = f"teste-{uuid4()}"
        primeira_conversa = uuid4()
        segunda_conversa = uuid4()
        repository = ConversaRepository(uri, database)
        await repository.inicializar()
        try:
            for numero in range(7):
                conversa_id = (
                    primeira_conversa if numero % 2 == 0 else segunda_conversa
                )
                await repository.adicionar(
                    usuario_id,
                    conversa_id,
                    f"Pergunta {numero}",
                    f"Resposta {numero}",
                )

            assert await repository.conversa_pertence_ao_usuario(
                usuario_id,
                primeira_conversa,
            )
            assert not await repository.conversa_pertence_ao_usuario(
                f"outro-{usuario_id}",
                primeira_conversa,
            )
            assert await repository.obter_historico(usuario_id) == [
                (f"Pergunta {numero}", f"Resposta {numero}")
                for numero in range(2, 7)
            ]
            await repository.fechar()
            repository = ConversaRepository(uri, database)
            await repository.inicializar()
            assert await repository.obter_historico(usuario_id) == [
                (f"Pergunta {numero}", f"Resposta {numero}")
                for numero in range(2, 7)
            ]
        finally:
            await repository._interacoes.delete_many({"usuario_id": usuario_id})
            await repository.fechar()

    asyncio.run(verificar())


def test_api_carrega_historico_mongodb_entre_conversas():
    uri = os.environ["MONGODB_URI"]
    database = os.environ["MONGODB_DATABASE"]
    usuario_id = f"api-teste-{uuid4()}"

    class ProvedorSimuladoComHistorico:
        modo = "simulado"

        def __init__(self):
            self.historicos = []

        async def gerar(self, nome, mensagem, historico, chunks):
            self.historicos.append(list(historico))
            return f"Resposta {mensagem}"

    provedor = ProvedorSimuladoComHistorico()
    repository = ConversaRepository(uri, database)
    app = create_app(
        provedor=provedor,
        repositorio=repository,
        settings=Settings(
            ia_modo="simulado",
            mongodb_uri=uri,
            mongodb_database=database,
        ),
    )

    try:
        with TestClient(app) as client:
            primeira = client.post(
                "/api/v1/atendimentos",
                json={
                    "usuario_id": usuario_id,
                    "nome": "Teste",
                    "mensagem": "Pergunta da primeira conversa",
                },
            )
            assert primeira.status_code == 200
            segunda = client.post(
                "/api/v1/atendimentos",
                json={
                    "usuario_id": usuario_id,
                    "nome": "Teste",
                    "mensagem": "Pergunta da segunda conversa",
                },
            )
            assert segunda.status_code == 200
            assert segunda.json()["conversa_id"] != primeira.json()["conversa_id"]
            assert provedor.historicos[-1] == [
                (
                    "Pergunta da primeira conversa",
                    "Resposta Pergunta da primeira conversa",
                )
            ]

            outro_usuario = client.post(
                "/api/v1/atendimentos",
                json={
                    "usuario_id": f"outro-{usuario_id}",
                    "nome": "Outro",
                    "mensagem": "Pergunta isolada",
                },
            )
            assert outro_usuario.status_code == 200
            assert provedor.historicos[-1] == []
    finally:
        async def limpar():
            cleanup = ConversaRepository(uri, database)
            await cleanup.inicializar()
            try:
                await cleanup._interacoes.delete_many(
                    {"usuario_id": {"$in": [usuario_id, f"outro-{usuario_id}"]}}
                )
            finally:
                await cleanup.fechar()

        asyncio.run(limpar())
