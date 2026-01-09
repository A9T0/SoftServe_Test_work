"""
Конфігурація для мультимодальної RAG-системи
"""
import os
from dotenv import load_dotenv

load_dotenv()

# API ключ для Gemini
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

# Налаштування моделей
TEXT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
IMAGE_EMBEDDING_MODEL = "openai/clip-vit-base-patch32"
LLM_MODEL = "gemini-pro"  # Використовується Gemini

# Налаштування бази даних
CHROMA_DB_PATH = "./chroma_db"
COLLECTION_NAME = "batch_news"

# Налаштування збору даних
BATCH_URL = "https://www.deeplearning.ai/the-batch/"
DATA_DIR = "./data"
IMAGES_DIR = "./data/images"
ARTICLES_DIR = "./data/articles"

# Налаштування RAG
TOP_K_RESULTS = 15  # Збільшено для більшої різноманітності результатів
MAX_CONTEXT_LENGTH = 4000

