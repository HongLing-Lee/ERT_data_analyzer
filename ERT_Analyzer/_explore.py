import sqlite3, sys
conn = sqlite3.connect(r'E:\ERT_Analyzer\ZWE07.cye')
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cur.fetchall()
print('Tables:', tables)
for (tname,) in tables:
    print(f'\n--- Table: {tname!r} ---')
    cur.execute(f'PRAGMA table_info("{tname}")')
    cols = cur.fetchall()
    for c in cols:
        print(f'  {c}')
    cur.execute(f'SELECT COUNT(*) FROM "{tname}"')
    count = cur.fetchone()[0]
    print(f'  Row count: {count}')
    if count > 0 and count <= 3:
        cur.execute(f'SELECT * FROM "{tname}"')
        rows = cur.fetchall()
        for r in rows:
            print(f'  Row: {r}')
    elif count > 3:
        cur.execute(f'SELECT * FROM "{tname}" LIMIT 3')
        rows = cur.fetchall()
        for r in rows:
            print(f'  Row: {r}')
        # Also show last row
        cur.execute(f'SELECT * FROM "{tname}" ORDER BY rowid DESC LIMIT 1')
        last = cur.fetchone()
        print(f'  Last Row: {last}')
conn.close()
