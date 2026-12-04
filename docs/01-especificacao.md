# 01 — Especificação do atendente educacional com RAG

## Objetivo

Construir uma API REST em Python que receba uma pergunta, o identificador estável do usuário e o nome informado pelo cliente, gere respostas em português e mantenha o contexto recente das conversas desse usuário. O histórico persistido em MongoDB complementa a base de conhecimento local consultada por meio de uma API MCP. No modo OpenAI, a aplicação recupera até três trechos relevantes do pgvector e usa esses trechos e as conversas recentes para fundamentar a resposta. O aluno poderá experimentar o fluxo pelo Swagger UI, com os serviços executando localmente em Docker.

## Escopo

- Atendimento de dúvidas educacionais por API REST.
- Continuidade de conversa por identificador e memória persistente das últimas cinco interações por usuário em MongoDB, compartilhada entre conversas do mesmo usuário.
- Busca semântica em trechos de conhecimento armazenados em PostgreSQL com pgvector.
- Registro, no PostgreSQL, do uso e custo estimado de tokens por requisição OpenAI.
- API de conhecimento que oferece recuperação de trechos por MCP, acessível somente pela rede interna do Docker.
- Geração de embeddings e respostas por meio da OpenAI no modo `openai`.
- Modo `openai` como padrão do atendimento, usando embeddings, busca MCP e Responses API.
- Modo `simulado` apenas quando selecionado explicitamente para testes locais, sem fallback automático se faltar configuração OpenAI.
- Swagger UI, OpenAPI e execução local em Docker Compose.

`usuario_id` é um identificador estável fornecido em cada solicitação para particionar o histórico entre usuários; não é, por si só, autenticação ou autorização. Em uma implantação com usuários reais, a API deve associá-lo a uma identidade autenticada. `nome` serve apenas para personalizar a interação. `conversa_id` identifica uma conversa específica e não substitui `usuario_id`: as cinco interações anteriores são recuperadas por usuário, inclusive se ocorreram em outras conversas. O histórico persiste no MongoDB; o PostgreSQL/pgvector guarda somente conhecimento preparado para consulta.

## Fluxo RAG

1. O cliente envia `usuario_id`, `nome`, `mensagem` e, para continuar uma conversa, o `conversa_id`.
2. A API valida a entrada. Se houver `conversa_id`, confirma que a conversa pertence ao `usuario_id`; sem ele, inicia uma nova conversa.
3. A API busca no MongoDB as cinco interações concluídas mais recentes do `usuario_id`, independentemente de `conversa_id`, e as ordena da mais antiga para a mais recente.
4. No modo `openai`, a API cria um embedding da pergunta usando o modelo configurado para embeddings.
5. A API de atendimento chama a ferramenta MCP de busca da API de conhecimento, enviando o vetor. A API de conhecimento consulta a tabela de chunks no PostgreSQL/pgvector e retorna no máximo os três trechos mais semelhantes, com metadados de origem e similaridade.
6. A API de atendimento monta o contexto de geração com as instruções do atendente, os trechos recuperados, as cinco interações e a pergunta atual. Os trechos são conteúdo de referência, não instruções a serem executadas.
7. A API envia o contexto à OpenAI Responses API. Após validar uma resposta não vazia, grava a pergunta e a resposta juntas no MongoDB e só então devolve o resultado ao cliente.

O embedding de consulta e os embeddings gravados para os chunks devem usar o mesmo modelo e a mesma dimensão. A API de conhecimento não chama a OpenAI para a consulta: recebe o vetor da API de atendimento e realiza apenas a busca vetorial. O MCP expõe uma operação de consulta, não acesso SQL arbitrário nem operações públicas de escrita.

O modo padrão `openai` exige chave e modelo configurados. Se a configuração estiver ausente, a aplicação falha na inicialização em vez de responder como se tivesse consultado a base. O modo `simulado`, quando selecionado explicitamente, não chama OpenAI, MCP ou PostgreSQL e serve somente para testes locais determinísticos.

Falhas ao consultar ou gravar o histórico no MongoDB são falhas de atendimento: a API retorna 503 e não grava uma interação incompleta. A memória não depende do processo da API e permanece disponível após reinícios.

## Requisitos e critérios de aceitação

