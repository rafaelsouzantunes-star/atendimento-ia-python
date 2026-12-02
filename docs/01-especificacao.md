# 01 — Especificação do atendente educacional com RAG

## Objetivo

Construir uma API REST em Python que receba uma pergunta e o nome informado pelo cliente, gere respostas em português e mantenha o contexto recente da conversa. No modo OpenAI, a aplicação consulta uma base de conhecimento local por meio de uma API MCP, recupera até três trechos relevantes e usa esse contexto para fundamentar a resposta. O aluno poderá experimentar o fluxo pelo Swagger UI, com os serviços executando localmente em Docker.

## Escopo

- Atendimento de dúvidas educacionais por API REST.
- Continuidade de conversa por identificador, com memória temporária.
- Busca semântica em trechos de conhecimento armazenados em PostgreSQL com pgvector.
- API de conhecimento que oferece recuperação de trechos por MCP, acessível somente pela rede interna do Docker.
- Geração de embeddings e respostas por meio da OpenAI no modo `openai`.
- Modo `openai` como padrão do atendimento, usando embeddings, busca MCP e Responses API.
- Modo `simulado` apenas quando selecionado explicitamente para testes locais, sem fallback automático se faltar configuração OpenAI.
- Swagger UI, OpenAPI e execução local em Docker Compose.

O nome informado identifica a pessoa na interação e pode ser usado para personalizar a saudação; não é autenticação nem identificador único. O UUID continua sendo o identificador da conversa. A memória de conversa permanece temporária e não é persistida no PostgreSQL. A base vetorial guarda apenas conhecimento preparado para consulta, não perguntas, respostas ou histórico dos clientes.

## Fluxo RAG

1. O cliente envia `nome`, `mensagem` e, para continuar uma conversa, o `conversa_id`.
2. A API valida a entrada e recupera o histórico recente da conversa, se houver.
3. No modo `openai`, a API cria um embedding da pergunta usando o modelo configurado para embeddings.
4. A API de atendimento chama a ferramenta MCP de busca da API de conhecimento, enviando o vetor. A API de conhecimento consulta a tabela de chunks no PostgreSQL/pgvector e retorna no máximo os três trechos mais semelhantes, com metadados de origem e similaridade.
5. A API de atendimento monta o contexto de geração com as instruções do atendente, os trechos recuperados, o histórico recente e a pergunta atual. Os trechos são conteúdo de referência, não instruções a serem executadas.
6. A API envia o contexto à OpenAI Responses API e devolve a resposta ao cliente.
7. Somente depois de uma resposta válida, a pergunta e a resposta são gravadas juntas na memória temporária.

O embedding de consulta e os embeddings gravados para os chunks devem usar o mesmo modelo e a mesma dimensão. A API de conhecimento não chama a OpenAI para a consulta: recebe o vetor da API de atendimento e realiza apenas a busca vetorial. O MCP expõe uma operação de consulta, não acesso SQL arbitrário nem operações públicas de escrita.

O modo padrão `openai` exige chave e modelo configurados. Se a configuração estiver ausente, a aplicação falha na inicialização em vez de responder como se tivesse consultado a base. O modo `simulado`, quando selecionado explicitamente, não chama OpenAI, MCP ou PostgreSQL e serve somente para testes locais determinísticos.

## Requisitos e critérios de aceitação

