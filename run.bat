@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
title Мультимодальна RAG-система для The Batch

echo.
echo ========================================
echo   Мультимодальна RAG-система для The Batch
echo ========================================
echo.

:: Перевірка Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ПОМИЛКА] Python не знайдено!
    echo Будь ласка, встановіть Python 3.8+ з https://www.python.org/
    pause
    exit /b 1
)

echo [✓] Python знайдено
python --version

:: Перевірка pip
python -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [ПОМИЛКА] pip не знайдено!
    pause
    exit /b 1
)

echo [✓] pip знайдено
echo.

:: Перевірка та встановлення залежностей
echo [1/5] Перевірка залежностей...
if not exist "requirements.txt" (
    echo [ПОМИЛКА] Файл requirements.txt не знайдено!
    pause
    exit /b 1
)

echo [2/5] Встановлення залежностей...
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ПОМИЛКА] Не вдалося встановити залежності!
    pause
    exit /b 1
)
echo [✓] Залежності встановлено
echo.

:: Перевірка Gemini API ключа
echo [3/5] Перевірка Gemini API ключа...
if exist ".env" (
    findstr /C:"GOOGLE_API_KEY" .env >nul 2>&1
    if errorlevel 1 (
        echo [⚠️] Gemini API ключ не знайдено в .env
        echo [ІНФО] Додайте GOOGLE_API_KEY=ваш_ключ в файл .env
    ) else (
        echo [✓] Gemini API ключ знайдено
    )
) else (
    echo [⚠️] Файл .env не знайдено
    echo [ІНФО] Створюємо файл .env...
    python -c "with open('.env', 'w', encoding='utf-8') as f: f.write('GOOGLE_API_KEY=AIzaSyDyorSv_8vIQ6QxahVVF1fH6YhkTGr3cJc\n')"
    echo [✓] Файл .env створено
)
echo.

:: Перевірка даних
echo [4/5] Перевірка даних...
if not exist "data\articles" (
    echo [ІНФО] Дані не знайдено. Запускаємо збір даних...
    echo.
    python data_collector.py
    if errorlevel 1 (
        echo [ПОМИЛКА] Не вдалося зібрати дані!
        echo Система все одно запуститься, але може працювати некоректно.
        echo.
    )
) else (
    set /a ARTICLE_COUNT=0
    for %%f in (data\articles\*.json) do (
        set /a ARTICLE_COUNT+=1
    )
    if !ARTICLE_COUNT! LSS 1 (
        echo [ІНФО] Знайдено менше 1 статті. Запускаємо збір даних...
        python data_collector.py
    ) else (
        echo [✓] Знайдено !ARTICLE_COUNT! статей
    )
)
echo.

:: Ініціалізація векторної бази (якщо потрібно)
echo [5/5] Перевірка векторної бази даних...
if not exist "chroma_db" (
    echo [ІНФО] Векторна база даних не знайдена. Створюємо...
    :: Перевіряємо, чи є дані для обробки
    if not exist "data\articles" (
        echo [ПОМИЛКА] Дані не знайдено! Спочатку потрібно зібрати дані.
        echo [ІНФО] Запустіть батник ще раз - дані будуть зібрані автоматично.
        pause
        exit /b 1
    )
    python -c "import sys; import io; sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8'); from rag_system import MultimodalRAGSystem; rag = MultimodalRAGSystem(); rag.initialize()"
    if errorlevel 1 (
        echo [ПОМИЛКА] Не вдалося створити векторну базу даних!
        echo [ІНФО] Перевірте, чи є дані в папці data\articles
        pause
        exit /b 1
    )
    echo [✓] Векторна база даних створена
) else (
    echo [✓] Векторна база даних знайдена
    echo [ІНФО] Перевіряємо, чи є дані в базі...
    python -c "from vector_store import MultimodalVectorStore; import config; vs = MultimodalVectorStore(); ids = vs.collection.get()['ids']; exit(0 if len(ids) > 0 else 1)" >nul 2>&1
    if errorlevel 1 (
        echo [ІНФО] Векторна база даних порожня. Ініціалізуємо...
        python -c "import sys; import io; sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8'); from rag_system import MultimodalRAGSystem; rag = MultimodalRAGSystem(); rag.initialize()"
        if errorlevel 1 (
            echo [ПОМИЛКА] Не вдалося ініціалізувати векторну базу даних!
            echo [ІНФО] Перевірте, чи є дані в папці data\articles
            pause
            exit /b 1
        )
        echo [✓] Векторна база даних ініціалізована
    ) else (
        echo [✓] Векторна база даних містить дані
    )
)
echo.

:: Запуск Streamlit
echo ========================================
echo   Запуск інтерфейсу...
echo ========================================
echo.
echo Відкривається браузер з інтерфейсом системи.
echo Для зупинки натисніть Ctrl+C в цьому вікні.
echo.

python -m streamlit run app.py

if errorlevel 1 (
    echo.
    echo [ПОМИЛКА] Не вдалося запустити Streamlit!
    echo Спробуйте запустити вручну: streamlit run app.py
    pause
    exit /b 1
)

pause

