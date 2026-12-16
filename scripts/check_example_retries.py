"""Regression checks for the Node.js and Python tracking examples."""

import importlib.util
import os
import ssl
import subprocess
import sys
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {
    "Node.js": ["node", str(ROOT / "nodejs/example.js")],
    "Python": [sys.executable, str(ROOT / "python/example.py")],
}
TRANSACTION_ID = "transacao-local-257"


@contextmanager
def mock_https(responses):
    remaining = iter(responses)
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append(self.rfile.read(int(self.headers["Content-Length"])))
            status = next(remaining, None)
            if status is None:
                self.close_connection = True
                return
            self.send_response(status)
            self.send_header("Content-Length", "100")
            self.send_header("X-Transaction-ID", TRANSACTION_ID)
            self.end_headers()
            # Close with an incomplete body after headers have been sent.
            self.wfile.write(b"partial")

        def log_message(self, *_args):
            pass

    with TemporaryDirectory() as directory:
        certificate = Path(directory) / "localhost.pem"
        key = Path(directory) / "localhost.key"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=DNS:localhost",
                "-keyout",
                str(key),
                "-out",
                str(certificate),
            ],
            check=True,
            capture_output=True,
        )
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(certificate, key)
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            environment = {
                **os.environ,
                "ARCO_API_URL": f"https://localhost:{server.server_port}/v2/tracking/events",
                "ARCO_API_KEY": "mock-key",
                "ARCO_ENV": "stage",
                "ARCO_RETRY": "1",
                "TRANSPORTADORA_NOME": "Transportadora de teste",
                "TRANSPORTADORA_CNPJ": "12345678000190",
                "REMETENTE_NOME": "Remetente de teste",
                "REMETENTE_CNPJ": "98765432000100",
                "NOTA_FISCAL": "123456",
                "NODE_EXTRA_CA_CERTS": str(certificate),
                "SSL_CERT_FILE": str(certificate),
                "NO_PROXY": "localhost,127.0.0.1",
                "no_proxy": "localhost,127.0.0.1",
            }
            try:
                yield environment, received
            finally:
                server.shutdown()
                thread.join()


class ExampleTests(unittest.TestCase):
    def test_truncated_response_preserves_status_and_transaction_id(self):
        for language, command in SCRIPTS.items():
            for status in (202, 401, 422):
                with (
                    self.subTest(language=language, status=status),
                    mock_https([status]) as (env, received),
                ):
                    result = subprocess.run(
                        command, env=env, capture_output=True, text=True, timeout=12
                    )
                    self.assertEqual(result.returncode, 0 if status == 202 else 1)
                    self.assertEqual(len(received), 1)
                    self.assertIn(f"HTTP {status}", result.stdout + result.stderr)
                    self.assertIn(f"X-Transaction-ID: {TRANSACTION_ID}", result.stdout)

    def test_python_retries_disconnect_before_status(self):
        with mock_https([None, 202]) as (env, received):
            result = subprocess.run(
                SCRIPTS["Python"], env=env, capture_output=True, text=True, timeout=12
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(received), 2)
            self.assertIn("HTTP 202", result.stdout)

    def test_python_retries_connection_reset(self):
        spec = importlib.util.spec_from_file_location(
            "tracking_example", ROOT / "python/example.py"
        )
        example = importlib.util.module_from_spec(spec)
        with patch.object(sys, "dont_write_bytecode", True):
            spec.loader.exec_module(example)
        success = MagicMock()
        success.getcode.return_value = 202
        success.headers.get.return_value = TRANSACTION_ID
        with (
            patch.object(example, "API_KEY", "mock-key"),
            patch.object(example, "MAX_TENTATIVAS", 3),
            patch.object(example.time, "sleep") as sleep,
            patch.object(example.urllib.request, "build_opener") as build,
        ):
            opener = build.return_value
            opener.open.side_effect = [ConnectionResetError(), success]
            self.assertEqual(
                example.enviar("https://localhost", {}), (202, TRANSACTION_ID)
            )
            self.assertEqual(opener.open.call_count, 2)
            sleep.assert_called_once_with(1)

    def test_invalid_keys_are_rejected_without_echo(self):
        with mock_https([]) as (env, received):
            for language, command in SCRIPTS.items():
                for key in ("secret-fixture\n", "secret-fixture\r\ninternal"):
                    with self.subTest(language=language):
                        result = subprocess.run(
                            command,
                            env={**env, "ARCO_API_KEY": key},
                            capture_output=True,
                            text=True,
                            timeout=12,
                        )
                        self.assertEqual(result.returncode, 1)
                        self.assertIn("ARCO_API_KEY", result.stderr)
                        self.assertNotIn(
                            "secret-fixture", result.stdout + result.stderr
                        )
            self.assertEqual(received, [])


if __name__ == "__main__":
    unittest.main()
