from flask import (
    Flask, render_template, request, redirect, url_for, session
)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect
from functools import wraps
from pathlib import Path
from datetime import datetime
from werkzeug.utils import secure_filename
import os
import uuid
import math
import re

from services.auth_service import (
    salvar_foto_perfil,
    remover_foto_antiga,
    criar_usuario,
    buscar_usuario_por_email,
    buscar_usuario_por_id,
    autenticar_usuario,
    listar_usuarios,
    atualizar_usuario,
    desativar_usuario,
    reativar_usuario,
    alterar_senha_usuario,
    migrar_administradores_json
)
from services.saude_service import (
    calcular_imc as calcular_valor_imc,
    classificar_imc,
    calcular_peso_referencia,
    calcular_gordura,
    calcular_posicao,
    gerar_recomendacoes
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

# ==========================================
# CONFIGURAÇÕES INICIAIS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise ValueError("SECRET_KEY não configurada no arquivo .env.")

app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024  # 3 MB
csrf = CSRFProtect(app)

DATABASE_PATH = BASE_DIR / "data" / "database.json"
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
DEFAULT_AVATAR = "images/default_avatar.png"
EXTENSOES_PERMITIDAS = {"png", "jpg", "jpeg", "webp"}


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

    # JPEG
    if extensao in {".jpg", ".jpeg"}:
        return conteudo.startswith(b"\xff\xd8\xff")

    # PNG
    if extensao == ".png":
        return conteudo.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

    # WEBP
    if extensao == ".webp":
        return (
            len(conteudo) >= 12
            and conteudo.startswith(b"RIFF")
            and conteudo[8:12] == b"WEBP"
        )

    return False

# ==========================================
# BANCO DE DADOS
# ==========================================

@app.errorhandler(413)
def arquivo_muito_grande(_erro):
    return "A imagem deve ter no máximo 3 MB.", 413

# ==========================================
# BUSCA DO USUÁRIO E PROTEÇÃO DE ROTAS
# ==========================================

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
            return redirect(url_for("login"))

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
            return redirect(url_for("login"))

        if usuario.get("role") != "admin":
            return "Acesso negado: somente administradores podem acessar esta página.", 403

        session["email"] = usuario["email"]
        session["funcao"] = "admin"

        return func(*args, **kwargs)

    return verificar_admin

# ==========================================
# INICIALIZAÇÃO DO ADMINISTRADOR
# ==========================================

def inicializar_administrador():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    if not DATABASE_PATH.exists():
        salvar_usuarios([])

    usuarios = carregar_usuarios()

    admin_nome = os.getenv("ADMIN_NAME", "Administrador")
    admin_email = os.getenv("ADMIN_EMAIL")
    admin_senha = os.getenv("ADMIN_PASSWORD")

    if not admin_email or not admin_senha:
        raise ValueError(
            "Configure ADMIN_EMAIL e ADMIN_PASSWORD no arquivo .env."
        )

    admin_email = admin_email.strip().lower()

    # Procurar administrador pelo e-mail configurado
    usuario_existente = next(
        (
            usuario for usuario in usuarios
            if usuario.get("email", "").strip().lower() == admin_email
        ),
        None
    )

    # Se já existir, atualizar seus dados
    if usuario_existente is not None:

        if usuario_existente.get("funcao") != "admin":
            raise ValueError(
                "O e-mail do administrador já pertence a outro usuário."
            )

        usuario_existente["nome"] = admin_nome
        usuario_existente["senha_hash"] = generate_password_hash(
            admin_senha,
            method="pbkdf2:sha256"
        )
        usuario_existente["excluido"] = False
        usuario_existente.setdefault("foto_perfil", DEFAULT_AVATAR)

        salvar_usuarios(usuarios)

        print("Administrador atualizado com sucesso!")
        return

    # Criar administrador caso não exista
    novo_admin = {
        "id": str(uuid.uuid4()),
        "nome": admin_nome,
        "email": admin_email,
        "senha_hash": generate_password_hash(
            admin_senha,
            method="pbkdf2:sha256"
        ),
        "foto_perfil": DEFAULT_AVATAR,
        "data_cadastro": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "funcao": "admin",
        "excluido": False
    }

    usuarios.append(novo_admin)
    salvar_usuarios(usuarios)

    print("Administrador inicial criado com sucesso!")

# ==========================================
# PÁGINA INICIAL E SOBRE
# ==========================================

@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/about")
def about():
    return render_template("sobre.html")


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

        # CAMPOS OBRIGATÓRIOS
        if not all([
            nome, email, senha, confirmar_senha,
            idade_texto, sexo_texto, altura_texto
        ]):
            return retornar_erro(
                "Preencha todos os campos obrigatórios."
            )

        # VALIDAR NOME
        if len(nome) < 2 or len(nome) > 100:
            return retornar_erro(
                "O nome deve ter entre 2 e 100 caracteres."
            )

        # VALIDAR E-MAIL
        if len(email) > 254 or not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", email
        ):
            return retornar_erro("Digite um e-mail válido.")

        # VALIDAR SENHA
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

        # CONVERTER E VALIDAR DADOS BIOMÉTRICOS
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

        # DEFINIR FUNÇÃO
        role = "user"

        if modo_admin:
            funcao = request.form.get("funcao", "comum")

            if funcao not in ["comum", "admin"]:
                return retornar_erro("Função inválida.")

            if funcao == "admin":
                role = "admin"

        # SALVAR FOTO
        foto_perfil, erro_foto = salvar_foto_perfil(
            request.files.get("foto_perfil")
        )

        if erro_foto:
            return retornar_erro(erro_foto)

        # CADASTRAR NO FIRESTORE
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

                return retornar_erro(
                    "Este e-mail já está cadastrado."
                )

        except Exception:
            app.logger.exception(
                "Erro ao cadastrar usuário no Firestore."
            )

            if foto_perfil:
                remover_foto_antiga(foto_perfil)

            return retornar_erro(
                "Não foi possível concluir o cadastro. Tente novamente."
            )

        # FINALIZAR CADASTRO
        if modo_admin:
            return redirect(url_for("admin_dashboard"))

        return render_template(
            "register.html",
            sucesso="Cadastro realizado com sucesso!"
        )

    return render_template(
        "register.html",
        modo_admin=modo_admin
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    return processar_cadastro(modo_admin=False)


@app.route("/admin/novo", methods=["GET", "POST"])
@admin_required
def novo_usuario_admin():
    return processar_cadastro(modo_admin=True)



# ==========================================
# DASHBOARD
# ==========================================

@app.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():

    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("login"))

    user_id = session.get("user_id")

    # ==========================================
    # CADASTRAR META
    # ==========================================

    if (
        request.method == "POST"
        and request.form.get("acao") == "criar_meta"
    ):

        try:
            titulo = request.form.get("titulo", "").strip()
            valor_alvo = request.form.get("valor_alvo", "").strip()
            prazo = request.form.get("prazo", "").strip()

            if not titulo or not valor_alvo or not prazo:
                raise ValueError(
                    "Preencha todos os campos da meta."
                )

            if len(titulo) < 3 or len(titulo) > 100:
                raise ValueError(
                    "A descrição deve ter entre 3 e 100 caracteres."
                )

            if len(valor_alvo) > 100:
                raise ValueError(
                    "O valor desejado deve ter até 100 caracteres."
                )

            data_prazo = datetime.strptime(
                prazo,
                "%Y-%m-%d"
            ).date()

            if data_prazo < datetime.now().date():
                raise ValueError(
                    "O prazo não pode ser uma data passada."
                )

            criar_meta(
                user_id=user_id,
                titulo=titulo,
                valor_alvo=valor_alvo,
                prazo=prazo
            )

            return redirect(url_for("dashboard"))

        except ValueError as erro:

            historico = listar_historico_usuario(user_id)
            metas = listar_metas_usuario(user_id)

            return render_template(
                "dashboard.html",
                historico=historico,
                metas=metas,
                hoje=datetime.now().strftime("%Y-%m-%d"),
                erro=str(erro)
            )

        except Exception:

            app.logger.exception(
                "Erro ao cadastrar meta."
            )

            historico = listar_historico_usuario(user_id)
            metas = listar_metas_usuario(user_id)

            return render_template(
                "dashboard.html",
                historico=historico,
                metas=metas,
                hoje=datetime.now().strftime("%Y-%m-%d"),
                erro="Não foi possível cadastrar a meta."
            )

    # ==========================================
    # REGISTRAR MEDIÇÃO
    # ==========================================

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

            data_formulario = request.form.get(
                "data", ""
            ).strip()

            foto = request.files.get("foto")

            if peso <= 0 or peso > 500:
                raise ValueError("Informe um peso válido.")

            periodicidades_validas = {
                "diario",
                "semanal",
                "quinzenal",
                "mensal"
            }

            if periodicidade not in periodicidades_validas:
                raise ValueError(
                    "Selecione uma periodicidade válida."
                )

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
                raise ValueError(
                    "Os dados do perfil estão inválidos."
                )

            data_medicao = datetime.strptime(
                data_formulario,
                "%Y-%m-%d"
            )

            if data_medicao.date() > datetime.now().date():
                raise ValueError(
                    "A data não pode ser futura."
                )

            if not foto or not foto.filename:
                raise ValueError(
                    "Envie uma foto para registrar a medição."
                )

            if not validar_foto_medicao(foto):
                raise ValueError(
                    "Imagem inválida. Envie uma foto JPG, JPEG, PNG ou WEBP válida."
                )

            extensao = Path(
                foto.filename
            ).suffix.lower().lstrip(".")

            historico_id = str(uuid.uuid4())

            pasta_usuario = (
                UPLOAD_FOLDER
                / "evolucao"
                / secure_filename(str(user_id))
            )

            pasta_usuario.mkdir(
                parents=True,
                exist_ok=True
            )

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

            return redirect(url_for("dashboard"))

        except ValueError as erro:

            mensagem_erro = str(erro)

        except Exception:

            app.logger.exception(
                "Erro ao registrar medição."
            )

            mensagem_erro = (
                "Não foi possível salvar a medição. Tente novamente."
            )

        historico = listar_historico_usuario(user_id)
        metas = listar_metas_usuario(user_id)

        return render_template(
            "dashboard.html",
            historico=historico,
            metas=metas,
            hoje=datetime.now().strftime("%Y-%m-%d"),
            erro=mensagem_erro
        )

    # ==========================================
    # CARREGAR DADOS DO DASHBOARD
    # ==========================================

    historico = listar_historico_usuario(user_id)
    metas = listar_metas_usuario(user_id)

    return render_template(
        "dashboard.html",
        historico=historico,
        metas=metas,
        hoje=datetime.now().strftime("%Y-%m-%d")
    )