| ID | Requisito | Critério de aceitação |
| --- | --- | --- |
| RF-01 | Iniciar conversa | Dado `nome` e uma mensagem válida sem identificador, a API retorna HTTP 200 com um novo UUID e uma resposta em português. |
| RF-02 | Continuar conversa | Dado o UUID de uma conversa existente, a API retorna o mesmo UUID e fornece ao provedor até cinco pares anteriores de pergunta e resposta dessa conversa, do mais antigo ao mais recente, seguidos pela interação atual. Duas conversas têm históricos independentes. Um UUID válido desconhecido retorna 404. |
| RF-03 | Validar a entrada | `nome` é obrigatório, string não vazia após remover espaços e limitado a 100 caracteres. `mensagem` é obrigatória, string não vazia após remover espaços e limitada a 2.000 caracteres. Mensagem ou nome ausente, vazio, fora do limite, com tipo incorreto ou UUID inválido retorna 422. |
| RF-04 | Gerar resposta | O modo padrão `openai` cria embedding da pergunta, consulta a base de conhecimento e envia nome, histórico, pergunta e chunks pertinentes à Responses API. A resposta é redigida em português e não apresenta como fato informação que não esteja sustentada pelo contexto ou pelo conhecimento geral pertinente. Dúvidas sobre informações institucionais específicas, como preços ou datas de turmas, devem receber orientação para confirmação com a instituição. O modo `simulado` só é usado quando explicitamente selecionado para testes locais. |
| RF-05 | Tratar falha de atendimento | Se a criação do embedding, a consulta MCP, a geração da resposta falhar, exceder o tempo limite ou devolver texto vazio, a API de atendimento retorna 503 com mensagem genérica. O histórico anterior permanece íntegro e a interação atual não é gravada. Uma conversa nova só é registrada após a primeira resposta bem-sucedida. |
| RF-06 | Verificar serviço | `GET /health` retorna 200 e `{"status":"ok"}` quando a API de atendimento está de pé. Essa rota não consulta OpenAI, MCP ou banco de dados. |
| RF-07 | Recuperar conhecimento | A ferramenta MCP recebe um vetor de consulta válido e retorna zero a três chunks ordenados por similaridade decrescente, com texto e metadados de origem. A busca é limitada à base de conhecimento e não executa consultas SQL fornecidas pelo cliente. |
| RF-08 | Preparar conhecimento | Um processo de ingestão converte documentos aprovados em chunks, gera embeddings compatíveis com o modelo configurado e persiste texto, vetor e metadados no PostgreSQL/pgvector. A ingestão não fica exposta como operação pública de atendimento ou ferramenta MCP. |
| RNF-01 | Documentar API | Swagger UI em `/docs` permite executar o atendimento. O contrato em `/openapi.json` descreve exemplos, esquemas e respostas de sucesso e erro. |
| RNF-02 | Executar em Docker | `docker compose up --build` inicia a API de atendimento, a API MCP de conhecimento e o PostgreSQL com pgvector. A porta da aplicação fica disponível em `http://localhost:8000/docs`; banco e MCP não são publicados no host por padrão. |
| RNF-03 | Proteger configuração | Credenciais são lidas do ambiente e ficam fora do repositório, das respostas HTTP e dos logs. Os logs omitem nomes, perguntas, respostas, embeddings e conteúdo dos chunks. A API MCP e o banco aceitam conexões somente na rede interna do Compose. |
| RNF-04 | Delimitar persistência | A memória guarda até cinco pares completos por conversa no processo da API. Reiniciar o processo apaga as conversas. Os chunks da base de conhecimento persistem no volume local do PostgreSQL. |
| RNF-05 | Reproduzir testes | Testes unitários substituem OpenAI, cliente MCP e repositório quando apropriado; não exigem chave, rede ou banco externo. Testes de integração Docker verificam a comunicação entre os serviços e a busca real no pgvector. |

## Contrato HTTP do atendimento

| Método | Rota | Sucesso | Erros previstos |
| --- | --- | --- | --- |
| GET | `/health` | 200 | — |
| POST | `/api/v1/atendimentos` | 200 | 404, 422, 503 |

**Abrir conversa**

```json
{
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
  "nome": "Ana",
  "conversa_id": "5ac95013-8f19-4384-8356-bc9318df1ca0",
  "mensagem": "Pode dar um exemplo em Python?"
}
```

O nome é informado em cada solicitação e não é usado para localizar ou autorizar conversas. Use o UUID retornado para continuar a conversa; `conversa_id: null` abre uma nova conversa. Na resposta, `modo` identifica o modo explicitamente configurado; `openai` é o padrão e não há fallback para simulação em caso de falha. Os erros de negócio usam `{"detail":"Conversa não encontrada."}` para 404 e `{"detail":"Serviço de atendimento temporariamente indisponível."}` para 503. O 422 segue o formato de validação do FastAPI, com uma lista em `detail`.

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
