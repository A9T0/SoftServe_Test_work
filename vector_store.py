"""
Модуль для створення та управління векторною базою даних
"""
import os
import chromadb
from chromadb.config import Settings
from typing import List, Dict, Any
import numpy as np
import config

class MultimodalVectorStore:
    def __init__(self):
        # Ініціалізуємо ChromaDB
        self.client = chromadb.PersistentClient(
            path=config.CHROMA_DB_PATH,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Створюємо або отримуємо колекцію
        try:
            self.collection = self.client.get_collection(name=config.COLLECTION_NAME)
            print(f"Використовуємо існуючу колекцію: {config.COLLECTION_NAME}")
        except:
            self.collection = self.client.create_collection(
                name=config.COLLECTION_NAME,
                metadata={"description": "Multimodal RAG для The Batch"}
            )
            print(f"Створено нову колекцію: {config.COLLECTION_NAME}")
    
    def add_articles(self, processed_articles: List[Dict[str, Any]]):
        """Додає оброблені статті до векторної бази даних"""
        ids = []
        documents = []
        metadatas = []
        embeddings = []
        
        for article in processed_articles:
            article_id = article['id']
            
            # Додаємо текстову частину
            text_id = f"{article_id}_text"
            ids.append(text_id)
            
            # Для документа використовуємо заголовок + початок тексту (для кращого пошуку)
            doc_text = f"{article['title']}\n\n{article['text'][:1500]}"
            documents.append(doc_text)
            
            # Зберігаємо повний текст в метаданих (обмежуємо до 10000 символів)
            full_text = article['text'][:10000] if len(article['text']) > 10000 else article['text']
            
            metadatas.append({
                'type': 'text',
                'article_id': article_id,
                'url': article['url'],
                'title': article['title'],
                'date': article.get('date', ''),
                'full_text': full_text,  # Зберігаємо повний текст в метаданих
            })
            embeddings.append(article['text_embedding'])
            
            # Додаємо шляхи до зображень в метадані текстового елемента
            # (не додаємо зображення як окремі елементи, щоб уникнути проблем з розмірністю)
            # ChromaDB не підтримує списки в метаданих, тому зберігаємо як рядок через роздільник
            if article.get('images'):
                image_paths = [img for img in article.get('images', []) if img]
                if image_paths:
                    # Зберігаємо шляхи як рядок, розділений символом |
                    metadatas[-1]['image_paths'] = '|'.join(image_paths)
        
        # Додаємо до колекції
        if ids:
            self.collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
                embeddings=embeddings
            )
            print(f"Додано {len(ids)} елементів до векторної бази даних")
    
    def search(self, query_embedding: List[float], top_k: int = None, filter_type: str = None) -> List[Dict[str, Any]]:
        """Шукає релевантні елементи"""
        if top_k is None:
            top_k = config.TOP_K_RESULTS
        
        where = None
        if filter_type:
            where = {"type": filter_type}
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where
        )
        
        # Форматуємо результати
        formatted_results = []
        if results['ids'] and len(results['ids'][0]) > 0:
            for i in range(len(results['ids'][0])):
                result = {
                    'id': results['ids'][0][i],
                    'document': results['documents'][0][i],
                    'metadata': results['metadatas'][0][i],
                    'distance': results['distances'][0][i] if 'distances' in results else None
                }
                formatted_results.append(result)
        
        return formatted_results
    
    def search_multimodal(self, text_embedding: List[float], top_k: int = None) -> List[Dict[str, Any]]:
        """Шукає релевантні статті на основі текстового запиту"""
        if top_k is None:
            top_k = config.TOP_K_RESULTS
        
        # Збільшуємо кількість результатів для більшої різноманітності
        search_k = min(top_k * 3, 100)  # Шукаємо більше, але не більше 100
        
        # Шукаємо тільки текстові результати (зображення зберігаються в метаданих)
        text_results = self.search(text_embedding, top_k=search_k, filter_type='text')
        
        # Об'єднуємо результати за статтями
        articles_dict = {}
        
        for result in text_results:
            article_id = result['metadata'].get('article_id')
            if article_id not in articles_dict:
                articles_dict[article_id] = {
                    'id': article_id,
                    'url': result['metadata'].get('url'),
                    'title': result['metadata'].get('title'),
                    'date': result['metadata'].get('date'),
                    'full_text': result['metadata'].get('full_text', ''),
                    'text_results': [],
                    'images': []
                }
            
            # Додаємо текстовий результат
            articles_dict[article_id]['text_results'].append(result)
            
            # Додаємо зображення з метаданих текстового елемента
            image_paths_str = result['metadata'].get('image_paths', '')
            if image_paths_str:
                # Розділяємо рядок на список шляхів
                image_paths = image_paths_str.split('|')
                for img_path in image_paths:
                    if img_path and img_path.strip() and img_path not in [img['path'] for img in articles_dict[article_id]['images']]:
                        articles_dict[article_id]['images'].append({
                            'path': img_path.strip(),
                            'distance': result['distance']
                        })
        
        # Сортуємо статті за релевантністю (найкращі спочатку)
        articles_list = list(articles_dict.values())
        
        # Сортуємо за найкращою дистанцією (менша дистанція = краща релевантність)
        for article in articles_list:
            if article.get('text_results'):
                # Беремо найкращу дистанцію з текстових результатів
                distances = [r.get('distance', 1.0) for r in article['text_results'] if r.get('distance') is not None]
                best_distance = min(distances) if distances else 1.0
                article['_sort_key'] = best_distance
            else:
                article['_sort_key'] = 1.0
        
        articles_list.sort(key=lambda x: x.get('_sort_key', 1.0))
        
        # Обмежуємо до top_k найкращих унікальних статей
        return articles_list[:top_k]
    
    def clear(self):
        """Очищає колекцію"""
        try:
            self.client.delete_collection(name=config.COLLECTION_NAME)
            self.collection = self.client.create_collection(
                name=config.COLLECTION_NAME,
                metadata={"description": "Multimodal RAG для The Batch"}
            )
            print("Колекцію очищено")
        except Exception as e:
            print(f"Помилка при очищенні колекції: {e}")

