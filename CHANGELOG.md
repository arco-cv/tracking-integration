# Changelog

## 2.1.0
### Removido
- Endpoint `/v1/tracking/events` e o aviso de deprecação: a documentação cobre somente a v2.
- Ambiente QA da documentação voltada a transportadoras (uso interno Arco).
### Adicionado
- Seções: visão geral, início rápido, ambientes, regras de formato, tratamento de erros (checklist 422), boas práticas e suporte.
- Exemplo em cURL e payloads de chegada ao destino e coleta.
- Referência da API em Swagger UI, gerada de `docs/openapi.yaml` (OpenAPI 3.0).
- Endpoint de sugestão de de/para PROCEDA/OCOREN por descrição, com indicação de revisão manual para casos ambíguos ou sem correspondência segura.
- Exemplos Node.js/Python/PHP: configuração por variáveis de ambiente, datas dinâmicas, timeout, retry opcional com backoff (5xx/rede), mensagens de erro orientativas e URL de stage em HTTPS.
### Corrigido
- Exemplo com `codigo: "40"` rotulado "EM ROTA" (no padrão PROCEDA, `40` = "Aeroporto fechado na origem"); os exemplos agora usam `00` e `98`.
- Códigos de exemplo sem zero à esquerda (`"1"`) → `"01"`.
- `docs/ocoren_code_status.csv`: descrições com vírgula (códigos `53` e `88`) agora entre aspas; espaço final no código `99` removido; descrição do `53` alinhada entre CSV e página.
- Erro de digitação ("suass") e `lang="pt-BR"` na página.
- README: seção "Erros Esperados: TODO" substituída por tabela de respostas.
