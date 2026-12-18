import json
import uuid
from pathlib import Path
from werkzeug.utils import secure_filename
from datetime import datetime
from config.firebase_config import db
from werkzeug.security import generate_password_hash, check_password_hash

# Caminhos do projeto
BASE_DIR = Path(__file__).resolve().parent.parent
BANCO = BASE_DIR / "data" / "database.json"
PASTA_UPLOADS = BASE_DIR / "static" / "uploads"

EXTENSOES = {"png", "jpg", "jpeg", "webp"}

# Carregar usuários
def carregar_usuarios():

    if not BANCO.exists():
        return []

    with open(BANCO, "r", encoding="utf-8") as arquivo:
        usuarios = json.load(arquivo)

    if not isinstance(usuarios, list):
        raise ValueError("O banco de dados deve conter uma lista.")

    for usuario in usuarios:
        usuario.setdefault("foto_perfil", "images/default_avatar.png")

    return usuarios

# Salvar usuários
def salvar_usuarios(usuarios):

    BANCO.parent.mkdir(parents=True, exist_ok=True)

    with open(BANCO, "w", encoding="utf-8") as arquivo:
        json.dump(usuarios, arquivo, indent=4, ensure_ascii=False)

# Verificar se o arquivo é uma imagem válida
def imagem_valida(arquivo, extensao):

    inicio = arquivo.read(12)
    arquivo.seek(0)

    if extensao == "png":
        return inicio.startswith(b"\x89PNG\r\n\x1a\n")

    if extensao in {"jpg", "jpeg"}:
        return inicio.startswith(b"\xff\xd8\xff")

    if extensao == "webp":
        return inicio[:4] == b"RIFF" and inicio[8:12] == b"WEBP"

    return False

# Salvar foto de perfil
def salvar_foto_perfil(arquivo):

    if not arquivo or not arquivo.filename:
        return None, None

    nome = secure_filename(arquivo.filename)

    if "." not in nome:
        return None, "Arquivo inválido."

    extensao = nome.rsplit(".", 1)[1].lower()

    if extensao not in EXTENSOES or not imagem_valida(arquivo, extensao):
        return None, "Selecione uma imagem válida."

    PASTA_UPLOADS.mkdir(parents=True, exist_ok=True)

    nome_final = f"{uuid.uuid4().hex}.{extensao}"
    arquivo.save(PASTA_UPLOADS / nome_final)

    return f"uploads/{nome_final}", None

# Remover foto antiga
def remover_foto_antiga(caminho_foto):

    if not caminho_foto or not caminho_foto.startswith("uploads/"):
        return

    caminho = (BASE_DIR / "static" / caminho_foto).resolve()

    try:
        caminho.relative_to(PASTA_UPLOADS.resolve())
    except ValueError:
        return

    if caminho.is_file():
        caminho.unlink()

# ==========================================
# FIRESTORE - COLEÇÃO USUARIOS
# ==========================================

def criar_usuario(nome, email, senha, idade, sexo, altura,
                  role="user", foto_perfil="images/default_avatar.png"):

    email = email.strip().lower()

    # Verificar se o e-mail já está cadastrado
    existente = db.collection("usuarios").where(
        "email", "==", email
    ).limit(1).stream()

    if next(existente, None):
        return None

    # Gerar identificador único
    user_id = str(uuid.uuid4())

    usuario = {
        "user_id": user_id,
        "nome": nome.strip(),
        "email": email,
        "senha_hash": generate_password_hash(
            senha,
            method="pbkdf2:sha256"
        ),
        "idade": idade,
        "sexo": sexo,
        "altura": altura,
        "role": role,
        "data_cadastro": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "ativo": True,
        "foto_perfil": foto_perfil
    }

    db.collection("usuarios").document(user_id).set(usuario)

    return usuario

def buscar_usuario_por_email(email):

    email = email.strip().lower()

    resultado = db.collection("usuarios").where(
        "email", "==", email
    ).limit(1).stream()

    documento = next(resultado, None)

    if documento is None:
        return None

    return documento.to_dict()

def buscar_usuario_por_id(user_id):

    documento = db.collection("usuarios").document(
        user_id
    ).get()

    if not documento.exists:
        return None

    return documento.to_dict()

def atualizar_usuario(user_id, dados):

    db.collection("usuarios").document(
        user_id
    ).update(dados)

def listar_usuarios():

    documentos = db.collection("usuarios").stream()

    return [
        documento.to_dict()
        for documento in documentos
    ]

# ==========================================
# AUTENTICAÇÃO E GERENCIAMENTO - FIRESTORE
# ==========================================

def autenticar_usuario(email, senha):

    usuario = buscar_usuario_por_email(email)

    if usuario is None:
        return None

    # Impedir acesso de contas desativadas
    if not usuario.get("ativo", True):
        return None

    # Conferir a senha com o hash armazenado
    if not check_password_hash(
        usuario.get("senha_hash", ""),
        senha
    ):
        return None

    return usuario

def email_existe(email):

    return buscar_usuario_por_email(email) is not None

def desativar_usuario(user_id):

    atualizar_usuario(user_id, {
        "ativo": False
    })

def reativar_usuario(user_id):

    atualizar_usuario(user_id, {
        "ativo": True
    })

def alterar_senha_usuario(user_id, nova_senha):

    senha_hash = generate_password_hash(
        nova_senha,
        method="pbkdf2:sha256"
    )

    atualizar_usuario(user_id, {
        "senha_hash": senha_hash
    })

# ==========================================
# MIGRAÇÃO DOS DOIS ADMINISTRADORES
# ==========================================

EMAILS_ADMIN = {
    "unicorniosrosasfofinhos@arcoiris.com.br",
    "larinhasuperaprfv123@gmail.com"
}

def migrar_administradores_json():

    emails_admin = {
        "unicorniosrosasfofinhos@arcoiris.com.br",
        "larinhasuperaprfv123@gmail.com"
    }

    usuarios_json = carregar_usuarios()

    usuarios_encontrados = {
        usuario.get("email", "").strip().lower(): usuario
        for usuario in usuarios_json
    }

    processados = 0

    for email in emails_admin:

        usuario_json = usuarios_encontrados.get(email)

        if usuario_json is None:
            raise ValueError(f"Conta não encontrada no JSON: {email}")

        consulta = db.collection("usuarios").where(
            "email", "==", email
        ).limit(1).stream()

        documento = next(consulta, None)

        if documento:

            # A conta já existe: preservar senha e demais dados.
            documento.reference.set({
                "user_id": documento.id,
                "role": "admin",
                "ativo": True
            }, merge=True)

            print(f"Administrador confirmado: {email}")

        else:

            senha_hash = usuario_json.get("senha_hash")

            if not senha_hash:
                raise ValueError(f"Senha hash ausente para {email}")

            user_id = str(uuid.uuid4())

            dados = {
                "user_id": user_id,
                "nome": usuario_json.get("nome", ""),
                "email": email,
                "senha_hash": senha_hash,
                "idade": usuario_json.get("idade"),
                "sexo": usuario_json.get("sexo"),
                "altura": usuario_json.get("altura"),
                "role": "admin",
                "data_cadastro": usuario_json.get(
                    "data_cadastro",
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ),
                "ativo": True,
                "foto_perfil": usuario_json.get(
                    "foto_perfil",
                    "images/default_avatar.png"
                )
            }

            db.collection("usuarios").document(user_id).set(dados)

            print(f"Administrador migrado: {email}")

        processados += 1

    if processados != 2:
        raise ValueError(
            f"Esperadas 2 contas administrativas, processadas: {processados}"
        )

    return processados
