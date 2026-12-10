from flask import Flask
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from audit import configure_logging
from routes import register_routes


def create_app():
    configure_logging()

    app = Flask(__name__)

    limiter = Limiter(
        get_remote_address,
        app=app,
        default_limits=["10 per minute"]
    )

    register_routes(app, limiter)

    return app


app = create_app()

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000
    )
