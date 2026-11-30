from uuid import uuid4
from uuid import UUID

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.conversas import ConversaRepository
from app.services.provedores import FalhaProvedor, ProvedorOpenAI


def test_openapi_descreve_atendimento():
    app = create_app()
    response = TestClient(app).get("/openapi.json")

    assert response.status_code == 200
    assert "/api/v1/atendimentos" in response.json()["paths"]


def test_inicia_e_continua_conversa():
    client = TestClient(create_app())

    criado = client.post(
        "/api/v1/atendimentos",
        json={"mensagem": "  O que e uma API REST?  "},
    )
    assert criado.status_code == 200
    dados = criado.json()
    assert dados["modo"] == "simulado"
    assert dados["conversa_id"]

    continuado = client.post(
        "/api/v1/atendimentos",
        json={
            "conversa_id": dados["conversa_id"],
            "mensagem": "Pode dar um exemplo?",
        },
    )
    assert continuado.status_code == 200
    assert continuado.json()["conversa_id"] == dados["conversa_id"]
    assert "Com contexto anterior." in continuado.json()["resposta"]


def test_uuid_desconhecido_retorna_404():
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/atendimentos",
        json={"conversa_id": str(uuid4()), "mensagem": "Oi"},
    )

    assert response.status_code == 404
    assert response.json() == {"detail": "Conversa não encontrada."}


def test_entrada_invalida_retorna_422():
    client = TestClient(create_app())

    assert client.post("/api/v1/atendimentos", json={}).status_code == 422
    assert client.post("/api/v1/atendimentos", json={"mensagem": "   "}).status_code == 422
    assert client.post(
        "/api/v1/atendimentos",
        json={"mensagem": "a" * 2001},
    ).status_code == 422
    assert client.post(
        "/api/v1/atendimentos",
        json={"conversa_id": "uuid-invalido", "mensagem": "Oi"},
    ).status_code == 422


def test_historicos_sao_isolados_e_limitados_a_cinco_pares():
    app = create_app()
    client = TestClient(app)
    repositorio = app.state.repositorio

    primeira = client.post(
        "/api/v1/atendimentos",
        json={"mensagem": "Pergunta A1"},
    ).json()
    segunda = client.post(
        "/api/v1/atendimentos",
        json={"mensagem": "Pergunta B1"},
    ).json()

    for numero in range(2, 8):
        client.post(
            "/api/v1/atendimentos",
            json={
                "conversa_id": primeira["conversa_id"],
                "mensagem": f"Pergunta A{numero}",
            },
        )

    historico_a = repositorio.obter(UUID(primeira["conversa_id"]))
    historico_b = repositorio.obter(UUID(segunda["conversa_id"]))
    assert len(historico_a) == 5
    assert historico_a[0][0] == "Pergunta A3"
    assert len(historico_b) == 1


def test_falha_de_provedor_nao_grava_conversa():
    class ProvedorFalho:
        modo = "openai"

        async def gerar(self, pergunta, historico):
            raise FalhaProvedor()

    repositorio = ConversaRepository()
    app = create_app(
        ProvedorFalho(),
        repositorio,
        Settings(ia_modo="openai", openai_api_key="test-key", openai_modelo="gpt-6-luna"),
    )
    client = TestClient(app)
    response = client.post(
        "/api/v1/atendimentos",
        json={"mensagem": "Pergunta"},
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Serviço de atendimento temporariamente indisponível."
    }
    assert list(repositorio._historicos) == []


def test_falha_ao_continuar_preserva_historico():
    class ProvedorIntermitente:
        modo = "openai"

        def __init__(self):
            self.chamadas = 0

        async def gerar(self, pergunta, historico):
            self.chamadas += 1
            if self.chamadas == 2:
                raise FalhaProvedor()
            return "Resposta inicial"

    repositorio = ConversaRepository()
    app = create_app(
        ProvedorIntermitente(),
        repositorio,
        Settings(ia_modo="openai", openai_api_key="test-key", openai_modelo="gpt-6-luna"),
    )
    client = TestClient(app)
    primeira = client.post(
        "/api/v1/atendimentos",
        json={"mensagem": "Pergunta inicial"},
    ).json()

    response = client.post(
        "/api/v1/atendimentos",
        json={
            "conversa_id": primeira["conversa_id"],
            "mensagem": "Pergunta seguinte",
        },
    )

    assert response.status_code == 503
    assert repositorio.obter(UUID(primeira["conversa_id"])) == [
        ("Pergunta inicial", "Resposta inicial")
    ]


def test_provedor_openai_monta_contexto_na_ordem():
    class FakeResponses:
        async def create(self, **kwargs):
            self.arguments = kwargs

            class Resultado:
                output_text = "Resposta gerada"

            return Resultado()

    class FakeClient:
        def __init__(self):
            self.responses = FakeResponses()

    cliente = FakeClient()
    provedor = ProvedorOpenAI("test-key", "gpt-6-luna", cliente)

    import asyncio

    resposta = asyncio.run(
        provedor.gerar(
            "Pergunta atual",
            [("Pergunta anterior", "Resposta anterior")],
        )
    )

    assert resposta == "Resposta gerada"
    assert cliente.responses.arguments["model"] == "gpt-6-luna"
    assert cliente.responses.arguments["instructions"] == ProvedorOpenAI.instrucoes
    assert cliente.responses.arguments["input"] == [
        {"role": "user", "content": "Pergunta anterior"},
        {"role": "assistant", "content": "Resposta anterior"},
        {"role": "user", "content": "Pergunta atual"},
    ]


def test_configuracao_openai_exige_chave_e_modelo():
    try:
        Settings(ia_modo="openai", openai_modelo="gpt-6-luna").validate()
    except ValueError as exc:
        assert "OPENAI_API_KEY" in str(exc)
    else:
        raise AssertionError("A configuração sem chave deveria ser rejeitada.")

    try:
        Settings(ia_modo="openai", openai_api_key="test-key").validate()
    except ValueError as exc:
        assert "OPENAI_MODELO" in str(exc)
    else:
        raise AssertionError("A configuração sem modelo deveria ser rejeitada.")
