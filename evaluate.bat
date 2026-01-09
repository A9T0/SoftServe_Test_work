@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
title Оцінка RAG-системи для The Batch

echo.
echo ========================================
echo   Оцінка продуктивності RAG-системи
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

:: Перевірка залежностей
echo [1/3] Перевірка залежностей...
python -c "import streamlit" >nul 2>&1
if errorlevel 1 (
    echo [ІНФО] Встановлюємо залежності...
    python -m pip install -r requirements.txt --quiet
    if errorlevel 1 (
        echo [ПОМИЛКА] Не вдалося встановити залежності!
        pause
        exit /b 1
    )
    echo [✓] Залежності встановлено
) else (
    echo [✓] Залежності встановлені
)

echo.

:: Перевірка наявності даних
echo [2/3] Перевірка наявності даних...
if not exist "data\articles" (
    echo [ПОМИЛКА] Папка data\articles не знайдена!
    echo Будь ласка, спочатку запустіть run.bat для збору даних.
    pause
    exit /b 1
)

set /a article_count=0
for %%f in (data\articles\*.json) do set /a article_count+=1

if !article_count! equ 0 (
    echo [ПОМИЛКА] Статті не знайдено в папці data\articles!
    echo Будь ласка, спочатку запустіть run.bat для збору даних.
    pause
    exit /b 1
)

echo [✓] Знайдено !article_count! статей

:: Перевірка векторної бази даних
if not exist "chroma_db" (
    echo [ІНФО] Векторна база даних не знайдена. Створюємо...
    python -c "from rag_system import MultimodalRAGSystem; rag = MultimodalRAGSystem(); rag.initialize()" 2>nul
    if errorlevel 1 (
        echo [ПОМИЛКА] Не вдалося створити векторну базу даних!
        pause
        exit /b 1
    )
    echo [✓] Векторна база даних створена
) else (
    echo [✓] Векторна база даних знайдена
)

echo.

:: Запуск оцінки
echo [3/3] Запуск оцінки системи...
echo.
echo ========================================
echo   ВИКОНАННЯ ОЦІНКИ
echo ========================================
echo.

python evaluator.py

if errorlevel 1 (
    echo.
    echo [ПОМИЛКА] Помилка при виконанні оцінки!
    pause
    exit /b 1
)

echo.
echo ========================================
echo   ОЦІНКА ЗАВЕРШЕНА
echo ========================================
echo.
echo Звіт збережено в файлі: evaluation_report.json
echo.
pause

