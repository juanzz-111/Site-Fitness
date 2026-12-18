
import uuid
from datetime import datetime

from config.firebase_config import db

from services.saude_service import (
    calcular_imc,
    classificar_imc,
    calcular_gordura
)


# ==========================================
# GERENCIAMENTO DE MEDIÇÕES
# ==========================================

def registrar_medida(
    user_id,
    peso,
    altura,
    idade,
    sexo,
    periodicidade,
    url_foto,
    observacoes="",
    historico_id=None,
    data_registro=None
):
    if historico_id is None:
        historico_id = str(uuid.uuid4())

    imc = calcular_imc(peso, altura)
    classificacao = classificar_imc(imc)

    sexo_normalizado = (
        "masculino"
        if sexo in (1, "1", "masculino", "Masculino")
        else "feminino"
    )

    percentual_gordura, classificacao_gordura = calcular_gordura(
        imc, idade, sexo_normalizado
    )

    criado_em = datetime.now().isoformat(timespec="microseconds")

    dados = {
        "historico_id": historico_id,
        "user_id": user_id,
        "peso": peso,
        "altura": altura,
        "imc": imc,
        "classificacao_imc": classificacao,
        "percentual_gordura": percentual_gordura,
        "classificacao_gordura": classificacao_gordura,
        "periodicidade": periodicidade,
        "url_foto": url_foto,
        "observacoes": observacoes,
        "data_registro": data_registro or datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        ),
        "criado_em": criado_em
    }

    db.collection("historico_medidas").document(historico_id).set(dados)

    return dados


def listar_historico_usuario(user_id):
    documentos = (
        db.collection("historico_medidas")
        .where("user_id", "==", user_id)
        .stream()
    )

    historico = []

    for documento in documentos:
        registro = documento.to_dict()
        registro["historico_id"] = documento.id
        historico.append(registro)

    # Prioriza o momento em que a medição foi cadastrada.
    # Registros antigos sem criado_em usam data_registro.
    historico.sort(
        key=lambda registro: (
            registro.get("criado_em")
            or registro.get("data_registro")
            or ""
        ),
        reverse=True
    )

    return historico


# ==========================================
# GERENCIAMENTO DE METAS
# ==========================================

def criar_meta(user_id, titulo, valor_alvo, prazo):
    meta_id = str(uuid.uuid4())

    dados = {
        "meta_id": meta_id,
        "user_id": user_id,
        "titulo": titulo,
        "valor_alvo": valor_alvo,
        "prazo": prazo,
        "concluida": False,
        "data_criacao": datetime.now().isoformat()
    }

    db.collection("metas").document(meta_id).set(dados)

    return dados


def listar_metas_usuario(user_id):
    documentos = (
        db.collection("metas")
        .where("user_id", "==", user_id)
        .stream()
    )

    metas = []

    for documento in documentos:
        meta = documento.to_dict()
        meta["meta_id"] = documento.id
        metas.append(meta)

    metas.sort(
        key=lambda meta: meta.get("data_criacao", ""),
        reverse=True
    )

    return metas


def buscar_meta_usuario(meta_id, user_id):
    documento = (
        db.collection("metas")
        .document(meta_id)
        .get()
    )

    if not documento.exists:
        return None

    meta = documento.to_dict()

    if meta.get("user_id") != user_id:
        return None

    meta["meta_id"] = documento.id

    return meta


def atualizar_meta(meta_id, user_id, dados):
    meta = buscar_meta_usuario(meta_id, user_id)

    if meta is None:
        return False

    campos_permitidos = {
        "titulo",
        "valor_alvo",
        "prazo",
        "concluida"
    }

    atualizacao = {
        campo: valor
        for campo, valor in dados.items()
        if campo in campos_permitidos
    }

    if not atualizacao:
        return False

    (
        db.collection("metas")
        .document(meta_id)
        .update(atualizacao)
    )

    return True


def excluir_meta(meta_id, user_id):
    meta = buscar_meta_usuario(meta_id, user_id)

    if meta is None:
        return False

    (
        db.collection("metas")
        .document(meta_id)
        .delete()
    )

    return True
