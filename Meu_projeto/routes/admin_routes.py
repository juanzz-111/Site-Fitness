
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    current_app
)
import re

from config.settings import DEFAULT_AVATAR
from services.auth_service import (
    buscar_usuario_por_id,
    buscar_usuario_por_email,
    listar_usuarios,
    atualizar_usuario,
    alterar_senha_usuario,
    salvar_foto_perfil,
    remover_foto_antiga,
    desativar_usuario,
    reativar_usuario
)
from utils.decorators import admin_required
from routes.auth_routes import processar_cadastro


admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin/novo", methods=["GET", "POST"])
@admin_required
def novo_usuario_admin():
    return processar_cadastro(modo_admin=True)


@admin_bp.route("/admin")
@admin_required
def admin_dashboard():
    usuarios = listar_usuarios()

    usuarios_visiveis = []

    for usuario in usuarios:
        usuarios_visiveis.append({
            "id": usuario["user_id"],
            "nome": usuario.get("nome", ""),
            "email": usuario.get("email", ""),
            "funcao": (
                "admin" if usuario.get("role") == "admin" else "comum"
            ),
            "data_cadastro": usuario.get("data_cadastro", ""),
            "foto_perfil": usuario.get("foto_perfil", DEFAULT_AVATAR),
            "excluido": not usuario.get("ativo", True)
        })

    total_usuarios = len(usuarios)

    total_admins = sum(
        1 for u in usuarios if u.get("role") == "admin"
    )

    total_comuns = sum(
        1 for u in usuarios if u.get("role") == "user"
    )

    return render_template(
        "admin_dashboard.html",
        usuarios=usuarios_visiveis,
        total_usuarios=total_usuarios,
        total_admins=total_admins,
        total_comuns=total_comuns
    )


@admin_bp.route(
    "/admin/redefinir_senha/<user_id>",
    methods=["POST"]
)
@admin_required
def redefinir_senha_usuario(user_id):
    usuario = buscar_usuario_por_id(user_id)

    if usuario is None or not usuario.get("ativo", True):
        return "Usuário não encontrado ou conta desativada.", 404

    nova_senha = request.form.get("nova_senha", "")
    confirmar_senha = request.form.get("confirmar_senha", "")

    if len(nova_senha) < 8 or len(nova_senha) > 64:
        return "A senha deve ter entre 8 e 64 caracteres.", 400

    if (
        not any(c.isalpha() for c in nova_senha)
        or not any(c.isdigit() for c in nova_senha)
    ):
        return (
            "A senha deve conter pelo menos uma letra e um número.",
            400
        )

    if nova_senha != confirmar_senha:
        return "As senhas não são iguais.", 400

    try:
        alterar_senha_usuario(user_id, nova_senha)

    except Exception:
        current_app.logger.exception(
            "Erro ao redefinir senha no Firestore."
        )
        return "Não foi possível redefinir a senha.", 500

    return redirect(url_for("admin.admin_dashboard"))


@admin_bp.route(
    "/admin/editar/<usuario_id>",
    methods=["GET", "POST"]
)
@admin_required
def editar_usuario(usuario_id):
    usuario = buscar_usuario_por_id(usuario_id)

    if usuario is None:
        return "Usuário não encontrado.", 404

    usuario_template = {
        **usuario,
        "id": usuario["user_id"],
        "funcao": (
            "admin" if usuario.get("role") == "admin" else "comum"
        ),
        "excluido": not usuario.get("ativo", True)
    }

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        funcao = request.form.get("funcao", "")

        def retornar_erro(mensagem, status=200):
            usuario_template.update({
                "nome": nome,
                "email": email,
                "funcao": funcao
            })

            return render_template(
                "editar_perfil.html",
                usuario=usuario_template,
                modo_admin=True,
                erro=mensagem
            ), status

        if not nome or not email or funcao not in ["comum", "admin"]:
            return retornar_erro(
                "Preencha os campos corretamente."
            )

        if len(nome) < 2 or len(nome) > 100:
            return retornar_erro(
                "O nome deve ter entre 2 e 100 caracteres."
            )

        if len(email) > 254 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):
            return retornar_erro("Digite um e-mail válido.")

        usuario_email = buscar_usuario_por_email(email)

        if usuario_email and usuario_email["user_id"] != usuario_id:
            return retornar_erro(
                "Este e-mail já está cadastrado."
            )

        # Impedir que o último administrador seja rebaixado.
        if (
            usuario.get("role") == "admin"
            and funcao == "comum"
            and usuario.get("ativo", True)
        ):
            outros_admins = [
                u for u in listar_usuarios()
                if u.get("role") == "admin"
                and u.get("ativo", True)
                and u.get("user_id") != usuario_id
            ]

            if not outros_admins:
                return retornar_erro(
                    "Não é possível rebaixar o último administrador ativo.",
                    403
                )

        novo_caminho_foto, erro_foto = salvar_foto_perfil(
            request.files.get("foto_perfil")
        )

        if erro_foto:
            return retornar_erro(erro_foto)

        foto_antiga = usuario.get("foto_perfil", DEFAULT_AVATAR)

        dados_atualizados = {
            "nome": nome,
            "email": email,
            "role": "admin" if funcao == "admin" else "user"
        }

        if novo_caminho_foto:
            dados_atualizados["foto_perfil"] = novo_caminho_foto

        try:
            atualizar_usuario(usuario_id, dados_atualizados)

        except Exception:
            current_app.logger.exception(
                "Erro ao editar usuário no Firestore."
            )

            if novo_caminho_foto:
                remover_foto_antiga(novo_caminho_foto)

            return retornar_erro(
                "Não foi possível atualizar o usuário."
            )

        if novo_caminho_foto:
            remover_foto_antiga(foto_antiga)

        if usuario_id == session.get("user_id"):
            session["email"] = email
            session["funcao"] = funcao

            if funcao != "admin":
                return redirect(url_for("user.profile"))

        return redirect(url_for("admin.admin_dashboard"))

    return render_template(
        "editar_perfil.html",
        usuario=usuario_template,
        modo_admin=True
    )


@admin_bp.route(
    "/admin/alternar-status/<usuario_id>",
    methods=["POST"]
)
@admin_required
def alternar_status_usuario(usuario_id):
    usuario = buscar_usuario_por_id(usuario_id)

    if usuario is None:
        return "Usuário não encontrado.", 404

    ativo = usuario.get("ativo", True)

    # Impedir que o administrador desative a própria conta.
    if usuario_id == session.get("user_id") and ativo:
        return "Você não pode desativar sua própria conta.", 403

    # Impedir desativação do último administrador ativo.
    if usuario.get("role") == "admin" and ativo:
        outros_admins = [
            u for u in listar_usuarios()
            if u.get("role") == "admin"
            and u.get("ativo", True)
            and u.get("user_id") != usuario_id
        ]

        if not outros_admins:
            return (
                "Não é possível desativar o último administrador ativo.",
                403
            )

    try:
        if ativo:
            desativar_usuario(usuario_id)
        else:
            reativar_usuario(usuario_id)

    except Exception:
        current_app.logger.exception(
            "Erro ao alterar status do usuário no Firestore."
        )
        return "Não foi possível alterar o status do usuário.", 500

    return redirect(url_for("admin.admin_dashboard"))
