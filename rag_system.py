"""
Основна RAG-система з мультимодальним пошуком
"""
import os
from typing import List, Dict, Any, Optional
from data_processor import MultimodalDataProcessor
from vector_store import MultimodalVectorStore
import config

# Імпортуємо Gemini LLM
try:
    import google.generativeai as genai
    gemini_key = config.GOOGLE_API_KEY or os.getenv("GEMINI_API_KEY", "")
    
    if gemini_key:
        genai.configure(api_key=gemini_key)
        # Спробуємо різні моделі по черзі
        try:
            # Спочатку пробуємо новішу модель
            google_client = genai.GenerativeModel('gemini-1.5-flash-latest')
        except:
            try:
                # Якщо не працює, пробуємо gemini-1.5-pro
                google_client = genai.GenerativeModel('gemini-1.5-pro')
            except:
                try:
                    # Якщо не працює, пробуємо gemini-pro
                    google_client = genai.GenerativeModel('gemini-pro')
                except:
                    google_client = None
    else:
        google_client = None
except:
    google_client = None

class MultimodalRAGSystem:
    def __init__(self):
        self.processor = MultimodalDataProcessor()
        self.vector_store = MultimodalVectorStore()
        self.llm_model = config.LLM_MODEL
        self.google_client = google_client  # Зберігаємо клієнт для використання
    
    def generate_response(self, query: str, context_articles: List[Dict[str, Any]]) -> str:
        """Генерує відповідь на основі запиту та контексту"""
        if not context_articles:
            return "На жаль, не знайдено статей, що відповідають вашому запиту. Спробуйте змінити формулювання запиту."
        
        # Формуємо відповідь без LLM на основі знайдених статей
        response = f"Знайдено {len(context_articles)} релевантних статей за запитом: **{query}**\n\n"
        
        # Додаємо короткий опис кожної статті (тільки якщо є унікальний контент)
        shown_count = 0
        for idx, article in enumerate(context_articles[:5], 1):  # Показуємо топ-5
            title = article.get('title', 'Без назви')
            full_text = article.get('full_text', '')
            
            # Пропускаємо статті з дуже коротким або однаковим текстом
            if full_text and len(full_text.strip()) > 50:
                response += f"**{idx}. {title}**\n"
                # Беремо перші 300 символів тексту, уникаючи загальних фраз
                preview = full_text[:300].strip()
                if len(full_text) > 300:
                    preview += "..."
                response += f"{preview}\n"
                if article.get('url'):
                    response += f"🔗 [Читати повністю]({article['url']})\n"
                response += "\n"
                shown_count += 1
        
        if len(context_articles) > shown_count:
            response += f"\n*Та ще {len(context_articles) - shown_count} статей нижче...*"
        
        # Спробуємо використати LLM для генерації відповіді
        context = ""
        for article in context_articles[:3]:
            context += f"\n\nСтаття: {article['title']}\n"
            context += f"Текст: {article['full_text'][:1000]}\n"
        
        prompt = f"""Користувач запитує: {query}

Контекст зі знайдених статей:
{context}

На основі наданого контексту, дайте коротку відповідь на запит користувача українською мовою."""
        
        # Використовуємо Gemini для генерації відповіді
        if self.google_client:
            try:
                llm_response = self.google_client.generate_content(prompt)
                return llm_response.text + "\n\n---\n\n" + response
            except Exception as e:
                error_msg = str(e)
                # Якщо помилка з моделлю, спробуємо іншу модель
                if "not found" in error_msg or "not supported" in error_msg:
                    print(f"Модель не підтримується, спробуємо іншу...")
                    gemini_key = config.GOOGLE_API_KEY or os.getenv("GEMINI_API_KEY", "")
                    if gemini_key:
                        try:
                            import google.generativeai as genai
                            # Спробуємо gemini-1.5-pro
                            alt_client = genai.GenerativeModel('gemini-1.5-pro')
                            llm_response = alt_client.generate_content(prompt)
                            self.google_client = alt_client  # Оновлюємо клієнт
                            return llm_response.text + "\n\n---\n\n" + response
                        except:
                            try:
                                # Спробуємо gemini-pro
                                alt_client = genai.GenerativeModel('gemini-pro')
                                llm_response = alt_client.generate_content(prompt)
                                self.google_client = alt_client  # Оновлюємо клієнт
                                return llm_response.text + "\n\n---\n\n" + response
                            except:
                                pass
                # Якщо всі спроби не вдалися, повертаємо відповідь без LLM
                return response
        
        # Якщо Gemini недоступний
        return response
    
    def query(self, user_query: str, top_k: int = None) -> Dict[str, Any]:
        """Основний метод для обробки запиту користувача"""
        if top_k is None:
            top_k = config.TOP_K_RESULTS
        
        # Нормалізуємо запит
        user_query = user_query.strip()
        if not user_query:
            return {
                'query': user_query,
                'answer': "Будь ласка, введіть запит для пошуку.",
                'articles': [],
                'num_results': 0
            }
        
        # Створюємо ембедінґ для запиту (кожен запит має унікальний ембедінґ)
        query_embedding = self.processor.process_text(user_query).tolist()
        
        # Шукаємо релевантні статті
        articles = self.vector_store.search_multimodal(query_embedding, top_k=top_k)
        
        # Генеруємо відповідь на основі знайдених статей
        answer = self.generate_response(user_query, articles)
        
        return {
            'query': user_query,
            'answer': answer,
            'articles': articles,
            'num_results': len(articles)
        }
    
    def initialize(self, articles_dir: str = None):
        """Ініціалізує систему - обробляє статті та додає їх до векторної бази"""
        print("Ініціалізація RAG-системи...")
        
        # Обробляємо статті
        processed_articles = self.processor.process_all_articles(articles_dir)
        
        if not processed_articles:
            print("Попередження: не знайдено оброблених статей. Запустіть data_collector.py спочатку.")
            return
        
        # Додаємо до векторної бази
        self.vector_store.add_articles(processed_articles)
        
        print("RAG-система готова до використання!")

