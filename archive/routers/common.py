from fastapi import HTTPException


async def payload(req, limit):
    if req.headers.get('x-gpx-action') != '1':
        raise HTTPException(403,'Ungültige Herkunft')
    data=bytearray()
    async for chunk in req.stream():
        if len(data)+len(chunk)>limit:
            raise HTTPException(413,'Datei zu groß')
        data.extend(chunk)
    return bytes(data)
