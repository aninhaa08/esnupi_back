from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

load_dotenv()

from .config import Config
from .extensions import db, jwt, migrate


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config is not None:
        app.config.update(test_config)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": "http://localhost:5173"}})

    from .errors import register_error_handlers

    register_error_handlers(app)

    from . import models

    from .routes.auth import bp as auth_bp
    from .routes.appointments import bp as appointments_bp
    from .routes.health import bp as health_bp
    from app.routes.pets import bp as pets_bp
    from app.routes.vaccine_records import bp as vaccine_records_bp
    from app.routes.medication_records import bp as medication_records_bp
    from app.routes.vet_visits import bp as vet_visits_bp

    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(appointments_bp, url_prefix="/api")
    app.register_blueprint(pets_bp, url_prefix="/api")
    app.register_blueprint(vaccine_records_bp, url_prefix="/api")
    app.register_blueprint(medication_records_bp, url_prefix="/api")
    app.register_blueprint(vet_visits_bp, url_prefix="/api")

    return app