#!/usr/bin/env python3
"""
Exemplo de integração — envio de ocorrência de transporte para a API de Rastreamento Arco (v2).
Requisitos: Python 3.8+. Usa apenas a biblioteca padrão.

Configuração por variáveis de ambiente (veja README.md desta pasta):
  ARCO_API_KEY, ARCO_ENV (stage|prod), TRANSPORTADORA_NOME, TRANSPORTADORA_CNPJ,
  REMETENTE_NOME, REMETENTE_CNPJ, NOTA_FISCAL, ARCO_API_URL e ARCO_RETRY (opcionais)
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

URLS = {
    "stage": "https://supply-api-gw.stage.arcocv.co/v2/tracking/events",
    "prod": "https://tracking.arcoeducacao.com.br/v2/tracking/events",
}
MAX_TENTATIVAS = 3 if os.getenv("ARCO_RETRY") == "1" else 1
TIMEOUT_S = 30

ambiente = os.getenv("ARCO_ENV", "stage")
ambiente = "stage" if ambiente == "test" else ambiente  # 'test' = alias legado de 'stage'
API_KEY = os.getenv("ARCO_API_KEY")
TRANSPORTADORA_NOME = os.getenv("TRANSPORTADORA_NOME")
TRANSPORTADORA_CNPJ = os.getenv("TRANSPORTADORA_CNPJ")
REMETENTE_NOME = os.getenv("REMETENTE_NOME")
REMETENTE_CNPJ = os.getenv("REMETENTE_CNPJ")
NOTA_FISCAL = os.getenv("NOTA_FISCAL")


def validar_config():
    faltando = [n for n, v in [("ARCO_API_KEY", API_KEY), ("TRANSPORTADORA_NOME", TRANSPORTADORA_NOME),
                               ("TRANSPORTADORA_CNPJ", TRANSPORTADORA_CNPJ),
                               ("REMETENTE_NOME", REMETENTE_NOME), ("REMETENTE_CNPJ", REMETENTE_CNPJ),
                               ("NOTA_FISCAL", NOTA_FISCAL)] if not v]
    if faltando:
        raise ValueError("Variáveis de ambiente obrigatórias ausentes: " + ", ".join(faltando))
    if ambiente not in URLS and not os.getenv("ARCO_API_URL"):
        raise ValueError(f"ARCO_ENV deve ser 'stage' ou 'prod' (recebido: {ambiente})")
    for nome, valor in [("TRANSPORTADORA_CNPJ", TRANSPORTADORA_CNPJ), ("REMETENTE_CNPJ", REMETENTE_CNPJ)]:
        if not re.fullmatch(r"\d{14}", valor):
            raise ValueError(f"{nome} deve conter 14 dígitos, somente números")


def iso(offset_horas=0):
    """ISO 8601 em UTC com sufixo Z, sem microssegundos."""
    dt = datetime.now(timezone.utc) + timedelta(hours=offset_horas)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def montar_payload():
    return {
        "data_geracao_evento": iso(),
        "transportadora": TRANSPORTADORA_NOME,
        "cnpj_transportadora": TRANSPORTADORA_CNPJ,
        "nota_fiscal": NOTA_FISCAL,
        "emissao_conhecimento": iso(-48),
        "remetente": {"nome": REMETENTE_NOME, "cnpj": REMETENTE_CNPJ},
        "previsao_de_entrega": iso(4),
        "data_de_entrega": None,  # preencher somente quando a entrega for concluída
        "status": "CHEGADA NA CIDADE OU FILIAL DE DESTINO",
        "codigo_status": "98",
        "events": [
            {"data_hora": iso(-47), "codigo": "00", "descricao_codigo": "Processo de Transporte já Iniciado",
             "descricao": "Mercadoria coletada no remetente"},
            {"data_hora": iso(-1), "codigo": "98", "descricao_codigo": "Chegada na cidade ou filial de destino",
             "descricao": "Mercadoria chegou à filial de destino"},
        ],
    }


class SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def enviar(url, payload):
    """Retorna (status_http, corpo). Repete apenas em falha de rede ou HTTP >= 500."""
    opener = urllib.request.build_opener(SemRedirecionamento())
    dados = json.dumps(payload).encode("utf-8")
    for tentativa in range(1, MAX_TENTATIVAS + 1):
        req = urllib.request.Request(url, data=dados, method="POST",
                                     headers={"Content-Type": "application/json", "x-api-key": API_KEY})
        try:
            with opener.open(req, timeout=TIMEOUT_S) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            corpo = e.read().decode("utf-8", "replace")
            if e.code >= 500 and tentativa < MAX_TENTATIVAS:
                print(f"[AVISO] HTTP {e.code} (tentativa {tentativa}/{MAX_TENTATIVAS}); nova tentativa em {2 ** (tentativa - 1)}s", file=sys.stderr)
                time.sleep(2 ** (tentativa - 1))
                continue
            return e.code, corpo  # 401/422 e demais 4xx: não repetir sem corrigir
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"[AVISO] Falha de rede (tentativa {tentativa}/{MAX_TENTATIVAS}): {e}", file=sys.stderr)
            if tentativa == MAX_TENTATIVAS:
                raise
            time.sleep(2 ** (tentativa - 1))


def main():
    try:
        validar_config()
        url = os.getenv("ARCO_API_URL") or URLS[ambiente]
        if not url.lower().startswith("https://"):
            raise ValueError("Use uma URL HTTPS.")
        payload = montar_payload()
        print(f"[INFO] Ambiente: {ambiente} | NF: {payload['nota_fiscal']} | codigo_status: {payload['codigo_status']}")
        print(f"[INFO] POST {url}")
        status, corpo = enviar(url, payload)
    except Exception as e:  # noqa: BLE001
        print(f"[ERRO] {e}", file=sys.stderr)
        return 1
    if status == 202:
        print(f"[SUCESSO] Evento aceito (HTTP {status}). Resposta: {corpo}")
        return 0
    print(f"[ERRO] HTTP {status}. Resposta: {corpo}", file=sys.stderr)
    if status in (401, 403):
        print("[DICA] Verifique ARCO_API_KEY e se a chave pertence ao ambiente escolhido.", file=sys.stderr)
    if status == 422:
        print("[DICA] Corrija o payload (campos obrigatórios, datas com Z/offset, CNPJ com 14 dígitos, códigos 00–99).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
