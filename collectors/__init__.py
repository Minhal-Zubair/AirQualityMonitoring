"""Provider collectors (M4). Importing requires `backend/` on sys.path (see backend/tests/_paths.py)."""
import logging

logging.getLogger("airpulse.collectors").addHandler(logging.NullHandler())  # library: no output unless configured
