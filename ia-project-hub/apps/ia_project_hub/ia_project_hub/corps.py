"""The size of what a request may send. Starlette writes a form to /tmp, which is memory on the server, before the
route says who may call it: without a limit, anybody fills the server without an account (audit of 02/12/2026). The
limit is checked before anything is read, and while it is read when the sender does not say its size. Only the routes
that take a zip or an export go further, and only for someone who may call them."""

from __future__ import annotations

import re
from typing import Callable

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ia_project_hub import releases, synchro

MO = 1024 * 1024
USUAL = 8 * MO  # a form, with the screenshot of a validation or the transcript of a workshop
HEAVY = (
    # several zips of releases.MAX_BYTES, dropped at once
    (re.compile(r"/(releases/deposer|releases/[^/]+/deposer|api/releases/dev)$"), 4 * releases.MAX_BYTES),
    # the file of the synchronisation, carried in the address form by its preview
    (re.compile(r"/admin/synchro/(apercu|importer)$"), 4 * synchro.MAX_BYTES),
)


class _TooLarge(Exception):
    pass


class BodyLimit:
    def __init__(self, app: ASGIApp, may_send: Callable[[Request], bool]) -> None:
        self.app = app
        self.may_send = may_send  # whether this person (or token) may send a heavy body: its headers only are read

    async def limit(self, scope: Scope) -> int:
        for path, most in HEAVY:
            if path.search(scope["path"]):
                return most if await run_in_threadpool(self.may_send, Request(scope)) else USUAL
        return USUAL

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return
        most = await self.limit(scope)
        said = dict(scope["headers"]).get(b"content-length", b"")
        if said and (not said.isdigit() or int(said) > most):
            await refuse(send)
            return
        read, over, started = 0, False, False

        async def counted() -> Message:
            nonlocal read, over
            message = await receive()
            read += len(message.get("body", b""))
            if read > most:
                over = True
                raise _TooLarge()
            return message

        async def answered(message: Message) -> None:
            nonlocal started
            if over and not started:
                return  # the route says the form is unreadable: 413 says why, below
            started = True
            await send(message)

        try:
            await self.app(scope, counted, answered)
        except _TooLarge:
            if started:
                raise
        if over and not started:
            await refuse(send)


async def refuse(send: Send) -> None:
    text = b"Request too large."
    headers = [(b"content-type", b"text/plain; charset=utf-8"), (b"content-length", b"%d" % len(text)), (b"connection", b"close")]
    await send({"type": "http.response.start", "status": 413, "headers": headers})
    await send({"type": "http.response.body", "body": text})