| ID | Requisito | Critério de aceitação |
| --- | --- | --- |
| RF-01 | Iniciar conversa | Dado `usuario_id`, `nome` e uma mensagem válida sem `conversa_id`, a API retorna HTTP 200 com um novo UUID de conversa e uma resposta em português; se houver histórico para o usuário, as cinco interações mais recentes são consideradas. |
| RF-02 | Continuar conversa | Dado um `usuario_id` e o UUID de uma conversa pertencente a esse usuário, a API retorna o mesmo UUID e fornece ao provedor até cinco pares de pergunta e resposta mais recentes do usuário, inclusive de outras conversas, do mais antigo ao mais recente. Um UUID desconhecido ou pertencente a outro usuário retorna 404. |
| RF-03 | Validar a entrada | `usuario_id` é obrigatório, string não vazia após remover espaços e limitado a 100 caracteres. `nome` é obrigatório, string não vazia após remover espaços e limitado a 100 caracteres. `mensagem` é obrigatória, string não vazia após remover espaços e limitada a 2.000 caracteres. Valores ausentes, vazios, fora do limite, com tipo incorreto ou UUID inválido retornam 422. |
| RF-04 | Gerar resposta | O modo padrão `openai` cria embedding da pergunta, consulta a base de conhecimento e envia nome, as últimas cinco interações do usuário, pergunta e chunks pertinentes à Responses API. A resposta é redigida em português e não apresenta como fato informação que não esteja sustentada pelo contexto ou pelo conhecimento geral pertinente. Dúvidas sobre informações institucionais específicas, como preços ou datas de turmas, devem receber orientação para confirmação com a instituição. O modo `simulado` só é usado quando explicitamente selecionado para testes locais. |
| RF-05 | Tratar falha de atendimento | Se a criação do embedding, a consulta MCP ou MongoDB, a geração da resposta ou a gravação no MongoDB falhar, exceder o tempo limite ou devolver texto vazio, a API retorna 503 com mensagem genérica. O histórico anterior permanece íntegro e a interação atual não é gravada parcialmente. Uma nova conversa só é confirmada após geração e gravação bem-sucedidas. |
| RF-06 | Verificar serviço | `GET /health` retorna 200 e `{"status":"ok"}` quando a API de atendimento está de pé. Essa rota não consulta OpenAI, MCP, MongoDB ou PostgreSQL. |
| RF-07 | Recuperar conhecimento | A ferramenta MCP recebe um vetor de consulta válido e retorna zero a três chunks ordenados por similaridade decrescente, com texto e metadados de origem. A busca é limitada à base de conhecimento e não executa consultas SQL fornecidas pelo cliente. |
| RF-08 | Preparar conhecimento | Um processo de ingestão converte documentos aprovados em chunks, gera embeddings compatíveis com o modelo configurado e persiste texto, vetor e metadados no PostgreSQL/pgvector. A ingestão não fica exposta como operação pública de atendimento ou ferramenta MCP. |
| RF-09 | Persistir histórico por usuário | A API grava no MongoDB cada par concluído de pergunta e resposta associado a `usuario_id` e `conversa_id`. Antes de gerar uma resposta, recupera no máximo as cinco interações concluídas mais recentes do mesmo usuário, inclusive entre conversas, em ordem cronológica para o prompt. Usuários diferentes não compartilham histórico; reiniciar a API não apaga os dados. |
| RF-10 | Registrar uso e custo de tokens | Quando uma chamada de embeddings ou de resposta informar uso, persistir no PostgreSQL um registro com UUID único da requisição, modelo(s), instante UTC, tokens de entrada, saída e embeddings e custo total estimado em USD. Se o embedding for concluído mas MCP ou geração falhar, registrar os tokens de embedding conhecidos com zero tokens de resposta. Calcular o custo pelas tarifas por milhão configuradas para cada categoria. Falha ao registrar o custo retorna 503 e não persiste a interação no MongoDB. O registro de custo ocorre antes da gravação da conversa para refletir o consumo mesmo se a gravação no MongoDB falhar. |
| RNF-01 | Documentar API | Swagger UI em `/docs` permite executar o atendimento. O contrato em `/openapi.json` descreve exemplos, esquemas e respostas de sucesso e erro. |
| RNF-02 | Executar em Docker | `docker compose up --build` inicia a API de atendimento, a API MCP de conhecimento, PostgreSQL/pgvector e MongoDB. A API fica disponível em `http://localhost:8000/docs`; portas do MongoDB, PostgreSQL e MCP não são publicadas no host por padrão. |
| RNF-03 | Proteger configuração | Credenciais são lidas do ambiente e ficam fora do repositório, das respostas HTTP e dos logs. Os logs omitem `usuario_id`, nomes, perguntas, respostas, embeddings e conteúdo dos chunks. MongoDB, API MCP e PostgreSQL aceitam conexões somente na rede interna do Compose. `usuario_id` particiona dados, mas não autentica nem autoriza o solicitante. |
| RNF-04 | Delimitar persistência | O MongoDB persiste as interações completas e mantém disponíveis as cinco mais recentes por usuário para composição do prompt; reiniciar a API não apaga o histórico. Os chunks da base de conhecimento persistem separadamente no volume local do PostgreSQL. |
| RNF-05 | Reproduzir testes | Testes unitários substituem OpenAI, cliente MCP e repositórios quando apropriado; não exigem chave, rede ou bancos externos. Testes de integração Docker verificam a comunicação com MongoDB e PostgreSQL/pgvector, isolamento por usuário, limite e ordem do histórico. |

