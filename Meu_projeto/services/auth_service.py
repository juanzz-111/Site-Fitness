
import json
import os
import uuid
from werkzeug.utils import secure_filename

# Caminhos
BANCO = "data/database.json"
PASTA_UPLOADS = "static/uploads"

# Carregar usuários
def carregar_usuarios():

    if not os.path.exists(BANCO):
        return []

    with open(BANCO, "r", encoding="utf-8") as arquivo:
        return json.load(arquivo)

# Salvar usuários
def salvar_usuarios(usuarios):

    with open(BANCO, "w", encoding="utf-8") as arquivo:
        json.dump(usuarios, arquivo, indent=4, ensure_ascii=False)


# Salvar foto de perfil
def salvar_foto_perfil(arquivo):

    if not arquivo or not arquivo.filename:
        return None

    nome = secure_filename(arquivo.filename)
    extensao = nome.rsplit(".", 1)[-1].lower()

    if extensao not in ["png", "jpg", "jpeg", "webp"]:
        return None

    os.makedirs(PASTA_UPLOADS, exist_ok=True)

    nome_final = str(uuid.uuid4()) + "." + extensao

    arquivo.save(os.path.join(PASTA_UPLOADS, nome_final))

    return "uploads/" + nome_final

# Remover foto antiga
def remover_foto_antiga(caminho):

    if caminho and caminho.startswith("uploads/"):

        arquivo = os.path.join("static", caminho)

        if os.path.exists(arquivo):
            os.remove(arquivo)
