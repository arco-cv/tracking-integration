#!/usr/bin/env node
/**
 * Exemplo de integração — envio de ocorrência de transporte para a API de Rastreamento Arco (v2).
 * Requisitos: Node.js 18+ (usa fetch nativo). Sem dependências externas.
 *
 * Configuração por variáveis de ambiente (veja README.md desta pasta):
 *   ARCO_API_KEY, ARCO_ENV (stage|prod), TRANSPORTADORA_NOME, TRANSPORTADORA_CNPJ,
 *   REMETENTE_NOME, REMETENTE_CNPJ, NOTA_FISCAL, ARCO_API_URL e ARCO_RETRY (opcionais)
 */
'use strict';

const URLS = {
  stage: 'https://supply-api-gw.stage.arcocv.co/v2/tracking/events',
  prod: 'https://tracking.arcoeducacao.com.br/v2/tracking/events',
};
const MAX_TENTATIVAS = process.env.ARCO_RETRY === '1' ? 3 : 1;
const TIMEOUT_MS = 30000;

const env = process.env;
const config = {
  apiKey: env.ARCO_API_KEY,
  ambiente: env.ARCO_ENV === 'test' ? 'stage' : (env.ARCO_ENV || 'stage'), // 'test' = alias legado de 'stage'
  transportadoraNome: env.TRANSPORTADORA_NOME,
  transportadoraCnpj: env.TRANSPORTADORA_CNPJ,
  remetenteNome: env.REMETENTE_NOME,
  remetenteCnpj: env.REMETENTE_CNPJ,
  notaFiscal: env.NOTA_FISCAL,
};

function validarConfig() {
  const faltando = [];
  if (!config.apiKey) faltando.push('ARCO_API_KEY');
  if (!config.transportadoraNome) faltando.push('TRANSPORTADORA_NOME');
  if (!config.transportadoraCnpj) faltando.push('TRANSPORTADORA_CNPJ');
  if (!config.remetenteNome) faltando.push('REMETENTE_NOME');
  if (!config.remetenteCnpj) faltando.push('REMETENTE_CNPJ');
  if (!config.notaFiscal) faltando.push('NOTA_FISCAL');
  if (faltando.length) throw new Error(`Variáveis de ambiente obrigatórias ausentes: ${faltando.join(', ')}`);
  if (!URLS[config.ambiente] && !env.ARCO_API_URL) throw new Error(`ARCO_ENV deve ser 'stage' ou 'prod' (recebido: ${config.ambiente})`);
  for (const [nome, valor] of [['TRANSPORTADORA_CNPJ', config.transportadoraCnpj], ['REMETENTE_CNPJ', config.remetenteCnpj]]) {
    if (!/^\d{14}$/.test(valor)) throw new Error(`${nome} deve conter 14 dígitos, somente números`);
  }
}

// Datas em ISO 8601 UTC (sufixo Z), sem milissegundos.
const iso = (offsetHoras = 0) => new Date(Date.now() + offsetHoras * 3600e3).toISOString().replace(/\.\d{3}Z$/, 'Z');

function montarPayload() {
  return {
    data_geracao_evento: iso(),
    transportadora: config.transportadoraNome,
    cnpj_transportadora: config.transportadoraCnpj,
    nota_fiscal: config.notaFiscal,
    emissao_conhecimento: iso(-48),
    remetente: { nome: config.remetenteNome, cnpj: config.remetenteCnpj },
    previsao_de_entrega: iso(4),
    data_de_entrega: null, // preencher somente quando a entrega for concluída
    status: 'CHEGADA NA CIDADE OU FILIAL DE DESTINO',
    codigo_status: '98',
    events: [
      { data_hora: iso(-47), codigo: '00', descricao_codigo: 'Processo de Transporte já Iniciado', descricao: 'Mercadoria coletada no remetente' },
      { data_hora: iso(-1), codigo: '98', descricao_codigo: 'Chegada na cidade ou filial de destino', descricao: 'Mercadoria chegou à filial de destino' },
    ],
  };
}

const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

async function enviar(url, payload) {
  for (let tentativa = 1; tentativa <= MAX_TENTATIVAS; tentativa++) {
    let resp, corpo;
    try {
      resp = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-api-key': config.apiKey },
        body: JSON.stringify(payload),
        redirect: 'manual',
        signal: AbortSignal.timeout(TIMEOUT_MS),
      });
      corpo = await resp.text();
    } catch (err) {
      console.error(`[AVISO] Falha de rede (tentativa ${tentativa}/${MAX_TENTATIVAS}): ${err.message}`);
      if (tentativa === MAX_TENTATIVAS) throw err;
      await esperar(1000 * 2 ** (tentativa - 1));
      continue;
    }
    if (resp.status === 202) return { status: resp.status, corpo };
    if (resp.status >= 500 && tentativa < MAX_TENTATIVAS) {
      console.error(`[AVISO] HTTP ${resp.status} (tentativa ${tentativa}/${MAX_TENTATIVAS}); nova tentativa em ${2 ** (tentativa - 1)}s`);
      await esperar(1000 * 2 ** (tentativa - 1));
      continue;
    }
    return { status: resp.status, corpo }; // 401/422 e demais 4xx: não repetir sem corrigir
  }
}

(async () => {
  try {
    validarConfig();
    const url = env.ARCO_API_URL || URLS[config.ambiente];
    if (new URL(url).protocol !== 'https:') throw new Error('Use uma URL HTTPS.');
    const payload = montarPayload();
    console.log(`[INFO] Ambiente: ${config.ambiente} | NF: ${payload.nota_fiscal} | codigo_status: ${payload.codigo_status}`);
    console.log(`[INFO] POST ${url}`);
    const { status, corpo } = await enviar(url, payload);
    if (status === 202) {
      console.log(`[SUCESSO] Evento aceito (HTTP ${status}). Resposta: ${corpo}`);
    } else {
      console.error(`[ERRO] HTTP ${status}. Resposta: ${corpo}`);
      if (status === 401 || status === 403) console.error('[DICA] Verifique ARCO_API_KEY e se a chave pertence ao ambiente escolhido.');
      if (status === 422) console.error('[DICA] Corrija o payload (campos obrigatórios, datas com Z/offset, CNPJ com 14 dígitos, códigos 00–99).');
      process.exit(1);
    }
  } catch (err) {
    console.error(`[ERRO] ${err.message}`);
    process.exit(1);
  }
})();