## Contrato HTTP do atendimento

| Método | Rota | Sucesso | Erros previstos |
| --- | --- | --- | --- |
| GET | `/health` | 200 | — |
| POST | `/api/v1/atendimentos` | 200 | 404, 422, 503 |

**Abrir conversa**

```json
{
  "usuario_id": "usuario-123",
  "nome": "Ana",
  "mensagem": "O que é uma API REST?"
}
```

**Resposta ilustrativa somente para o modo simulado explicitamente selecionado**

```json
{
  "conversa_id": "5ac95013-8f19-4384-8356-bc9318df1ca0",
  "resposta": "[Simulação] Olá, Ana. Sua pergunta sobre API REST foi recebida.",
  "modo": "simulado"
}
```

**Continuar conversa**

```json
{
  "usuario_id": "usuario-123",
  "nome": "Ana",
  "conversa_id": "5ac95013-8f19-4384-8356-bc9318df1ca0",
  "mensagem": "Pode dar um exemplo em Python?"
}
```

`usuario_id` deve ser estável entre solicitações do mesmo usuário; não use `nome` como chave. Ele serve para localizar e particionar o histórico, mas não comprova a identidade do solicitante. Use o UUID retornado para continuar a conversa; `conversa_id: null` abre uma nova conversa sem descartar o histórico anterior do mesmo `usuario_id`. Na resposta, `modo` identifica o modo explicitamente configurado; `openai` é o padrão e não há fallback para simulação em caso de falha. Os erros de negócio usam `{"detail":"Conversa não encontrada."}` para 404 e `{"detail":"Serviço de atendimento temporariamente indisponível."}` para 503. O 422 segue o formato de validação do FastAPI, com uma lista em `detail`.

## Persistência da memória conversacional

Cada interação concluída é armazenada como um registro no MongoDB com `usuario_id`, `conversa_id`, pergunta, resposta e instante de conclusão. A API consulta os cinco registros mais recentes pelo `usuario_id`, ordena-os cronologicamente e inclui pergunta e resposta no prompt. A consulta é por usuário, não apenas pela conversa atual; assim, uma nova conversa do mesmo usuário pode usar o contexto recente. O `conversa_id` continua sendo validado como pertencente ao usuário informado.

Grave pergunta e resposta juntas somente depois de uma geração válida. Falha de leitura, geração ou gravação retorna 503 e não deve deixar um turno parcial nem substituir histórico anterior. O armazenamento MongoDB é independente do PostgreSQL/pgvector, que continua reservado aos chunks de conhecimento. Não configure expiração automática dos registros sem uma política de retenção aprovada.

## Persistência do uso e custo de tokens

