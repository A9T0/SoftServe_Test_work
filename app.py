"""
Streamlit UI для мультимодальної RAG-системи
"""
import streamlit as st
import os
from pathlib import Path
from PIL import Image
from rag_system import MultimodalRAGSystem
import config

# Налаштування сторінки
st.set_page_config(
    page_title="The Batch RAG System",
    page_icon="🤖",
    layout="wide"
)

# Ініціалізація сесії
if 'rag_system' not in st.session_state:
    st.session_state.rag_system = None
    st.session_state.initialized = False
    st.session_state.example_query = None

def initialize_system():
    """Ініціалізує RAG-систему"""
    if not st.session_state.initialized:
        with st.spinner("Ініціалізація RAG-системи..."):
            try:
                rag = MultimodalRAGSystem()
                
                # Перевіряємо, чи є оброблені статті
                articles_dir = Path(config.ARTICLES_DIR)
                if not articles_dir.exists() or len(list(articles_dir.glob("*.json"))) == 0:
                    st.warning("⚠️ Статті не знайдено. Будь ласка, спочатку запустіть data_collector.py для збору даних.")
                    return None
                
                # Перевіряємо, чи є векторна база даних
                db_exists = Path(config.CHROMA_DB_PATH).exists()
                if not db_exists:
                    st.info("📊 Створюємо векторну базу даних...")
                    rag.initialize()
                else:
                    # Перевіряємо, чи є дані в колекції
                    try:
                        collection = rag.vector_store.collection
                        existing_ids = collection.get()['ids']
                        if len(existing_ids) == 0:
                            st.info("📊 Створюємо векторну базу даних...")
                            rag.initialize()
                    except:
                        st.info("📊 Створюємо векторну базу даних...")
                        rag.initialize()
                
                st.session_state.rag_system = rag
                st.session_state.initialized = True
                return rag
            except Exception as e:
                st.error(f"Помилка при ініціалізації: {e}")
                return None
    return st.session_state.rag_system

# Головний інтерфейс
st.title("🤖 Мультимодальна RAG-система для The Batch")
st.markdown("Система генерації з доповненою пошуковою видачею для новин про штучний інтелект")

# Бічна панель для налаштувань
with st.sidebar:
    st.header("⚙️ Налаштування")
    
    # Кнопка перезавантаження системи
    if st.button("🔄 Перезавантажити систему"):
        st.session_state.initialized = False
        st.session_state.rag_system = None
        st.rerun()
    
    st.markdown("---")
    
    # Інформація про систему
    st.subheader("ℹ️ Інформація")
    st.markdown("""
    **LLM:** Google Gemini 1.5 Flash
    
    **Векторна БД:** ChromaDB
    
    **Ембедінґи:**
    - Текст: sentence-transformers
    - Зображення: CLIP
    """)
    
    # Статистика
    if st.session_state.rag_system:
        try:
            collection = st.session_state.rag_system.vector_store.collection
            count = len(collection.get()['ids'])
            st.metric("Елементів у БД", count)
        except:
            pass

# Автоматично ініціалізуємо систему при завантаженні
rag = initialize_system()

