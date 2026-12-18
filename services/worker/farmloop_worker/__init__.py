"""Farm Loop H0 MQTT bridge worker.

The worker connects to the managed MQTT broker with the ``bridge-h0``
principal, ingests device messages into Postgres (via direct ``psycopg``
using ``DATABASE_URL``), dispatches queued commands, and runs the expiry,
offline and config-sync sweepers described in docs/05 §10.
"""

__version__ = "0.1.0"
