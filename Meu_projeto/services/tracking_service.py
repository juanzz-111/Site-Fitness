
import uuid
from datetime import datetime

from config.firebase_config import db

from services.saude_service import (
    calcular_imc,
    classificar_imc,
    calcular_gordura
)


def registrar_medida(
    user_id,
    peso,
    altura,
    idade,
    sexo,
    periodicidade,
    url_foto,
    observacoes=""
):
    historico_id = str(uuid.uuid4())

    imc = calcular_imc(peso, altura)
    classificacao = classificar_imc(imc)

    percentual_gordura, classificacao_gordura = calcular_gordura(
        imc,
        idade,
        sexo
    )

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
        "data_registro": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    db.collection("historico_medidas").document(historico_id).set(dados)

    return dados


def listar_historico_usuario(user_id):

    documentos = (
        db.collection("historico_medidas")
        .where("user_id", "==", user_id)
        .stream()
    )

    historico = [
        documento.to_dict()
        for documento in documentos
    ]

    historico.sort(
        key=lambda registro: registro.get("data_registro", ""),
        reverse=True
    )

    return historico
