import os
from pathlib import Path
from dotenv import load_dotenv

# Chemin principal du projet
BASE_DIR = Path(__file__).resolve().parent.parent

# Chargement des variables d'environnement
load_dotenv(BASE_DIR / ".env")

# Dossiers du projet
DATA_DIR = BASE_DIR / "data"
PDF_DIR = DATA_DIR / "pdfs"
IMAGE_DIR = DATA_DIR / "images"
TABLE_DIR = DATA_DIR / "tables"
MAINTENANCE_DIR = DATA_DIR / "maintenance"

# Creation des dossiers si necessaire
for folder in [PDF_DIR, IMAGE_DIR, TABLE_DIR, MAINTENANCE_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# Configuration PostgreSQL
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5433"))
POSTGRES_DB = os.getenv("POSTGRES_DB", "maintidoc")
POSTGRES_USER = os.getenv("POSTGRES_USER", "maintidoc")
POSTGRES_PASSWORD = os.environ["POSTGRES_PASSWORD"]

# Configuration Ollama
OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL", "http://localhost:11434"
)
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

# Modeles d'intelligence artificielle
TEXT_EMBEDDING_MODEL = os.getenv(
    "TEXT_EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

CLIP_MODEL = os.getenv(
    "CLIP_MODEL", "openai/clip-vit-base-patch32"
)

BLIP_MODEL = os.getenv(
    "BLIP_MODEL", "Salesforce/blip-image-captioning-base"
)

DEVICE = os.getenv("DEVICE", "cpu")

# Parametres du RAG
CHUNK_SIZE = 100
CHUNK_OVERLAP = 20
TOP_K = 5

# Dimensions des embeddings
TEXT_EMBEDDING_DIM = 384
IMAGE_EMBEDDING_DIM = 512
