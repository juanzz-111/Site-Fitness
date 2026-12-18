
from functools import wraps

from flask import session, redirect, url_for
from services.auth_service import buscar_usuario_por_id


def buscar_usuario_logado():
    user_id = session.get("user_id")

    if not user_id:
        return None

    usuario = buscar_usuario_por_id(user_id)

    if usuario is None or not usuario.get("ativo", True):
        return None

    return usuario


def login_required(func):
    @wraps(func)
    def verificar_login(*args, **kwargs):
        usuario = buscar_usuario_logado()

        if usuario is None:
            session.clear()
            return redirect(url_for("auth.login"))

        session["email"] = usuario["email"]
        session["funcao"] = (
            "admin" if usuario.get("role") == "admin" else "comum"
        )

        return func(*args, **kwargs)

    return verificar_login


def admin_required(func):
    @wraps(func)
    def verificar_admin(*args, **kwargs):
        usuario = buscar_usuario_logado()

        if usuario is None:
            session.clear()
            return redirect(url_for("auth.login"))

        if usuario.get("role") != "admin":
            return (
                "Acesso negado: somente administradores podem acessar esta página.",
                403
            )

        session["email"] = usuario["email"]
        session["funcao"] = "admin"

        return func(*args, **kwargs)

    return verificar_admin
