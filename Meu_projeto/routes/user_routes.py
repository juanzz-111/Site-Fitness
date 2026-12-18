
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    current_app
)
from datetime import datetime
from pathlib import Path
import uuid
import re

from werkzeug.utils import secure_filename

from config.settings import UPLOAD_BASE_DIR, DEFAULT_AVATAR
from services.auth_service import (
    buscar_usuario_por_email,
    atualizar_usuario,
    salvar_foto_perfil,
    remover_foto_antiga,
    alterar_senha_usuario,
    desativar_usuario,
    listar_usuarios
)
from services.tracking_service import (
    registrar_medida,
    listar_historico_usuario,
    criar_meta,
    listar_metas_usuario,
    buscar_meta_usuario,
    atualizar_meta,
    excluir_meta
)
from utils.decorators import login_required, buscar_usuario_logado


user_bp = Blueprint("user", __name__)


def validar_foto_medicao(foto):
    if not foto or not foto.filename:
        return False

    extensao = Path(foto.filename).suffix.lower()

    if extensao not in {".jpg", ".jpeg", ".png", ".webp"}:
        return False

    conteudo = foto.read()
    foto.seek(0)

    if not conteudo:
        return False

    if extensao in {".jpg", ".jpeg"}:
        return conteudo.startswith(b"\xff\xd8\xff")

    if extensao == ".png":
        return conteudo.startswith(b"\x89PNG\r\n\x1a\n")

    if extensao == ".webp":
        return (
            len(conteudo) >= 12
            and conteudo.startswith(b"RIFF")
            and conteudo[8:12] == b"WEBP"
        )

    return False


@user_bp.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():
    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("auth.login"))

    user_id = session.get("user_id")

    if (
        request.method == "POST"
        and request.form.get("acao") == "criar_meta"
    ):
        try:
            titulo = request.form.get("titulo", "").strip()
            valor_alvo = request.form.get("valor_alvo", "").strip()
            prazo = request.form.get("prazo", "").strip()

            if not titulo or not valor_alvo or not prazo:
                raise ValueError("Preencha todos os campos da meta.")

            if len(titulo) < 3 or len(titulo) > 100:
                raise ValueError(
                    "A descrição deve ter entre 3 e 100 caracteres."
                )

            if len(valor_alvo) > 100:
                raise ValueError(
                    "O valor desejado deve ter até 100 caracteres."
                )

            data_prazo = datetime.strptime(prazo, "%Y-%m-%d").date()

            if data_prazo < datetime.now().date():
                raise ValueError("O prazo não pode ser uma data passada.")

            criar_meta(
                user_id=user_id,
                titulo=titulo,
                valor_alvo=valor_alvo,
                prazo=prazo
            )

            return redirect(url_for("user.dashboard"))

        except ValueError as erro:
            mensagem_erro = str(erro)

        except Exception:
            current_app.logger.exception("Erro ao cadastrar meta.")
            mensagem_erro = "Não foi possível cadastrar a meta."

        return render_template(
            "dashboard.html",
            historico=listar_historico_usuario(user_id),
            metas=listar_metas_usuario(user_id),
            hoje=datetime.now().strftime("%Y-%m-%d"),
            erro=mensagem_erro
        )

    if request.method == "POST":
        try:
            peso = float(
                request.form.get("peso", "").replace(",", ".")
            )

            periodicidade = request.form.get(
                "periodicidade", ""
            ).strip()

            observacoes = request.form.get(
                "observacoes", ""
            ).strip()

            data_formulario = request.form.get("data", "").strip()
            foto = request.files.get("foto")

            if peso <= 0 or peso > 500:
                raise ValueError("Informe um peso válido.")

            periodicidades_validas = {
                "diario", "semanal", "quinzenal", "mensal"
            }

            if periodicidade not in periodicidades_validas:
                raise ValueError("Selecione uma periodicidade válida.")

            idade = usuario.get("idade")
            altura = usuario.get("altura")
            sexo = usuario.get("sexo")

            if idade is None or altura is None or sexo is None:
                raise ValueError(
                    "Complete seus dados de idade, altura e sexo no perfil."
                )

            idade = int(idade)
            altura = float(altura)

            if idade <= 0 or altura <= 0:
                raise ValueError("Os dados do perfil estão inválidos.")

            data_medicao = datetime.strptime(
                data_formulario, "%Y-%m-%d"
            )

            if data_medicao.date() > datetime.now().date():
                raise ValueError("A data não pode ser futura.")

            if not foto or not foto.filename:
                raise ValueError("Envie uma foto para registrar a medição.")

            if not validar_foto_medicao(foto):
                raise ValueError(
                    "Imagem inválida. Envie uma foto JPG, JPEG, PNG ou WEBP válida."
                )

            extensao = Path(foto.filename).suffix.lower().lstrip(".")
            historico_id = str(uuid.uuid4())

            pasta_usuario = (
                UPLOAD_BASE_DIR
                / "evolucao"
                / secure_filename(str(user_id))
            )

            pasta_usuario.mkdir(parents=True, exist_ok=True)

            nome_arquivo = f"{historico_id}.{extensao}"
            caminho_foto = pasta_usuario / nome_arquivo

            foto.save(caminho_foto)

            url_foto = (
                f"uploads/evolucao/"
                f"{secure_filename(str(user_id))}/"
                f"{nome_arquivo}"
            )

            registrar_medida(
                user_id=user_id,
                peso=peso,
                altura=altura,
                idade=idade,
                sexo=sexo,
                periodicidade=periodicidade,
                url_foto=url_foto,
                observacoes=observacoes,
                historico_id=historico_id,
                data_registro=data_medicao.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )

            return redirect(url_for("user.dashboard"))

        except ValueError as erro:
            mensagem_erro = str(erro)

        except Exception:
            current_app.logger.exception("Erro ao registrar medição.")
            mensagem_erro = (
                "Não foi possível salvar a medição. Tente novamente."
            )

        return render_template(
            "dashboard.html",
            historico=listar_historico_usuario(user_id),
            metas=listar_metas_usuario(user_id),
            hoje=datetime.now().strftime("%Y-%m-%d"),
            erro=mensagem_erro
        )

    return render_template(
        "dashboard.html",
        historico=listar_historico_usuario(user_id),
        metas=listar_metas_usuario(user_id),
        hoje=datetime.now().strftime("%Y-%m-%d")
    )


