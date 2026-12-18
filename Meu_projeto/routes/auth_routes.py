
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
    criar_usuario,
    autenticar_usuario,
    salvar_foto_perfil,
    remover_foto_antiga
)

auth_bp = Blueprint("auth", __name__)


def processar_cadastro(modo_admin=False):
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        confirmar_senha = request.form.get("confirmar_senha", "")

        idade_texto = request.form.get("idade", "")
        sexo_texto = request.form.get("sexo", "")
        altura_texto = request.form.get("altura", "")

        def retornar_erro(mensagem):
            return render_template(
                "register.html",
                erro=mensagem,
                nome=nome,
                email=email,
                idade=idade_texto,
                sexo=sexo_texto,
                altura=altura_texto,
                modo_admin=modo_admin
            )

        if not all([
            nome, email, senha, confirmar_senha,
            idade_texto, sexo_texto, altura_texto
        ]):
            return retornar_erro("Preencha todos os campos obrigatórios.")

        if len(nome) < 2 or len(nome) > 100:
            return retornar_erro("O nome deve ter entre 2 e 100 caracteres.")

        if len(email) > 254 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):
            return retornar_erro("Digite um e-mail válido.")

        if len(senha) < 8 or len(senha) > 64:
            return retornar_erro(
                "A senha deve ter entre 8 e 64 caracteres."
            )

        if (
            not any(c.isalpha() for c in senha)
            or not any(c.isdigit() for c in senha)
        ):
            return retornar_erro(
                "A senha deve conter pelo menos uma letra e um número."
            )

        if senha != confirmar_senha:
            return retornar_erro("As senhas não são iguais.")

        try:
            idade = int(idade_texto)
            sexo = int(sexo_texto)
            altura = float(altura_texto.replace(",", "."))
        except ValueError:
            return retornar_erro(
                "Confira os valores de idade, sexo e altura."
            )

        if not 1 <= idade <= 120:
            return retornar_erro("Idade inválida.")

        if sexo not in [0, 1]:
            return retornar_erro("Selecione um sexo válido.")

        if not 0.5 <= altura <= 2.5:
            return retornar_erro("Altura inválida.")

        role = "user"

        if modo_admin:
            funcao = request.form.get("funcao", "comum")

            if funcao not in ["comum", "admin"]:
                return retornar_erro("Função inválida.")

            if funcao == "admin":
                role = "admin"

        foto_perfil, erro_foto = salvar_foto_perfil(
            request.files.get("foto_perfil")
        )

        if erro_foto:
            return retornar_erro(erro_foto)

        try:
            novo_usuario = criar_usuario(
                nome=nome,
                email=email,
                senha=senha,
                idade=idade,
                sexo=sexo,
                altura=altura,
                role=role,
                foto_perfil=foto_perfil or DEFAULT_AVATAR
            )

            if novo_usuario is None:
                if foto_perfil:
                    remover_foto_antiga(foto_perfil)

                return retornar_erro("Este e-mail já está cadastrado.")

        except Exception:
            current_app.logger.exception(
                "Erro ao cadastrar usuário no Firestore."
            )

            if foto_perfil:
                remover_foto_antiga(foto_perfil)

            return retornar_erro(
                "Não foi possível concluir o cadastro. Tente novamente."
            )

        if modo_admin:
            return redirect(url_for("admin.admin_dashboard"))

        return render_template(
            "register.html",
            sucesso="Cadastro realizado com sucesso!"
        )

    return render_template("register.html", modo_admin=modo_admin)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    return processar_cadastro(modo_admin=False)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")

        if not email or not senha:
            return render_template(
                "login.html",
                erro="Preencha o e-mail e a senha.",
                email=email
            )

        usuario = autenticar_usuario(email, senha)

        if usuario is None:
            return render_template(
                "login.html",
                erro="E-mail ou senha incorretos.",
                email=email
            )

        session.clear()
        session["user_id"] = usuario["user_id"]
        session["email"] = usuario["email"]
        session["funcao"] = (
            "admin" if usuario.get("role") == "admin" else "comum"
        )

        return redirect(url_for("public.inicio"))

    return render_template("login.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