# ==========================================
# EDITAR META
# ==========================================

@app.route("/metas/editar/<meta_id>", methods=["POST"])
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
        data_prazo = datetime.strptime(
            prazo,
            "%Y-%m-%d"
        ).date()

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

        return redirect(url_for("dashboard"))

    except ValueError:
        return "Data inválida.", 400

    except Exception:
        app.logger.exception("Erro ao editar meta.")
        return "Não foi possível editar a meta.", 500


# ==========================================
# CONCLUIR META
# ==========================================

@app.route("/metas/concluir/<meta_id>", methods=["POST"])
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

        return redirect(url_for("dashboard"))

    except Exception:
        app.logger.exception("Erro ao concluir meta.")
        return "Não foi possível concluir a meta.", 500


# ==========================================
# EXCLUIR META
# ==========================================

@app.route("/metas/excluir/<meta_id>", methods=["POST"])
@login_required
def excluir_meta_rota(meta_id):

    user_id = session.get("user_id")

    try:
        sucesso = excluir_meta(
            meta_id,
            user_id
        )

        if not sucesso:
            return "Meta não encontrada ou acesso não permitido.", 404

        return redirect(url_for("dashboard"))

    except Exception:
        app.logger.exception("Erro ao excluir meta.")
        return "Não foi possível excluir a meta.", 500


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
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

        return redirect(url_for("inicio"))

    return render_template("login.html")

# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


# ==========================================
# PERFIL
# ==========================================

@app.route("/profile")
@login_required
def profile():
    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("login"))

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


# ==========================================
# EDIÇÃO DO PRÓPRIO PERFIL
# ==========================================

@app.route("/editar_perfil", methods=["GET", "POST"])
@login_required
def editar_perfil():

    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("login"))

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

        # Verificar se o e-mail pertence a outro usuário
        usuario_email = buscar_usuario_por_email(email)

        if usuario_email and usuario_email["user_id"] != usuario["user_id"]:
            return retornar_erro("Este e-mail já está cadastrado.")

        # Validar nova senha, caso tenha sido informada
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

        # Salvar nova foto, se enviada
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
            app.logger.exception(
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

        return redirect(url_for("profile"))

    return render_template(
        "editar_perfil.html",
        nome=usuario["nome"],
        email=usuario["email"],
        foto_perfil=usuario.get("foto_perfil", DEFAULT_AVATAR)
    )


# ==========================================
# DESATIVAR A PRÓPRIA CONTA
# ==========================================

@app.route("/excluir_conta", methods=["POST"])
@login_required
def excluir_propria_conta():

    usuario = buscar_usuario_logado()

    if usuario is None:
        session.clear()
        return redirect(url_for("login"))

    # Impede a desativação do último administrador ativo.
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
        app.logger.exception(
            "Erro ao desativar conta no Firestore."
        )
        return "Não foi possível desativar sua conta.", 500

    # Encerra a sessão após a desativação.
    session.clear()

    return redirect(url_for("inicio"))


# ==========================================
# PAINEL ADMINISTRATIVO
# ==========================================

@app.route("/admin")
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

# ==========================================
# REDEFINIR SENHA DE USUÁRIO
# ==========================================

@app.route("/admin/redefinir_senha/<user_id>", methods=["POST"])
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
        app.logger.exception(
            "Erro ao redefinir senha no Firestore."
        )
        return "Não foi possível redefinir a senha.", 500

    return redirect(url_for("admin_dashboard"))

# ==========================================
# EDIÇÃO DE USUÁRIO PELO ADMINISTRADOR
# ==========================================

@app.route("/admin/editar/<usuario_id>", methods=["GET", "POST"])
@admin_required
def editar_usuario(usuario_id):

    usuario = buscar_usuario_por_id(usuario_id)

    if usuario is None:
        return "Usuário não encontrado.", 404

    # Adaptar os campos para o HTML existente
    usuario_template = {
        **usuario,
        "id": usuario["user_id"],
        "funcao": "admin" if usuario.get("role") == "admin" else "comum",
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

        # Impedir que o último administrador seja rebaixado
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
            app.logger.exception(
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
                return redirect(url_for("profile"))

        return redirect(url_for("admin_dashboard"))

    return render_template(
        "editar_perfil.html",
        usuario=usuario_template,
        modo_admin=True
    )


# ==========================================
# DESATIVAR / REATIVAR USUÁRIO
# ==========================================

@app.route("/admin/alternar-status/<usuario_id>", methods=["POST"])
@admin_required
def alternar_status_usuario(usuario_id):

    usuario = buscar_usuario_por_id(usuario_id)

    if usuario is None:
        return "Usuário não encontrado.", 404

    ativo = usuario.get("ativo", True)

    # Impedir que o administrador desative a própria conta
    if usuario_id == session.get("user_id") and ativo:
        return "Você não pode desativar sua própria conta.", 403

    # Impedir desativação do último administrador ativo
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
        app.logger.exception(
            "Erro ao alterar status do usuário no Firestore."
        )
        return "Não foi possível alterar o status do usuário.", 500

    return redirect(url_for("admin_dashboard"))


# ==========================================
# RECEBER FORMULÁRIO DO IMC
# ==========================================

@app.route("/calcular-imc", methods=["POST"])
def calcular_imc():

    try:
        peso = float(request.form.get("peso", "").replace(",", "."))
        altura = float(request.form.get("altura", "").replace(",", "."))
        idade = int(request.form.get("idade", ""))
        sexo = request.form.get("sexo", "")

    except (TypeError, ValueError):
        return "Informe valores numéricos válidos para calcular o IMC.", 400

    if not all(math.isfinite(valor) for valor in [peso, altura]):
        return "Os valores informados são inválidos.", 400

    if peso <= 0 or peso > 500:
        return "Informe um peso válido.", 400

    if altura <= 0 or altura > 3:
        return "Informe uma altura válida.", 400

    if idade < 1 or idade > 120:
        return "Informe uma idade válida.", 400

    if sexo not in ["masculino", "feminino"]:
        return "Selecione uma opção válida para sexo.", 400

    return redirect(
        url_for(
            "imc",
            peso=peso,
            altura=altura,
            sexo=sexo,
            idade=idade
        )
    )


# ==========================================
# RESULTADO DO IMC
# ==========================================

@app.route("/imc")
@app.route("/imc/<float:peso>/<float:altura>")
def imc(peso=None, altura=None):

    if peso is None:
        peso = request.args.get("peso", type=float)
        altura = request.args.get("altura", type=float)

    if peso is None or altura is None:
        return render_template("imc.html")

    sexo = request.args.get("sexo", "")
    idade = request.args.get("idade", default=0, type=int)

    if (
        not math.isfinite(peso)
        or not math.isfinite(altura)
        or peso <= 0
        or altura <= 0
        or idade < 1
        or idade > 120
    ):
        return "Dados inválidos para o cálculo do IMC.", 400

    if sexo not in ["", "masculino", "feminino"]:
        return "Sexo informado inválido.", 400

    # Utilizar as funções do saude_service.py
    valor_imc = calcular_valor_imc(peso, altura)

    classificacao = classificar_imc(valor_imc)

    peso_ideal = calcular_peso_referencia(altura)

    percentual_gordura, classificacao_gordura = calcular_gordura(
        valor_imc, idade, sexo
    )

    posicao = calcular_posicao(valor_imc)

    recomendacoes = gerar_recomendacoes(classificacao_gordura)

    return render_template(
        "imc.html",
        peso=peso,
        altura=altura,
        sexo=sexo,
        idade=idade,
        imc=valor_imc,
        classificacao=classificacao,
        peso_ideal=peso_ideal,
        percentual_gordura=percentual_gordura,
        classificacao_gordura=classificacao_gordura,
        recomendacoes=recomendacoes,
        posicao=posicao
    )

# ==========================================
# EXECUTAR SERVIDOR
# ==========================================

if __name__ == "__main__":

    try:
        total = migrar_administradores_json()
        print(f"Migração concluída: {total} administradores.")

    except Exception:
        app.logger.exception("Erro durante a migração dos administradores.")
        raise

    app.run( host="0.0.0.0", port=5002, debug=False )
