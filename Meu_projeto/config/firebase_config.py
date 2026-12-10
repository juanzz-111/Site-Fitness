
import json
import firebase_admin
from pathlib import Path

from firebase_admin import credentials, firestore
from config.settings import (
    BASE_DIR,
    FIREBASE_CREDENTIALS_PATH,
    FIREBASE_CREDENTIALS_JSON
)


def inicializar_firebase():

    # Evita inicializar o Firebase mais de uma vez.
    if firebase_admin._apps:
        return firestore.client()

    # Opção 1: credenciais em variável de ambiente.
    if FIREBASE_CREDENTIALS_JSON:
        dados_credenciais = json.loads(
            FIREBASE_CREDENTIALS_JSON
        )

        credencial = credentials.Certificate(
            dados_credenciais
        )

    # Opção 2: arquivo JSON local.
    elif FIREBASE_CREDENTIALS_PATH:
        caminho = Path(FIREBASE_CREDENTIALS_PATH)

        if not caminho.is_absolute():
            caminho = BASE_DIR / caminho

        if not caminho.exists():
            raise FileNotFoundError(
                "Arquivo de credenciais do Firebase não encontrado."
            )

        credencial = credentials.Certificate(str(caminho))

    else:
        raise ValueError(
            "Configure FIREBASE_CREDENTIALS_PATH ou "
            "FIREBASE_CREDENTIALS_JSON no .env."
        )

    firebase_admin.initialize_app(credencial)

    return firestore.client()


# Conexão com o Firestore
db = inicializar_firebase()
