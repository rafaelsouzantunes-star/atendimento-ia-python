import asyncio
import os
from uuid import uuid4

import pytest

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