@user_bp.route("/metas/editar/<meta_id>", methods=["POST"])
@login_required
def editar_meta(meta_id):
    user_id = session.get("user_id")
    meta = buscar_meta_usuario(meta_id, user_id)

    if meta is None:
        return "Meta não encontrada ou acesso não permitido.", 404

    titulo = request.form.get("titulo", "").strip()
    valor_alvo = request.form.get("valor_alvo", "").strip()
    prazo = request.form.get("prazo", "").strip()

    if not titulo or not valor_alvo or not prazo:
        return "Preencha todos os campos da meta.", 400

    if len(titulo) < 3 or len(titulo) > 100:
        return "A descrição deve ter entre 3 e 100 caracteres.", 400

    if len(valor_alvo) > 100:
        return "O valor desejado deve ter até 100 caracteres.", 400

    try:
        data_prazo = datetime.strptime(prazo, "%Y-%m-%d").date()

        if data_prazo < datetime.now().date():
            return "O prazo não pode ser uma data passada.", 400

        atualizar_meta(
            meta_id,
            user_id,
            {
                "titulo": titulo,
                "valor_alvo": valor_alvo,
                "prazo": prazo
            }
        )

        return redirect(url_for("user.dashboard"))

    except ValueError:
        return "Data inválida.", 400

    except Exception:
        current_app.logger.exception("Erro ao editar meta.")
        return "Não foi possível editar a meta.", 500


@user_bp.route("/metas/concluir/<meta_id>", methods=["POST"])
@login_required
def concluir_meta(meta_id):
    user_id = session.get("user_id")

    try:
        sucesso = atualizar_meta(
            meta_id,
            user_id,
            {"concluida": True}
        )

        if not sucesso:
            return "Meta não encontrada ou acesso não permitido.", 404

        return redirect(url_for("user.dashboard"))

    except Exception:
        current_app.logger.exception("Erro ao concluir meta.")
        return "Não foi possível concluir a meta.", 500


