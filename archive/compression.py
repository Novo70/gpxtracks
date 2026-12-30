"""Compress complete API JSON responses only. Downloads and streams pass through."""
import gzip

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders


def accepts_gzip(headers):
    for line in headers.getlist('accept-encoding'):
        for entry in line.lower().split(','):
            coding, _, params = entry.partition(';')
            if coding.strip() != 'gzip':
                continue
            if not params:
                return True
            key, _, value = params.partition('=')
            try:
                return key.strip() == 'q' and 0 < float(value) <= 1
            except ValueError:
                return False
    return False


class JsonGzip:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not scope['path'].startswith('/api/') or scope['method'] == 'HEAD':
            return await self.app(scope, receive, send)

        start = None

        async def respond(message):
            nonlocal start
            if message['type'] == 'http.response.start':
                headers = Headers(scope=message)
                if (headers.get('content-type','').partition(';')[0] == 'application/json'
                        and 'content-encoding' not in headers and 'content-disposition' not in headers
                        and 'content-range' not in headers and 'etag' not in headers):
                    start = message
                    return
            elif start is not None:
                body = message.get('body', b'')
                if message['type'] == 'http.response.body' and not message.get('more_body') and len(body) >= 1024:
                    headers = MutableHeaders(scope=start)
                    headers.add_vary_header('Accept-Encoding')
                    if accepts_gzip(Headers(scope=scope)):
                        # Keep large lists and profiles off the event loop.
                        if len(body) >= 256 * 1024:
                            compressed = await run_in_threadpool(gzip.compress, body, compresslevel=1)
                        else:
                            compressed = gzip.compress(body, compresslevel=1)
                        if len(compressed) < len(body):
                            headers['Content-Encoding'] = 'gzip'
                            headers['Content-Length'] = str(len(compressed))
                            message = dict(message, body=compressed)
                await send(start)
                start = None
            await send(message)

        await self.app(scope, receive, respond)
