# Atendente educacional

API REST com memória temporária por conversa, modo simulado e integração opcional
com a OpenAI Responses API.

## Executar localmente

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

O modo padrão é `simulado`, sem chave ou arquivo `.env`. Acesse
http://127.0.0.1:8000/docs para experimentar a API.

## Ativar a OpenAI

Copie `.env.example` para `.env` e preencha as variáveis localmente:

```dotenv
IA_MODO=openai
OPENAI_API_KEY=sua-chave-local
OPENAI_MODELO=gpt-6-luna
```

Não compartilhe nem versione o arquivo `.env`. A aplicação exige chave e modelo
quando `IA_MODO=openai`; a chamada usa a Responses API, timeout de 30 segundos e
sem tentativas automáticas. Confirme se `gpt-6-luna` está habilitado para sua
conta antes de usar este nome no provedor.

## Executar com Docker

```powershell
docker compose up --build
```

O Compose usa o modo simulado por padrão e publica somente em `127.0.0.1:8000`.
Para usar a OpenAI, configure as mesmas variáveis no `.env` antes de iniciar.
Endpoints: `/health`, `/docs` e `/openapi.json`; atendimento:
`POST /api/v1/atendimentos`.

## Testes

```powershell
python -m pytest -q
```
