"""App settings.

PREVIEW_MODE: True gives a temporary, read-only screen walkthrough. Normal mode (False) saves local records.

The booking rules below are used to validate appointment requests and the owner's scheduling.
They are placeholders. Confirm the real hours and number of bays with Jack.
"""
PREVIEW_MODE = False

# MySQL connection. The tables are created automatically on first start.
# For a remote/hosted server, put its details in .streamlit/secrets.toml under [mysql] (copy secrets.toml.example);
# they override these values. Environment variables MM_DB_HOST, MM_DB_PORT, MM_DB_USER, MM_DB_PASSWORD, MM_DB_NAME,
# MM_DB_SSL_MODE, MM_DB_SSL_CA and MM_DB_CONNECT_TIMEOUT override both.
# Local MySQL. Replace the password, or override any value with .streamlit/secrets.toml or environment variables.
# Never commit real credentials to Git.
MYSQL = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "your-password-here",
    "database": "motor_mate",
    # disabled | preferred (encrypt if the server offers it) | required | verify_ca | verify_identity
    "ssl_mode": "preferred",
    "ssl_ca": "",                 # path to the server's CA certificate (.pem); needed for verify_ca / verify_identity
    "connect_timeout": 10,        # seconds
}

# Opening hours by weekday (0 = Monday … 6 = Sunday): (opening hour, closing hour), or None when closed.
SHOP_HOURS = {0: (8, 17), 1: (8, 17), 2: (8, 17), 3: (8, 17), 4: (8, 17), 5: (8, 13), 6: None}
SLOT_MINUTES = 30        # appointment times are offered every 30 minutes
SERVICE_BAYS = 2         # confirmed visits that can start at the same time
MIN_HOURS_NOTICE = 2     # customers must book at least this far ahead
MAX_DAYS_AHEAD = 60      # and no further ahead than this
NOTES_MAX_CHARS = 255    # customer notes on a booking (APPOINTMENT.customer_notes is VARCHAR(255))
