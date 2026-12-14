# API de Rastreamento Arco — Guia de Integração para Transportadoras (v2)

Documentação técnica para transportadoras enviarem **ocorrências de transporte** (padrão PROCEDA/OCOREN) para a Arco.

📘 **Guia completo:** https://arco-cv.github.io/tracking-integration/

[Referência da API (Swagger UI)](https://arco-cv.github.io/tracking-integration/referencia.html)

## Resumo da integração

| Item | Valor |
|---|---|
| Método / rota | `POST /v2/tracking/events` |
| Autenticação | Header `x-api-key` |
| Formato | JSON (UTF-8), `Content-Type: application/json` |
| Datas | ISO 8601 com `Z` ou offset (`±HH:MM`) |
| Códigos | PROCEDA/OCOREN `00`–`99`, string de 2 dígitos |
| Processamento | Assíncrono — `202 Accepted` confirma o recebimento |

### Ambientes

| Ambiente | URL |
|---|---|
| Stage (homologação) | `https://supply-api-gw.stage.arcocv.co/v2/tracking/events` |
| Produção | `https://tracking.arcoeducacao.com.br/v2/tracking/events` |

> Esta documentação cobre **somente a API v2**. Use exclusivamente os códigos PROCEDA/OCOREN de [docs/ocoren_code_status.csv](docs/ocoren_code_status.csv).

## Início rápido

1. Solicite a chave de homologação ao seu contato de onboarding da Arco e obtenha uma NF de teste com transportadora e remetente cadastrados.
2. Execute o [exemplo cURL do guia](https://arco-cv.github.io/tracking-integration/#exemplo) ou um dos exemplos deste repositório.
3. Confirme o retorno `202`. Ele indica que a mensagem foi recebida para processamento assíncrono. Para outros retornos, consulte [Respostas e tratamento de erros](https://arco-cv.github.io/tracking-integration/#respostas).

Guarde a chave em cofre de segredos e injete-a no processo que realiza os envios.

## Conteúdo do repositório

| Caminho | Descrição |
|---|---|
| [`docs/index.html`](docs/index.html) | Guia publicado no GitHub Pages |
| [`docs/referencia.html`](docs/referencia.html) | Referência navegável gerada do OpenAPI |
| [`docs/openapi.yaml`](docs/openapi.yaml) | Especificação OpenAPI 3.0 |
| [`docs/ocoren_code_status.csv`](docs/ocoren_code_status.csv) | Tabela de códigos PROCEDA/OCOREN |
| [`nodejs/`](nodejs/) · [`python/`](python/) · [`php/`](php/) | Exemplos de integração |
| [`CHANGELOG.md`](CHANGELOG.md) | Histórico de alterações |
