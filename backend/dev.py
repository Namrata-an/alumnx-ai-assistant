"""Runs the app on a PC where antivirus software damages MCP replies.

Avast's Web Shield labels the jobs portal's replies "chunked" but sends them
unchunked, so strict programs wait forever. HTTP/1.0 has no chunks, so this file
asks the portal that way. Certificates are still checked. It is only for local
work: the deployed app does not use this file.

Usage, from the backend folder:  python dev.py [serve | check | eval]
"""
import asyncio
import runpy
import socket
import ssl
import sys

import httpx2
from mcp.client.streamable_http import streamable_http_client

from app import config, jobs


def ask(request, body):
    context = ssl.create_default_context()
    with socket.create_connection((request.url.host, 443), 40) as raw, \
            context.wrap_socket(raw, server_hostname=request.url.host) as connection:
        kept = {key: value for key, value in request.headers.items()
                if key not in ("host", "connection", "accept-encoding", "content-length", "transfer-encoding")}
        kept |= {"host": request.url.host, "content-length": str(len(body))}
        head = f"{request.method} {request.url.raw_path.decode()} HTTP/1.0\r\n"
        head += "".join(f"{key}: {value}\r\n" for key, value in kept.items())
        connection.sendall(head.encode() + b"\r\n" + body)
        reply = b""
        while part := connection.recv(65536):
            reply += part
    head, _, content = reply.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    headers = [tuple(part.strip() for part in line.split(":", 1)) for line in lines[1:]]
    headers = [(key, value) for key, value in headers if key.lower() not in ("transfer-encoding", "content-length")]
    return httpx2.Response(int(lines[0].split()[1]), headers=headers, content=content)


class Http10(httpx2.AsyncBaseTransport):
    async def handle_async_request(self, request):
        if request.method == "GET":
            # An optional stream that never ends. MCP lets a server say no with 405.
            return httpx2.Response(405)
        try:
            return await asyncio.to_thread(ask, request, await request.aread())
        except OSError as error:
            raise httpx2.ConnectError("The portal did not reply") from error


if __name__ == "__main__":
    if config.MCP_URL:
        jobs.portal = lambda: streamable_http_client(
            config.MCP_URL, http_client=httpx2.AsyncClient(transport=Http10()))
    command = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if command == "check":
        runpy.run_module("app.check", run_name="__main__")
    elif command == "eval":
        runpy.run_path("eval/run.py", run_name="__main__")
    else:
        import uvicorn

        from app.main import app
        uvicorn.run(app, host="127.0.0.1", port=8000)
