from collections import OrderedDict
from uuid import UUID


class ConversaRepository:
    def __init__(self, limite_pares: int = 5) -> None:
        self._historicos: OrderedDict[UUID, list[tuple[str, str]]] = OrderedDict()
        self._limite_pares = limite_pares

    def existe(self, conversa_id: UUID) -> bool:
        return conversa_id in self._historicos

    def obter(self, conversa_id: UUID) -> list[tuple[str, str]]:
        return list(self._historicos.get(conversa_id, []))

    def criar(self, conversa_id: UUID) -> None:
        self._historicos.setdefault(conversa_id, [])

    def adicionar(self, conversa_id: UUID, pergunta: str, resposta: str) -> None:
        historico = self._historicos.setdefault(conversa_id, [])
        historico.append((pergunta, resposta))
        if len(historico) > self._limite_pares:
            del historico[: len(historico) - self._limite_pares]
