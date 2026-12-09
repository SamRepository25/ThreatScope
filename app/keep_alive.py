import logging
import os
from threading import Thread

from flask import Flask, jsonify
from waitress import create_server

logger = logging.getLogger(__name__)
app = Flask(__name__)

_server = None
_thread = None


@app.get("/")
def home():
    return "ThreatScope is running.", 200


@app.get("/healthz")
def health():
    return jsonify(status="ok", service="ThreatScope"), 200


def keep_alive():
    """Start the HTTP health endpoint with a production WSGI server."""
    global _server, _thread

    if _thread and _thread.is_alive():
        logger.info("HTTP health server is already running.")
        return _server

    port = int(os.environ.get("PORT", "8080"))
    _server = create_server(app, host="0.0.0.0", port=port, threads=4)
    _thread = Thread(
        target=_server.run,
        name="threatscope-health-server",
        daemon=True,
    )
    _thread.start()
    logger.info("Production HTTP health server started on port %s.", port)
    return _server
