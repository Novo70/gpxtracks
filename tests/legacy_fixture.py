def unversion(conn):
    """Simulate the tracks table and version flag of 1.4 before removing older fields."""
    conn.execute('DROP TABLE extraction_errors')
    conn.execute('PRAGMA user_version=0')
    for column in ('center_lat', 'center_lon', 'radius_km'):
        conn.execute(f'ALTER TABLE tracks DROP COLUMN {column}')
