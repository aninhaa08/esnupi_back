from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

load_dotenv()

from .config import Config
from .extensions import db, migrate


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    CORS(app, resources={r"/api/*": {"origins": "http://localhost:5173"}})

    from . import models

    from .routes.health import bp as health_bp
    app.register_blueprint(health_bp, url_prefix="/api")

    return app