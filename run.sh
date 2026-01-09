#!/bin/bash

# Мультимодальна RAG-система для The Batch
# Скрипт для Linux/Mac

set -e

echo ""
echo "========================================"
echo "  Мультимодальна RAG-система для The Batch"
echo "========================================"
echo ""

# Перевірка Python
if ! command -v python3 &> /dev/null; then
    echo "[ПОМИЛКА] Python3 не знайдено!"
    echo "Будь ласка, встановіть Python 3.8+"
    exit 1
fi

echo "[✓] Python знайдено"
python3 --version

# Перевірка pip
if ! python3 -m pip --version &> /dev/null; then
    echo "[ПОМИЛКА] pip не знайдено!"
    exit 1
fi

echo "[✓] pip знайдено"
echo ""

# Встановлення залежностей
echo "[1/5] Перевірка залежностей..."
if [ ! -f "requirements.txt" ]; then
    echo "[ПОМИЛКА] Файл requirements.txt не знайдено!"
    exit 1
fi

echo "[2/5] Встановлення залежностей..."
python3 -m pip install --upgrade pip --quiet
python3 -m pip install -r requirements.txt

if [ $? -ne 0 ]; then
    echo "[ПОМИЛКА] Не вдалося встановити залежності!"
    exit 1
fi

echo "[✓] Залежності встановлено"
echo ""

# Перевірка Gemini API ключа
echo "[3/5] Перевірка Gemini API ключа..."
if [ -f ".env" ]; then
    if grep -q "GOOGLE_API_KEY" .env; then
        echo "[✓] Gemini API ключ знайдено"
    else
        echo "[⚠️] Gemini API ключ не знайдено в .env"
        echo "[ІНФО] Додайте GOOGLE_API_KEY=ваш_ключ в файл .env"
    fi
else
    echo "[⚠️] Файл .env не знайдено"
    echo "[ІНФО] Створіть файл .env та додайте: GOOGLE_API_KEY=ваш_ключ"
fi
echo ""

# Перевірка даних
echo "[4/5] Перевірка даних..."
if [ ! -d "data/articles" ]; then
    echo "[ІНФО] Дані не знайдено. Запускаємо збір даних..."
    echo ""
    python3 data_collector.py
else
    ARTICLE_COUNT=$(find data/articles -name "*.json" 2>/dev/null | wc -l)
    if [ "$ARTICLE_COUNT" -lt 1 ]; then
        echo "[ІНФО] Знайдено менше 1 статті. Запускаємо збір даних..."
        python3 data_collector.py
    else
        echo "[✓] Знайдено $ARTICLE_COUNT статей"
    fi
fi
echo ""

# Ініціалізація векторної бази
echo "[5/5] Перевірка векторної бази даних..."
if [ ! -d "chroma_db" ]; then
    echo "[ІНФО] Векторна база даних не знайдена. Створюємо..."
    python3 -c "from rag_system import MultimodalRAGSystem; rag = MultimodalRAGSystem(); rag.initialize()"
    if [ $? -ne 0 ]; then
        echo "[ПОМИЛКА] Не вдалося створити векторну базу даних!"
        exit 1
    fi
    echo "[✓] Векторна база даних створена"
else
    echo "[✓] Векторна база даних знайдена"
    echo "[ІНФО] Перевіряємо, чи є дані в базі..."
    python3 -c "from vector_store import MultimodalVectorStore; vs = MultimodalVectorStore(); ids = vs.collection.get()['ids']; exit(0 if len(ids) > 0 else 1)" >/dev/null 2>&1
    if [ $? -ne 0 ]; then
        echo "[ІНФО] Векторна база даних порожня. Ініціалізуємо..."
        python3 -c "from rag_system import MultimodalRAGSystem; rag = MultimodalRAGSystem(); rag.initialize()"
        if [ $? -ne 0 ]; then
            echo "[ПОМИЛКА] Не вдалося ініціалізувати векторну базу даних!"
            exit 1
        fi
        echo "[✓] Векторна база даних ініціалізована"
    else
        echo "[✓] Векторна база даних містить дані"
    fi
fi
echo ""

# Запуск Streamlit
echo "========================================"
echo "  Запуск інтерфейсу..."
echo "========================================"
echo ""
echo "Відкривається браузер з інтерфейсом системи."
echo "Для зупинки натисніть Ctrl+C"
echo ""

python3 -m streamlit run app.py

