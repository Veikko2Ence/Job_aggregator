"""Fetch bounded public HTTPS responses without redirecting or re-resolving DNS."""
import http.client
import ipaddress
import json
import socket
import ssl
import time
from urllib.parse import parse_qsl, quote, urlsplit

from app.collectors.trudvsem import ImportFailure

LIMIT = 4 * 1024 * 1024


def parse_endpoint(url):
    try:
        parts = urlsplit(url)
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.port not in (443, None) or parts.fragment or "\\" in url
                or any(ord(c) < 32 for c in url)):
            raise ValueError()
        parts.hostname.encode("idna")
        if any(k.lower() in {"key", "token", "api_key", "apikey", "access_token", "password"}
               for k, _ in parse_qsl(parts.query)):
            raise ImportFailure("Используйте публичный URL без ключей и паролей.")
        return parts
    except ValueError as exc:
        raise ImportFailure("Укажите публичный HTTPS-адрес API без логина и нестандартного порта.") from exc


def fetch_json(url, *, html=False):
    parts = parse_endpoint(url)
    host = parts.hostname.encode("idna").decode("ascii")
    path = quote(parts.path or "/", safe="/%:@-._~")
    if parts.query:
        path += "?" + quote(parts.query, safe="=&%+,:/?")
    try:
        addresses = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        ip = ipaddress.ip_address(addresses[0][4][0])
        if not ip.is_global or ip.is_multicast:
            raise ImportFailure("Доступ разрешён только к публичным адресам.")
        # Connect to the checked IPv4 address, retaining host for TLS verification and SNI.
        with socket.create_connection((str(ip), 443), timeout=12) as raw:
            with ssl.create_default_context().wrap_socket(raw, server_hostname=host) as sock:
                conn = http.client.HTTPSConnection(host, timeout=60)
                conn.sock = sock
                try:
                    sock.settimeout(60)
                    conn.request("GET", path, headers={"Accept": "text/html" if html else "application/json", "User-Agent": "JobAgg/1.0"})
                    response = conn.getresponse()
                    if response.status != 200:
                        raise ImportFailure(f"Источник ответил HTTP {response.status}. Укажите прямой адрес API.")
                    data = bytearray()
                    deadline = time.monotonic() + 30
                    while chunk := response.read1(65536):
                        data.extend(chunk)
                        if len(data) > LIMIT:
                            raise ImportFailure("Ответ больше 4 МБ. Уменьшите лимит в URL.")
                        if time.monotonic() > deadline:
                            raise TimeoutError()
                    return data.decode("utf8") if html else json.loads(data)
                finally:
                    conn.close()
    except TimeoutError as exc:
        raise ImportFailure("Источник не ответил вовремя. Повторите позже.") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise ImportFailure("Не удалось подключиться к источнику по HTTPS.") from exc
    except (ValueError, RecursionError) as exc:
        raise ImportFailure("Ожидается JSON. Проверьте адрес API и формат ответа.") from exc
