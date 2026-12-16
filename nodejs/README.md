# Exemplo Node.js — API de Rastreamento Arco (v2)

Script de referência que envia um evento de rastreamento para `POST /v2/tracking/events`, com validação de configuração, timeout e *retry* com *backoff* (somente para HTTP 5xx e falhas de rede).

## Requisitos
Node.js 18 ou superior (usa `fetch` nativo). Sem dependências.

## Configuração (variáveis de ambiente)

| Variável | Obrigatória | Descrição |
|---|---|---|
| `ARCO_API_KEY` | sim | Chave de API do ambiente escolhido |
| `TRANSPORTADORA_NOME` | sim | Nome da transportadora |
| `TRANSPORTADORA_CNPJ` | sim | CNPJ (14 dígitos, somente números) |
| `ARCO_ENV` | não | `stage` (padrão) ou `prod` |
| `REMETENTE_NOME` | sim | Nome do remetente da NF de teste |
| `REMETENTE_CNPJ` | sim | CNPJ cadastrado do remetente |
| `NOTA_FISCAL` | sim | Número da NF de teste |
| `ARCO_API_URL` | não | Endpoint oficial do ambiente selecionado ou mock HTTPS local com a chave fictícia `mock-key` |
| `ARCO_RETRY` | não | Defina `1` para permitir até três tentativas em 5xx ou falha de rede |

> O valor legado `ARCO_ENV=test` continua aceito e equivale a `stage`.

Carregue a chave do cofre e substitua os valores ilustrativos pelos dados de stage. Os scripts enviam uma ocorrência de teste. Ative o retry somente se sua integração puder tratar duplicatas.

## Como executar
```bash
export ARCO_API_KEY="sua-chave"
export TRANSPORTADORA_NOME="TRANSPORTADORA EXEMPLO LTDA"
export TRANSPORTADORA_CNPJ="12345678000190"
export ARCO_ENV="stage"
export REMETENTE_NOME="nome cadastrado"
export REMETENTE_CNPJ="CNPJ cadastrado sem máscara"
export NOTA_FISCAL="número da NF de teste"
node example.js
```
Saída esperada: `[SUCESSO] Evento aceito (HTTP 202)`.

## Adaptando para produção
- Substitua o payload de exemplo pelos dados reais da NF e dos eventos (as datas do exemplo são geradas na hora do envio).
- Preencha `data_de_entrega` somente quando a entrega for concluída; antes disso, mantenha `null`.
- Use apenas códigos PROCEDA/OCOREN (`00`–`99`), como string de 2 dígitos — veja [docs/ocoren_code_status.csv](../docs/ocoren_code_status.csv).
- Guarde a chave de API em cofre de segredos; nunca em código ou logs.
- Não repita automaticamente respostas `401` ou `422`: corrija a causa antes de reenviar.

## Erros comuns
| HTTP | Causa provável | Ação |
|---|---|---|
| 401 | Chave ausente/inválida ou de outro ambiente | Conferir `ARCO_API_KEY` e `ARCO_ENV` |
| 422 | Campo obrigatório ausente ou inválido | Datas com `Z`/offset, CNPJ com 14 dígitos, códigos `00`–`99` |
| 500 / rede | Falha transitória | Verifique se o envio foi aceito antes de reenviar. Com retry ativo, o limite é de três tentativas. |

Documentação completa: https://arco-cv.github.io/tracking-integration/
