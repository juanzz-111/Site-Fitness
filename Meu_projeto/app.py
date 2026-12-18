
from flask import Flask
from flask_wtf.csrf import CSRFProtect

from config.settings import MAX_CONTENT_LENGTH
from routes.auth_routes import auth_bp
from routes.public_routes import public_bp
from routes.user_routes import user_bp
from routes.admin_routes import admin_bp


csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)

    # Configurações
    app.config.from_object("config.settings")
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

    # Proteção CSRF
    csrf.init_app(app)

    # Registrar Blueprints
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)

    # Tratamento de upload acima do limite
    @app.errorhandler(413)
    def arquivo_muito_grande(_erro):
        return "A imagem deve ter no máximo 3 MB.", 413

    return app


app = create_app()


if __name__ == "__main__":
    from services.auth_service import migrar_administradores_json

    try:
        total = migrar_administradores_json()
        print(f"Migração concluída: {total} administradores.")
    except Exception:
        app.logger.exception(
            "Erro durante a migração dos administradores."
        )
        raise

    app.run(
        host="0.0.0.0",
        port=5002,
        debug=False
    )
