
import json
import uuid
from pathlib import Path
from werkzeug.utils import secure_filename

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
