#!/usr/bin/env php
<?php
/**
 * Exemplo de integração — envio de ocorrência de transporte para a API de Rastreamento Arco (v2).
 * Requisitos: PHP 7.4+ com extensão cURL.
 *
 * Configuração por variáveis de ambiente (veja README.md desta pasta):
 *   ARCO_API_KEY, ARCO_ENV (stage|prod), TRANSPORTADORA_NOME, TRANSPORTADORA_CNPJ,
 *   REMETENTE_NOME, REMETENTE_CNPJ, NOTA_FISCAL, ARCO_API_URL e ARCO_RETRY (opcionais)
 */

const URLS = [
    'stage' => 'https://supply-api-gw.stage.arcocv.co/v2/tracking/events',
    'prod'  => 'https://tracking.arcoeducacao.com.br/v2/tracking/events',
];
const TIMEOUT_S = 30;

function cfg(string $nome, ?string $padrao = null): ?string
{
    $v = getenv($nome);
    return ($v === false || $v === '') ? $padrao : $v;
}

function iso(int $offsetHoras = 0): string
{
    return gmdate('Y-m-d\TH:i:s\Z', time() + $offsetHoras * 3600);
}

function falhar(string $msg): void
{
    fwrite(STDERR, "[ERRO] $msg\n");
    exit(1);
}

$ambiente = cfg('ARCO_ENV', 'stage');
if ($ambiente === 'test') { $ambiente = 'stage'; } // 'test' = alias legado de 'stage'
$apiKey = cfg('ARCO_API_KEY');
$transpNome = cfg('TRANSPORTADORA_NOME');
$transpCnpj = cfg('TRANSPORTADORA_CNPJ');
$remNome = cfg('REMETENTE_NOME');
$remCnpj = cfg('REMETENTE_CNPJ');
$notaFiscal = cfg('NOTA_FISCAL');
$urlCustom = cfg('ARCO_API_URL');

$faltando = [];
foreach (['ARCO_API_KEY' => $apiKey, 'TRANSPORTADORA_NOME' => $transpNome, 'TRANSPORTADORA_CNPJ' => $transpCnpj,
          'REMETENTE_NOME' => $remNome, 'REMETENTE_CNPJ' => $remCnpj, 'NOTA_FISCAL' => $notaFiscal] as $n => $v) {
    if (!$v) { $faltando[] = $n; }
}
if ($faltando) { falhar('Variáveis de ambiente obrigatórias ausentes: ' . implode(', ', $faltando)); }
if (preg_match('/[^\x21-\x7E]/', $apiKey)) {
    falhar('ARCO_API_KEY deve conter somente caracteres ASCII visíveis, sem espaços ou quebras de linha.');
}
if (!isset(URLS[$ambiente])) { falhar("ARCO_ENV deve ser 'stage' ou 'prod'."); }
foreach (['TRANSPORTADORA_CNPJ' => $transpCnpj, 'REMETENTE_CNPJ' => $remCnpj] as $n => $v) {
    if (!preg_match('/^\d{14}$/', $v)) { falhar("$n deve conter 14 dígitos, somente números"); }
}
if (!function_exists('curl_init')) { falhar('Extensão cURL do PHP não está habilitada'); }

$payload = [
    'data_geracao_evento'  => iso(),
    'transportadora'       => $transpNome,
    'cnpj_transportadora'  => $transpCnpj,
    'nota_fiscal'          => $notaFiscal,
    'emissao_conhecimento' => iso(-48),
    'remetente'            => ['nome' => $remNome, 'cnpj' => $remCnpj],
    'previsao_de_entrega'  => iso(4),
    'data_de_entrega'      => null, // preencher somente quando a entrega for concluída
    'status'               => 'CHEGADA NA CIDADE OU FILIAL DE DESTINO',
    'codigo_status'        => '98',
    'events'               => [
        ['data_hora' => iso(-47), 'codigo' => '00', 'descricao_codigo' => 'Processo de Transporte já Iniciado', 'descricao' => 'Mercadoria coletada no remetente'],
        ['data_hora' => iso(-1),  'codigo' => '98', 'descricao_codigo' => 'Chegada na cidade ou filial de destino', 'descricao' => 'Mercadoria chegou à filial de destino'],
    ],
];

$url = URLS[$ambiente];
if ($urlCustom !== null && $urlCustom !== $url) {
    $mockLocal = '~\Ahttps://(?:localhost|host\.docker\.internal)(?::[0-9]{1,5})?/v2/tracking/events\z~';
    if ($apiKey !== 'mock-key' || !preg_match($mockLocal, $urlCustom)) {
        falhar('ARCO_API_URL deve corresponder ao ambiente ou usar o mock HTTPS local com a chave fictícia mock-key.');
    }
    $url = $urlCustom;
}
$maxTentativas = cfg('ARCO_RETRY') === '1' ? 3 : 1;
$json = json_encode($payload, JSON_UNESCAPED_UNICODE);
echo "[INFO] Ambiente: $ambiente\n";
echo "[INFO] POST $url\n";

$status = 0;
for ($t = 1; $t <= $maxTentativas; $t++) {
    $transactionId = null;
    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => $json,
        CURLOPT_HTTPHEADER     => ['Content-Type: application/json', "x-api-key: $apiKey"],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT        => TIMEOUT_S,
        CURLOPT_PROTOCOLS      => CURLPROTO_HTTPS,
        CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_HEADERFUNCTION => static function ($ch, string $linha) use (&$transactionId): int {
            if (strncmp($linha, 'HTTP/', 5) === 0) {
                $transactionId = null;
            } elseif (stripos($linha, 'X-Transaction-ID:') === 0) {
                $transactionId = trim(substr($linha, strlen('X-Transaction-ID:')));
            }
            return strlen($linha);
        },
    ]);
    curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    $transitorio = ($status === 0) || ($status >= 500);
    if ($status === 202 || !$transitorio || $t === $maxTentativas) { break; }
    fwrite(STDERR, "[AVISO] " . ($status === 0 ? "Falha de rede antes do status HTTP" : "HTTP $status") . " (tentativa $t/" . $maxTentativas . "); nova tentativa em " . (2 ** ($t - 1)) . "s\n");
    sleep(2 ** ($t - 1));
}

if ($transactionId) { echo "X-Transaction-ID: $transactionId\n"; }
if ($status === 202) {
    echo "[SUCESSO] Evento aceito (HTTP $status).\n";
    exit(0);
}
if ($status === 0) { falhar("Falha de rede antes de receber o status HTTP."); }
fwrite(STDERR, "[ERRO] HTTP $status.\n");
if ($status === 401 || $status === 403) { fwrite(STDERR, "[DICA] Verifique ARCO_API_KEY e se a chave pertence ao ambiente escolhido.\n"); }
if ($status === 422) { fwrite(STDERR, "[DICA] Corrija o payload (campos obrigatórios, datas com Z/offset, CNPJ com 14 dígitos, códigos 00–99).\n"); }
exit(1);
