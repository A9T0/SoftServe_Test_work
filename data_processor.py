"""
Модуль для обробки текстових та візуальних даних та створення ембедінґів
"""
import os
import json
from pathlib import Path
from typing import List, Dict, Any
from sentence_transformers import SentenceTransformer
from PIL import Image
import torch
import numpy as np
import config

class MultimodalDataProcessor:
    def __init__(self):
        # Модель для текстових ембедінґів
        self.text_model = SentenceTransformer(config.TEXT_EMBEDDING_MODEL)
        
        # Модель для візуальних ембедінґів (CLIP)
        try:
            # Спробуємо завантажити CLIP модель
            from sentence_transformers import util
            self.image_model = SentenceTransformer('clip-ViT-B-32')
            print("✅ CLIP модель завантажено")
        except Exception as e:
            # Якщо CLIP недоступний, використовуємо альтернативу
            print(f"⚠️ CLIP модель недоступна ({e}), використовуємо текстовий опис для зображень")
            self.image_model = None
        
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.text_model.to(self.device)
        if self.image_model:
            self.image_model.to(self.device)
    
    def process_text(self, text: str) -> np.ndarray:
        """Створює ембедінґ для тексту"""
        if not text or len(text.strip()) == 0:
            return np.zeros(self.text_model.get_sentence_embedding_dimension())
        
        # Обмежуємо довжину тексту
        max_length = 512
        text = text[:max_length * 4]  # Приблизна обмеження
        
        embedding = self.text_model.encode(text, convert_to_numpy=True)
        return embedding
    
    def process_image(self, image_path: str) -> np.ndarray:
        """Створює ембедінґ для зображення"""
        if not self.image_model or not os.path.exists(image_path):
            # Якщо CLIP недоступний, використовуємо текстовий ембедінґ замість зображення
            # Це дозволяє зберігати зображення в тій самій колекції
            return None  # Повертаємо None, щоб не додавати до БД
        
        try:
            image = Image.open(image_path).convert('RGB')
            # CLIP моделі в sentence-transformers приймають зображення напряму
            embedding = self.image_model.encode(image, convert_to_numpy=True)
            # Перевіряємо розмірність - якщо не співпадає з текстовою, не використовуємо
            text_dim = self.text_model.get_sentence_embedding_dimension()
            if len(embedding) != text_dim:
                return None  # Розмірності не співпадають
            return embedding
        except Exception as e:
            # Тихо пропускаємо помилки
            return None
    
    def process_article(self, article_data: Dict[str, Any]) -> Dict[str, Any]:
        """Обробляє статтю та створює ембедінґи"""
        processed = {
            'id': article_data.get('id'),
            'url': article_data.get('url'),
            'title': article_data.get('title', ''),
            'text': article_data.get('text', ''),
            'date': article_data.get('date', ''),
            'images': article_data.get('local_images', []),
        }
        
        # Створюємо текстовий ембедінґ (комбінуємо заголовок + перші 2000 символів тексту для кращої релевантності)
        # Використовуємо заголовок + початок тексту, щоб ембедінґ краще відображав зміст
        text_preview = processed['text'][:2000] if len(processed['text']) > 2000 else processed['text']
        combined_text = f"{processed['title']}\n\n{text_preview}"
        processed['text_embedding'] = self.process_text(combined_text).tolist()
        
        # Створюємо ембедінґи для зображень
        processed['image_embeddings'] = []
        for img_path in processed['images']:
            img_embedding = self.process_image(img_path)
            if img_embedding is not None:
                processed['image_embeddings'].append(img_embedding.tolist())
            else:
                processed['image_embeddings'].append(None)
        
        return processed
    
    def load_articles(self, articles_dir: str) -> List[Dict[str, Any]]:
        """Завантажує статті з директорії"""
        articles = []
        articles_path = Path(articles_dir)
        
        for article_file in articles_path.glob("*.json"):
            try:
                # Спробуємо різні кодування
                encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1251']
                article_data = None
                for encoding in encodings:
                    try:
                        with open(article_file, 'r', encoding=encoding) as f:
                            article_data = json.load(f)
                            break
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        continue
                
                if article_data:
                    articles.append(article_data)
                else:
                    print(f"Не вдалося прочитати {article_file} з жодним кодуванням")
            except Exception as e:
                print(f"Помилка при завантаженні {article_file}: {e}")
        
        return articles
    
    def process_all_articles(self, articles_dir: str = None) -> List[Dict[str, Any]]:
        """Обробляє всі статті"""
        if articles_dir is None:
            articles_dir = config.ARTICLES_DIR
        
        print("Завантажуємо статті...")
        articles = self.load_articles(articles_dir)
        print(f"Знайдено {len(articles)} статей")
        
        print("Обробляємо статті та створюємо ембедінґи...")
        processed_articles = []
        
        for i, article in enumerate(articles):
            processed = self.process_article(article)
            processed_articles.append(processed)
            if (i + 1) % 5 == 0:
                print(f"Оброблено {i + 1}/{len(articles)} статей")
        
        return processed_articles

