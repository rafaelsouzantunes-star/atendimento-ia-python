import asyncio
from uuid import UUID, uuid4

from app.repositories.conversas import (
    FalhaRepositorioConversas,
    RepositorioConversas,
)
from app.services.conhecimento import BuscadorConhecimento, FalhaConhecimento
from app.services.custos_tokens import (
    FalhaRegistroCustosTokens,
    RegistradorCustosTokens,
)
from app.services.embeddings import FalhaEmbedding, GeradorEmbedding
from app.services.provedores import FalhaProvedor, ProvedorAtendimento


class ConversaNaoEncontrada(Exception):
    pass


class FalhaGeracao(Exception):
    pass


class AtendimentoService:
    def __init__(
        self,
        repositorio: RepositorioConversas,
        provedor: ProvedorAtendimento,
        modo: str,
        embeddings: GeradorEmbedding | None = None,
        conhecimento: BuscadorConhecimento | None = None,
        registrador_custos: RegistradorCustosTokens | None = None,
        modelo_openai: str | None = None,
    ) -> None:
        self.repositorio = repositorio
        self.provedor = provedor
        self.modo = modo
        self.embeddings = embeddings
        self.conhecimento = conhecimento
        self.registrador_custos = registrador_custos
        self.modelo_openai = modelo_openai
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock_do_usuario(self, usuario_id: str) -> asyncio.Lock:
        if usuario_id not in self._locks:
            self._locks[usuario_id] = asyncio.Lock()
        return self._locks[usuario_id]

    async def _registrar_custos(
        self,
        request_id: UUID,
        modelo: str,
        modelo_embedding: str,
        tokens_entrada: int,
        tokens_saida: int,
        tokens_embeddings: int,
    ) -> None:
        if self.registrador_custos is None:
            raise FalhaGeracao()
        try:
            await self.registrador_custos.registrar(
                request_id=request_id,
                modelo=modelo,
                modelo_embedding=modelo_embedding,
                tokens_entrada=tokens_entrada,
                tokens_saida=tokens_saida,
                tokens_embeddings=tokens_embeddings,
            )
        except FalhaRegistroCustosTokens as exc:
            raise FalhaGeracao() from exc

    async def _gerar_resposta(
        self,
        nome: str,
        mensagem: str,
        historico: list[tuple[str, str]],
        request_id: UUID,
    ) -> str:
        chunks: list[dict[str, object]] = []
        if self.modo == "openai":
            if (
                self.embeddings is None
                or self.conhecimento is None
                or self.registrador_custos is None
                or not self.modelo_openai
            ):
                raise FalhaGeracao()
            try:
                embedding = await self.embeddings.criar_com_uso(mensagem)
            except FalhaEmbedding as exc:
                raise FalhaGeracao() from exc
            try:
                chunks = await self.conhecimento.buscar(embedding.embedding)
            except FalhaConhecimento as exc:
                await self._registrar_custos(
                    request_id=request_id,
                    modelo=self.modelo_openai,
                    modelo_embedding=embedding.modelo,
                    tokens_entrada=0,
                    tokens_saida=0,
                    tokens_embeddings=embedding.tokens,
                )
                raise FalhaGeracao() from exc
            try:
                resultado = await self.provedor.gerar_com_uso(
                    nome,
                    mensagem,
                    historico,
                    chunks,
                )
            except FalhaProvedor as exc:
                await self._registrar_custos(
                    request_id=request_id,
                    modelo=self.modelo_openai,
                    modelo_embedding=embedding.modelo,
                    tokens_entrada=0,
                    tokens_saida=0,
                    tokens_embeddings=embedding.tokens,
                )
                raise FalhaGeracao() from exc
            await self._registrar_custos(
                request_id=request_id,
                modelo=resultado.modelo,
                modelo_embedding=embedding.modelo,
                tokens_entrada=resultado.tokens_entrada,
                tokens_saida=resultado.tokens_saida,
                tokens_embeddings=embedding.tokens,
            )
            resposta = resultado.resposta
        else:
            try:
                resposta = await self.provedor.gerar(
                    nome,
                    mensagem,
                    historico,
                    chunks,
                )
            except FalhaProvedor as exc:
                raise FalhaGeracao() from exc
        if not resposta or not resposta.strip():
            raise FalhaGeracao()
        return resposta.strip()

    async def atender(
        self,
        usuario_id: str,
        nome: str,
        mensagem: str,
        conversa_id: UUID | None,
    ) -> tuple[UUID, str, str]:
        identificador = conversa_id or uuid4()
        async with self._lock_do_usuario(usuario_id):
            try:
                if conversa_id is not None and not (
                    await self.repositorio.conversa_pertence_ao_usuario(
                        usuario_id,
                        identificador,
                    )
                ):
                    raise ConversaNaoEncontrada()
                historico = await self.repositorio.obter_historico(usuario_id)
            except FalhaRepositorioConversas as exc:
                raise FalhaGeracao() from exc

            resposta = await self._gerar_resposta(
                nome,
                mensagem,
                historico,
                uuid4(),
            )
            try:
                await self.repositorio.adicionar(
                    usuario_id,
                    identificador,
                    mensagem,
                    resposta,
                )
            except FalhaRepositorioConversas as exc:
                raise FalhaGeracao() from exc
            return identificador, resposta, self.modo
