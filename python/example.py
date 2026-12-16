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
    if not re.fullmatch(r"[\x21-\x7E]+", API_KEY):
        raise ValueError("ARCO_API_KEY deve conter somente caracteres ASCII visíveis, sem espaços ou quebras de linha.")
    if ambiente not in URLS:
        raise ValueError("ARCO_ENV deve ser 'stage' ou 'prod'.")
    for nome, valor in [("TRANSPORTADORA_CNPJ", TRANSPORTADORA_CNPJ), ("REMETENTE_CNPJ", REMETENTE_CNPJ)]:
        if not re.fullmatch(r"\d{14}", valor):
            raise ValueError(f"{nome} deve conter 14 dígitos, somente números")


def destino():
    oficial = URLS[ambiente]
    alternativa = os.getenv("ARCO_API_URL")
    if not alternativa or alternativa == oficial:
        return oficial
    mock_local = r"https://(?:localhost|host\.docker\.internal)(?::[0-9]{1,5})?/v2/tracking/events"
    if API_KEY == "mock-key" and re.fullmatch(mock_local, alternativa):
        return alternativa
    raise ValueError(
        "ARCO_API_URL deve corresponder ao ambiente ou usar o mock HTTPS local com a chave fictícia mock-key."
    )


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
    """Retorna status e identificador. Repete falhas de rede antes do status ou HTTP 5xx."""
    opener = urllib.request.build_opener(SemRedirecionamento())
    dados = json.dumps(payload).encode("utf-8")
    for tentativa in range(1, MAX_TENTATIVAS + 1):
        req = urllib.request.Request(url, data=dados, method="POST",
                                     headers={"Content-Type": "application/json", "x-api-key": API_KEY})
        try:
            resposta = opener.open(req, timeout=TIMEOUT_S)
        except urllib.error.HTTPError as erro_http:
            resposta = erro_http
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if tentativa == MAX_TENTATIVAS:
                raise RuntimeError("Falha de rede antes de receber o status HTTP.") from None
            print(f"[AVISO] Falha de rede antes do status HTTP (tentativa {tentativa}/{MAX_TENTATIVAS}).", file=sys.stderr)
            time.sleep(2 ** (tentativa - 1))
            continue
        with resposta:
            status = resposta.getcode()
            transaction_id = resposta.headers.get("X-Transaction-ID")
        if status < 500 or tentativa == MAX_TENTATIVAS:
            return status, transaction_id
        print(f"[AVISO] HTTP {status} (tentativa {tentativa}/{MAX_TENTATIVAS}); nova tentativa em {2 ** (tentativa - 1)}s", file=sys.stderr)
        time.sleep(2 ** (tentativa - 1))


def main():
    try:
        validar_config()
        url = destino()
        payload = montar_payload()
        print(f"[INFO] Ambiente: {ambiente}")
        print(f"[INFO] POST {url}")
        status, transaction_id = enviar(url, payload)
    except Exception as e:  # noqa: BLE001
        print(f"[ERRO] {e}", file=sys.stderr)
        return 1
    if transaction_id:
        print(f"X-Transaction-ID: {transaction_id}")
    if status == 202:
        print(f"[SUCESSO] Evento aceito (HTTP {status}).")
        return 0
    print(f"[ERRO] HTTP {status}.", file=sys.stderr)
    if status in (401, 403):
        print("[DICA] Verifique ARCO_API_KEY e se a chave pertence ao ambiente escolhido.", file=sys.stderr)
    if status == 422:
        print("[DICA] Corrija o payload (campos obrigatórios, datas com Z/offset, CNPJ com 14 dígitos, códigos 00–99).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
