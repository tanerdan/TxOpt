from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config
import os

db = SQLAlchemy()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Upload klasoru olustur
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)

    # Blueprintleri kaydet
    from app.routes.main import main_bp
    from app.routes.parameters import parameters_bp
    from app.routes.settings import settings_bp
    from app.routes.optimize import optimize_bp
    from app.routes.results import results_bp
    from app.routes.cad import cad_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(parameters_bp, url_prefix='/parameters')
    app.register_blueprint(settings_bp, url_prefix='/settings')
    app.register_blueprint(optimize_bp, url_prefix='/optimize')
    app.register_blueprint(results_bp, url_prefix='/results')
    app.register_blueprint(cad_bp)

    # Veritabanini olustur
    with app.app_context():
        db.create_all()
        # Varsayilan degerleri yukle
        from app.models.defaults import load_defaults
        load_defaults()

    return app
