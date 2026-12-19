"""Bounded local event history. Only log curated messages, never request bodies."""
import logging
import sqlite3

from . import core


def init():
    with core.db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            level TEXT NOT NULL, area TEXT NOT NULL, message TEXT NOT NULL,
            filename TEXT, track_id TEXT)''')


def record(area, message, level='Info', filename=None, track_id=None):
    try:
        with core.db() as c:
            c.execute('INSERT INTO events(level,area,message,filename,track_id) VALUES(?,?,?,?,?)',
                      (level,area,message,filename,track_id))
            c.execute('DELETE FROM events WHERE id <= (SELECT max(id) FROM events)-5000')
    except sqlite3.Error:
        logging.exception('Protokolleintrag fehlgeschlagen')


def read(level='', area='', before=None):
    sql = '''SELECT events.*,coalesce(events.filename, tracks.filename) AS resolved FROM events LEFT JOIN tracks ON tracks.id=events.track_id WHERE (?='' OR level=?) AND (?='' OR area=?)
             AND (? IS NULL OR events.id<?) ORDER BY events.id DESC LIMIT 101'''
    with core.db() as c:
        rows = [dict(r) for r in c.execute(sql,(level,level,area,area,before,before))]
    return {'items':rows[:100], 'more':len(rows)>100}