if rag:
    # Ініціалізуємо стан для запиту
    if 'current_query' not in st.session_state:
        st.session_state.current_query = ""
    
    # Перевіряємо, чи був вибраний приклад запиту
    example_query = st.session_state.get('example_query')
    auto_search = False
    
    if example_query:
        # Встановлюємо запит з прикладу
        st.session_state.current_query = example_query
        st.session_state.example_query = None  # Скидаємо після використання
        auto_search = True
    
    # Поле для введення запиту (тільки одне!)
    user_query_input = st.text_input(
        "🔍 Введіть ваш запит:",
        value=st.session_state.current_query if auto_search else st.session_state.get('query_input', ''),
        placeholder="Наприклад: Що нового в OpenAI? Або: Які новини про мультимодальні моделі?",
        key="query_input"
    )
    
    # Використовуємо введений запит або приклад
    if auto_search:
        current_query = st.session_state.current_query
    else:
        current_query = user_query_input
        st.session_state.current_query = user_query_input
    
    # Кнопка пошуку
    col1, col2 = st.columns([1, 5])
    with col1:
        search_button = st.button("🚀 Пошук", type="primary", use_container_width=True)
    
    # Обробка запиту
    if (search_button and current_query) or (auto_search and current_query):
        # Очищаємо попередні результати
        if 'last_query' in st.session_state and st.session_state.last_query != current_query:
            if 'last_results' in st.session_state:
                del st.session_state.last_results
        
        with st.spinner("Шукаю релевантні статті..."):
            try:
                # Виконуємо пошук з унікальним запитом
                results = rag.query(current_query.strip(), top_k=config.TOP_K_RESULTS)
                
                # Зберігаємо запит для перевірки
                st.session_state.last_query = current_query.strip()
                
                # Відображаємо відповідь
                st.markdown("### 💬 Відповідь")
                st.markdown(results['answer'])
                
                st.markdown("---")
                
                # Відображаємо знайдені статті
                st.markdown(f"### 📰 Знайдено статей: {results['num_results']}")
                
                for idx, article in enumerate(results['articles'], 1):
                    with st.container():
                        st.markdown(f"#### {idx}. {article['title']}")
                        
                        # Метадані статті
                        col1, col2 = st.columns([3, 1])
                        with col1:
                            if article.get('url'):
                                st.markdown(f"🔗 [Відкрити статтю]({article['url']})")
                        with col2:
                            if article.get('date'):
                                st.caption(f"📅 {article['date']}")
                        
                        # Текст статті
                        if article.get('full_text'):
                            full_text = article['full_text']
                            # Показуємо тільки якщо текст унікальний (не загальні фрази)
                            if len(full_text.strip()) > 50:
                                with st.expander("📄 Переглянути текст статті"):
                                    # Показуємо до 3000 символів
                                    display_text = full_text[:3000] + "..." if len(full_text) > 3000 else full_text
                                    st.markdown(display_text)
                        
                        # Зображення
                        if article.get('images'):
                            st.markdown("**Зображення зі статті:**")
                            image_cols = st.columns(min(len(article['images']), 3))
                            for img_idx, img_info in enumerate(article['images'][:3]):
                                img_path = img_info.get('path')
                                if img_path and os.path.exists(img_path):
                                    try:
                                        img = Image.open(img_path)
                                        with image_cols[img_idx]:
                                            st.image(img, caption=f"Зображення {img_idx + 1}")
                                    except Exception as e:
                                        st.error(f"Помилка при завантаженні зображення: {e}")
                        
                        st.markdown("---")
                
                # Зберігаємо результати в сесії
                st.session_state.last_results = results
                
            except Exception as e:
                st.error(f"Помилка при обробці запиту: {e}")
                st.exception(e)
    
    # Приклади запитів
    st.markdown("---")
    st.markdown("### 💡 Приклади запитів:")
    example_queries = [
        "Що нового в OpenAI?",
        "Які новини про мультимодальні моделі?",
        "Що таке агентна AI?",
        "Які досягнення в reinforcement learning?",
        "Новини про великі мовні моделі",
        "Що пишуть про безпеку AI?",
        "Які новини про комп'ютерне бачення?",
        "Що нового в трансформерах?",
        "Які досягнення в NLP?",
        "Новини про етику штучного інтелекту"
    ]
    
    # Відображаємо приклади в кілька рядків (по 5 в рядку)
    rows = [example_queries[i:i+5] for i in range(0, len(example_queries), 5)]
    for row in rows:
        cols = st.columns(len(row))
        for idx, query in enumerate(row):
            with cols[idx]:
                if st.button(query, key=f"example_{example_queries.index(query)}", use_container_width=True):
                    st.session_state.example_query = query
                    st.rerun()

else:
    st.warning("⚠️ Система не ініціалізована")
    st.info("Будь ласка, переконайтеся, що дані зібрані та векторна база даних створена.")
    if st.button("🔄 Спробувати ініціалізувати"):
        st.session_state.initialized = False
        st.rerun()

