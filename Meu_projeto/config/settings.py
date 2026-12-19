
import os
from pathlib import Path
from dotenv import load_dotenv

# Caminho principal do projeto
BASE_DIR = Path(__file__).resolve().parent.parent

# Carrega as variáveis do .env
load_dotenv(BASE_DIR / ".env")

# Segurança
SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise ValueError("SECRET_KEY não configurada no .env.")

# Uploads
UPLOAD_BASE_DIR = BASE_DIR / "static" / "uploads"
MAX_CONTENT_LENGTH = 3 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

# Imagem padrão do perfil
DEFAULT_AVATAR = "images/default_avatar.png"

# Credenciais do Firebase
FIREBASE_CREDENTIALS_PATH = os.getenv(
    "FIREBASE_CREDENTIALS_PATH"
)

FIREBASE_CREDENTIALS_JSON = os.getenv(
    "FIREBASE_CREDENTIALS_JSON"
)
