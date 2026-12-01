import asyncio
from uuid import UUID, uuid4

from app.repositories.conversas import ConversaRepository
from app.services.conhecimento import BuscadorConhecimento, FalhaConhecimento
from app.services.embeddings import FalhaEmbedding, GeradorEmbedding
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
        embeddings: GeradorEmbedding | None = None,
        conhecimento: BuscadorConhecimento | None = None,
    ) -> None:
        self.repositorio = repositorio
        self.provedor = provedor
        self.modo = modo
        self.embeddings = embeddings
        self.conhecimento = conhecimento
        self._locks: dict[UUID, asyncio.Lock] = {}

    def _lock_da_conversa(self, conversa_id: UUID) -> asyncio.Lock:
        if conversa_id not in self._locks:
            self._locks[conversa_id] = asyncio.Lock()
        return self._locks[conversa_id]

    async def _gerar_resposta(
        self,
        nome: str,
        mensagem: str,
        historico: list[tuple[str, str]],
    ) -> str:
        chunks: list[dict[str, object]] = []
        if self.modo == "openai":
            if self.embeddings is None or self.conhecimento is None:
                raise FalhaGeracao()
            try:
                embedding = await self.embeddings.criar(mensagem)
                chunks = await self.conhecimento.buscar(embedding)
            except (FalhaEmbedding, FalhaConhecimento) as exc:
                raise FalhaGeracao() from exc

        try:
            resposta = await self.provedor.gerar(nome, mensagem, historico, chunks)
        except FalhaProvedor as exc:
            raise FalhaGeracao() from exc
        if not resposta or not resposta.strip():
            raise FalhaGeracao()
        return resposta.strip()

    async def atender(
        self,
        nome: str,
        mensagem: str,
        conversa_id: UUID | None,
    ) -> tuple[UUID, str, str]:
        identificador = conversa_id or uuid4()
        async with self._lock_da_conversa(identificador):
            if conversa_id is not None and not self.repositorio.existe(identificador):
                raise ConversaNaoEncontrada()
            historico = (
                self.repositorio.obter(identificador)
                if conversa_id is not None
                else []
            )
            resposta = await self._gerar_resposta(nome, mensagem, historico)
            if conversa_id is None:
                self.repositorio.criar(identificador)
            self.repositorio.adicionar(identificador, mensagem, resposta)
            return identificador, resposta, self.modo
