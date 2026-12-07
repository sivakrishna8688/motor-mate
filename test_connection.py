"""Check the MySQL settings before starting Motor Mate.

Settings come from config.py, then .streamlit/secrets.toml ([mysql]), then MM_DB_* environment variables.

Run:  py test_connection.py      (Windows)
      python3 test_connection.py (Mac/Linux)
"""
import os
import sys

os.environ.setdefault("STREAMLIT_LOG_LEVEL", "error")
import data  # noqa: E402

try:
    m = data.mysql_settings()
except Exception as err:
    print(f"The MySQL settings are not valid: {err}")
    sys.exit(1)
source = "secrets.toml" if data._secrets_mysql() else "config.py"
print(f"Settings from {source} (MM_DB_* environment variables, if set, override them).")
print(f"Connecting to {m['host']}:{m['port']} as {m['user']} (database: {m['database']}, ssl_mode: {m['ssl_mode']}) ...")
try:
    conn = data._connect(with_db=False)
except Exception as err:
    print(f"\nCould not connect to the server:\n  {err}\n")
    print("Check: host and port spelled right; on a network that can reach the server (VPN, campus Wi-Fi);")
    print("the server's firewall / allowed-IP list includes this computer; username and password right;")
    print("ssl_mode and ssl_ca set if the server requires SSL.")
    sys.exit(1)
cur = conn.cursor()
cur.execute("SELECT VERSION()")
print(f"Connected. Server version: {cur.fetchone()[0]}")
cur.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'")
row = cur.fetchone()
print(f"Encryption: {'SSL (' + row[1] + ')' if row and row[1] else 'none (the connection is not encrypted)'}")
try:
    cur.execute(f"USE `{m['database']}`")
except Exception as err:
    print(f"\nConnected, but can't open database '{m['database']}':\n  {err}")
    print("Check the database (schema) name, or create it / ask for permission to create it.")
    sys.exit(1)
cur.execute("SHOW TABLES")
tables = [t[0] for t in cur.fetchall()]
print(f"Database '{m['database']}' is open. Tables: {', '.join(tables) if tables else 'none yet (the app will create them)'}")
cur.execute("SHOW GRANTS")
print("Your permissions:")
for (g,) in cur.fetchall():
    print("  ", g)
conn.close()
print("\nAll good. Start the app with Start_Motor_Mate.cmd (Windows) or: python3 -m streamlit run app.py")
