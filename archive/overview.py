"""Lazy, reusable map previews. GPX content IDs are immutable."""
import json

from .core import db


def init():
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS track_preview (id TEXT PRIMARY KEY, geometry TEXT NOT NULL)')


def simplify(segments):
    # Keep extremes in consecutive buckets, in traversal order. Never bridge gaps.
    width = max(1, (sum(map(len, segments)) + 59) // 60)
    result = []
    for points in segments:
        if width <= 4 or len(points) <= 6:
            result.append(points)
            continue
        indices = {0, len(points)-1}
        for start in range(0, len(points), width):
            bucket = range(start, min(start + width, len(points)))
            for axis in (0, 1):
                indices.add(min(bucket, key=lambda i: points[i][axis]))
                indices.add(max(bucket, key=lambda i: points[i][axis]))
        result.append([points[i] for i in sorted(indices)])
    return result


def all_tracks():
    with db() as c:
        result = dict(c.execute('SELECT id, geometry FROM track_preview JOIN tracks USING(id)'))
        missing = list(c.execute('SELECT id FROM tracks EXCEPT SELECT id FROM track_preview'))
        for (key,) in missing:
            row = c.execute('SELECT segments FROM tracks WHERE id=?', (key,)).fetchone()
            if row is None:
                continue
            raw = row[0]
            preview = json.dumps(simplify(json.loads(raw)), separators=(',', ':'))
            with c:
                c.execute('BEGIN IMMEDIATE')
                if c.execute('SELECT 1 FROM tracks WHERE id=? AND segments=?',(key,raw)).fetchone():
                    result[key] = preview
                    c.execute('INSERT OR IGNORE INTO track_preview VALUES (?,?)', (key, preview))
    return {key: json.loads(value) for key, value in result.items()}