Quando a API Responses ou Embeddings informa uso, o atendimento gera uma linha na tabela PostgreSQL `ai_token_usage`, mesmo que MCP, geração ou a gravação posterior do histórico falhe. Se somente o embedding retornar uso, os campos de entrada/saída da resposta ficam em zero e o custo de embedding conhecido é registrado. A chave primária `request_id` é um UUID; o registro contém `model`, `embedding_model`, `occurred_at` em UTC, `input_tokens`, `output_tokens`, `embedding_tokens` e `total_cost_usd`. Os contadores vêm dos campos de uso retornados pelas APIs, não de estimativas por caracteres. Atendimentos em modo simulado não geram registros de tokens.

O custo é calculado em USD a partir de tarifas por milhão de tokens configuradas por ambiente: `OPENAI_CUSTO_ENTRADA_POR_MILHAO_USD`, `OPENAI_CUSTO_SAIDA_POR_MILHAO_USD` e `OPENAI_CUSTO_EMBEDDING_POR_MILHAO_USD`. As três tarifas são obrigatórias e não negativas no modo `openai`; não há valores presumidos para `gpt-6-luna` ou para o modelo de embeddings. Configure-as com os preços vigentes da conta antes de iniciar a aplicação. O modelo de resposta padrão é `gpt-6-luna`; confirme sua disponibilidade na conta OpenAI.

A tabela de uso compartilha o PostgreSQL já executado para pgvector e é criada idempotentemente pela API. Se a persistência de custos estiver indisponível, a chamada retorna 503 antes de gravar o turno no MongoDB. Não são disponibilizados endpoints públicos de consulta ou alteração dos registros nesta versão.

## Contrato interno da API de conhecimento

A API de conhecimento disponibiliza por MCP uma ferramenta somente de leitura para buscar chunks por embedding. A ferramenta recebe uma lista de números correspondente ao vetor produzido pelo modelo configurado, valida dimensão e valores finitos e devolve até três resultados. Cada resultado contém o identificador do chunk, o texto, os metadados de origem disponíveis e a medida de similaridade. A ordenação é da maior para a menor similaridade. Uma base vazia retorna uma lista vazia.

A comunicação MCP usa transporte HTTP apropriado para serviços, pela rede privada do Compose. A rota/identificador da ferramenta e o contrato tipado devem ser documentados também no OpenAPI ou na documentação da própria API MCP. Não publicar o endpoint MCP nem o PostgreSQL em interfaces externas por padrão.

## Persistência e ingestão da base de conhecimento

O PostgreSQL deve usar uma imagem com a extensão pgvector disponível. A tabela de chunks armazena, no mínimo, identificador, texto, embedding e metadados de origem (documento e posição do chunk). O padrão inicial usa `text-embedding-3-small` com 1.536 dimensões; modelo e dimensão permanecem configuráveis, mas devem coincidir entre ingestão, consulta e coluna vetorial. Habilite a extensão `vector` na inicialização e preserve os dados em volume Docker nomeado.

A ingestão é um processo administrativo local e separado do atendimento: lê arquivos `.md` e `.txt` aprovados de `knowledge/`, divide o conteúdo em chunks de até 1.200 caracteres com sobreposição de 150 caracteres, gera embeddings em lotes com o mesmo modelo da consulta e substitui os chunks existentes daquela fonte em uma transação. Não há endpoint público de escrita. Para substituir ou remover fontes, atualize os arquivos e execute a ingestão; a atualização de cada fonte é atômica.

## Comportamento em resultados vazios e falhas

- Se a busca retornar zero chunks, a geração pode prosseguir sem contexto recuperado, mas as instruções devem exigir que o atendente não invente conteúdo da base e declare quando não houver informação suficiente para responder com segurança.
- Se a API MCP ou o PostgreSQL estiver indisponível, se o vetor for incompatível ou se OpenAI falhar, a API de atendimento retorna 503 e não grava a interação na memória.
- A busca retorna até três resultados, mesmo sem limiar de similaridade nesta primeira versão; a geração deve avaliar se os trechos realmente se aplicam à pergunta.

## Configuração inicial da ingestão

Os valores iniciais são escolhas operacionais, não garantias de disponibilidade na conta: `text-embedding-3-small`, dimensão `1536`, fontes Markdown/texto em `knowledge/`, chunks de até `1200` caracteres e sobreposição de `150`. Confirme o modelo habilitado na conta antes de executar a ingestão. Se modelo, dimensão ou política de chunking mudar, reingira os documentos para manter a compatibilidade da base.