@user_bp.route("/metas/excluir/<meta_id>", methods=["POST"])
@login_required
def excluir_meta_rota(meta_id):
    user_id = session.get("user_id")

    try:
        sucesso = excluir_meta(meta_id, user_id)

        if not sucesso:
            return "Meta não encontrada ou acesso não permitido.", 404

        return redirect(url_for("user.dashboard"))

    except Exception:
        current_app.logger.exception("Erro ao excluir a meta.")
        return "Não foi possível excluir a meta.", 500


@user_bp.route("/profile")
@login_required
def profile():
    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("auth.login"))

    return render_template(
        "profile.html",
        nome=usuario["nome"],
        email=usuario["email"],
        foto_perfil=usuario.get("foto_perfil", DEFAULT_AVATAR),
        idade=usuario.get("idade"),
        peso=usuario.get("peso"),
        altura=usuario.get("altura"),
        sexo=usuario.get("sexo")
    )


@user_bp.route("/editar_perfil", methods=["GET", "POST"])
@login_required
def editar_perfil():
    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")

        def retornar_erro(mensagem):
            return render_template(
                "editar_perfil.html",
                nome=nome,
                email=email,
                foto_perfil=usuario.get("foto_perfil", DEFAULT_AVATAR),
                erro=mensagem
            )

        if not nome or not email:
            return retornar_erro("Preencha os campos obrigatórios.")

        if len(nome) < 2 or len(nome) > 100:
            return retornar_erro(
                "O nome deve ter entre 2 e 100 caracteres."
            )

        if len(email) > 254 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):
            return retornar_erro("Digite um e-mail válido.")

        usuario_email = buscar_usuario_por_email(email)

        if usuario_email and usuario_email["user_id"] != usuario["user_id"]:
            return retornar_erro("Este e-mail já está cadastrado.")

        if senha:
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

        novo_caminho_foto, erro_foto = salvar_foto_perfil(
            request.files.get("foto_perfil")
        )

        if erro_foto:
            return retornar_erro(erro_foto)

        foto_antiga = usuario.get("foto_perfil", DEFAULT_AVATAR)

        dados_atualizados = {
            "nome": nome,
            "email": email
        }

        if novo_caminho_foto:
            dados_atualizados["foto_perfil"] = novo_caminho_foto

        try:
            atualizar_usuario(usuario["user_id"], dados_atualizados)

            if senha:
                alterar_senha_usuario(usuario["user_id"], senha)

        except Exception:
            current_app.logger.exception(
                "Erro ao atualizar perfil no Firestore."
            )

            if novo_caminho_foto:
                remover_foto_antiga(novo_caminho_foto)

            return retornar_erro(
                "Não foi possível atualizar o perfil. Tente novamente."
            )

        if novo_caminho_foto:
            remover_foto_antiga(foto_antiga)

        session["email"] = email

        return redirect(url_for("user.profile"))

    return render_template(
        "editar_perfil.html",
        nome=usuario["nome"],
        email=usuario["email"],
        foto_perfil=usuario.get("foto_perfil", DEFAULT_AVATAR)
    )


@user_bp.route("/excluir_conta", methods=["POST"])
@login_required
def excluir_propria_conta():
    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("auth.login"))

    if usuario.get("role") == "admin":
        administradores_ativos = [
            u for u in listar_usuarios()
            if u.get("role") == "admin"
            and u.get("ativo", True)
        ]

        if len(administradores_ativos) <= 1:
            return (
                "Não é possível desativar o último administrador ativo.",
                403
            )

    try:
        desativar_usuario(usuario["user_id"])

    except Exception:
        current_app.logger.exception(
            "Erro ao desativar conta no Firestore."
        )
        return "Não foi possível desativar sua conta.", 500

    session.clear()
    return redirect(url_for("public.inicio"))
