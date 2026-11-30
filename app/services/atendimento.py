import asyncio
from uuid import UUID, uuid4

from app.repositories.conversas import ConversaRepository
from app.services.provedores import FalhaProvedor, ProvedorAtendimento


class ConversaNaoEncontrada(Exception):
    pass


class FalhaGeracao(Exception):
    pass


class AtendimentoService:
    def __init__(
        self,
        repositorio: ConversaRepository,
        provedor: ProvedorAtendimento,
        modo: str,
    ) -> None:
        self.repositorio = repositorio
        self.provedor = provedor
        self.modo = modo
        self._locks: dict[UUID, asyncio.Lock] = {}

    def _lock_da_conversa(self, conversa_id: UUID) -> asyncio.Lock:
        if conversa_id not in self._locks:
            self._locks[conversa_id] = asyncio.Lock()
        return self._locks[conversa_id]

    async def atender(self, mensagem: str, conversa_id: UUID | None) -> tuple[UUID, str, str]:
        if conversa_id is None:
            novo_id = uuid4()
            try:
                resposta = await self.provedor.gerar(mensagem, [])
            except FalhaProvedor as exc:
                raise FalhaGeracao() from exc
            if not resposta or not resposta.strip():
                raise FalhaGeracao()

            async with self._lock_da_conversa(novo_id):
                self.repositorio.criar(novo_id)
                self.repositorio.adicionar(novo_id, mensagem, resposta.strip())
            return novo_id, resposta.strip(), self.modo

        async with self._lock_da_conversa(conversa_id):
            if not self.repositorio.existe(conversa_id):
                raise ConversaNaoEncontrada()

            historico = self.repositorio.obter(conversa_id)
            try:
                resposta = await self.provedor.gerar(mensagem, historico)
            except FalhaProvedor as exc:
                raise FalhaGeracao() from exc
            if not resposta or not resposta.strip():
                raise FalhaGeracao()

            resposta = resposta.strip()
            self.repositorio.adicionar(conversa_id, mensagem, resposta)
            return conversa_id, resposta, self.modo
