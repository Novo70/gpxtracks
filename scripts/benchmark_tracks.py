"""Run from the project root with python -m scripts.benchmark_tracks."""
import os
import tempfile
from statistics import median
from time import perf_counter
from unittest.mock import patch

from fastapi.testclient import TestClient
from archive import core, main


def populate(start, end):
    for i in range(start, end):
        lat = 51 if i % 100 == 0 else 35 + (i % 1500) / 100
        points = ''.join(f'<trkpt lat="{lat}" lon="{9+j/10000}"/>' for j in range(100))
        raw = f'<gpx><trk><name>Tour {i}</name><desc>{"x"*1024}</desc><trkseg>{points}</trkseg></trk></gpx>'
        core.ingest(f'{i}.gpx', raw.encode())


def measure(client, query, encoding):
    times = []
    for _ in range(3):
        start = perf_counter()
        response = client.get('/api/tracks'+query, headers={'Accept-Encoding': encoding})
        response.raise_for_status()
        times.append(perf_counter()-start)
    return (len(response.json()), len(response.content), int(response.headers['content-length']),
            response.headers.get('content-encoding','identity'), round(median(times)*1000, 1))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GPX_DATA=tmp), \
            patch.object(main, 'start_workers'), patch.object(main, 'stop_workers'), TestClient(main.app) as client:
        start = 0
        print('tracks query hits raw_bytes wire_bytes encoding median_ms')
        for count in (650, 2000, 5000):
            populate(start, count)
            start = count
            for query in ('', '?lat=51&lon=9&radius=5'):
                for encoding in ('identity', 'gzip'):
                    print(count, query or 'all', *measure(client, query, encoding), flush=True)
