# Introdução a APIs

Uma API (Application Programming Interface) define como dois programas trocam
informações. Em uma API REST, recursos são acessados por URLs e operações HTTP,
como GET para consultar e POST para criar ou enviar dados.

Uma requisição HTTP normalmente contém método, caminho, cabeçalhos e, quando
necessário, um corpo. Uma resposta contém um código de status e, em muitos casos,
um corpo em JSON. Por exemplo, 200 indica sucesso, 201 indica criação e 404
indica que o recurso solicitado não foi encontrado.

O formato JSON representa dados estruturados com objetos, listas, textos,
números, booleanos e valores nulos. Em Python, o módulo json permite converter
entre texto JSON e dicionários ou listas.

Para consumir uma API HTTP em Python, uma aplicação pode enviar uma requisição
GET ou POST, verificar o código de status e interpretar o JSON devolvido. Segredos
como tokens de acesso devem ser lidos da configuração local e nunca registrados
em logs ou enviados em respostas públicas.
