"""
Модуль для збору новин та зображень з The Batch
"""
import os
import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import urljoin, urlparse
from pathlib import Path
import time
from tqdm import tqdm
import config

class BatchDataCollector:
    def __init__(self):
        self.base_url = config.BATCH_URL
        self.data_dir = Path(config.DATA_DIR)
        self.images_dir = Path(config.IMAGES_DIR)
        self.articles_dir = Path(config.ARTICLES_DIR)
        
        # Створюємо директорії
        self.data_dir.mkdir(exist_ok=True)
        self.images_dir.mkdir(exist_ok=True)
        self.articles_dir.mkdir(exist_ok=True)
        
    def get_article_links(self, max_pages=50):
        """Отримує посилання на статті з головної сторінки та архіву"""
        article_links = set()  # Використовуємо set для автоматичного видалення дублікатів
        
        # Отримуємо статті з головної сторінки
        try:
            response = requests.get(self.base_url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Шукаємо посилання на статті
            links = soup.find_all('a', href=True)
            for link in links:
                href = link.get('href', '')
                # Шукаємо статті The Batch (виключаємо головну сторінку)
                if '/the-batch/' in href and href != '/the-batch/' and href != '/the-batch':
                    if href.startswith('/'):
                        full_url = urljoin(self.base_url, href)
                    elif href.startswith('http'):
                        full_url = href
                    else:
                        full_url = urljoin(self.base_url, href)
                    # Нормалізуємо URL (видаляємо фрагменти та параметри, які не впливають на контент)
                    full_url = full_url.split('#')[0].split('?')[0]
                    if full_url not in article_links:
                        article_links.add(full_url)
        except Exception as e:
            print(f"Помилка при отриманні головної сторінки: {e}")
        
        # Отримуємо статті з архіву
        print(f"Перевіряємо архів (до {max_pages} сторінок)...")
        empty_pages_count = 0  # Лічильник порожніх сторінок підряд
        max_empty_pages = 5  # Зупиняємося після 5 порожніх сторінок підряд
        
        for page in range(1, max_pages + 1):
            try:
                url = f"{self.base_url}?page={page}"
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    links = soup.find_all('a', href=True)
                    page_links_count = 0
                    links_before = len(article_links)
                    
                    for link in links:
                        href = link.get('href', '')
                        if '/the-batch/' in href and href != '/the-batch/' and href != '/the-batch':
                            if href.startswith('/'):
                                full_url = urljoin(self.base_url, href)
                            elif href.startswith('http'):
                                full_url = href
                            else:
                                full_url = urljoin(self.base_url, href)
                            # Нормалізуємо URL
                            full_url = full_url.split('#')[0].split('?')[0]
                            if full_url not in article_links:
                                article_links.add(full_url)
                                page_links_count += 1
                    
                    links_after = len(article_links)
                    new_links = links_after - links_before
                    
                    # Якщо на сторінці не знайдено нових статей
                    if new_links == 0 and page > 1:
                        empty_pages_count += 1
                        if empty_pages_count >= max_empty_pages:
                            print(f"На {max_empty_pages} сторінках підряд не знайдено нових статей. Зупиняємося.")
                            break
                    else:
                        empty_pages_count = 0  # Скидаємо лічильник, якщо знайдено нові статті
                    
                    if page % 10 == 0:
                        print(f"Перевірено {page} сторінок, знайдено {len(article_links)} унікальних статей...")
                    elif new_links > 0:
                        print(f"Сторінка {page}: знайдено {new_links} нових статей (всього: {len(article_links)})")
                    
                elif response.status_code == 404:
                    # Якщо сторінка не існує, збільшуємо лічильник порожніх
                    empty_pages_count += 1
                    if empty_pages_count >= max_empty_pages:
                        print(f"Досягнуто кінця архіву (404 на {max_empty_pages} сторінках). Зупиняємося.")
                        break
                else:
                    print(f"Помилка HTTP {response.status_code} на сторінці {page}")
                    
                time.sleep(0.5)  # Затримка між запитами
            except Exception as e:
                print(f"Помилка при отриманні сторінки {page}: {e}")
                empty_pages_count += 1
                if empty_pages_count >= max_empty_pages:
                    break
        
        return list(article_links)  # Повертаємо як список
    
    def download_image(self, img_url, article_id):
        """Завантажує зображення"""
        # Пропускаємо data: URLs (SVG, base64) - їх не можна завантажити
        if img_url.startswith('data:'):
            return None
            
        try:
            response = requests.get(img_url, timeout=10, stream=True)
            response.raise_for_status()
            
            # Визначаємо розширення файлу
            parsed_url = urlparse(img_url)
            ext = os.path.splitext(parsed_url.path)[1] or '.jpg'
            
            # Зберігаємо зображення
            img_filename = f"{article_id}_{len(os.listdir(self.images_dir))}{ext}"
            img_path = self.images_dir / img_filename
            
            with open(img_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            return str(img_path)
        except Exception as e:
            # Тихо пропускаємо помилки завантаження
            return None
    
    def extract_article_data(self, article_url):
        """Витягує дані зі статті"""
        try:
            response = requests.get(article_url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Витягуємо заголовок
            title = ""
            title_tag = soup.find('h1') or soup.find('title')
            if title_tag:
                title = title_tag.get_text(strip=True)
            
            # Витягуємо текст статті
            article_text = ""
            
            # Видаляємо небажані елементи (навігація, футер, реклама тощо)
            for element in soup.find_all(['nav', 'footer', 'header', 'aside', 'script', 'style']):
                element.decompose()
            
            # Шукаємо основний контент статті
            # Спочатку пробуємо знайти article тег
            main_content = soup.find('article')
            if not main_content:
                # Якщо немає article, шукаємо div з класами content/article/post
                main_content = soup.find('div', class_=lambda x: x and any(keyword in x.lower() for keyword in ['content', 'article', 'post', 'entry', 'main']))
            
            if not main_content:
                # Якщо не знайдено, шукаємо main тег
                main_content = soup.find('main')
            
            if not main_content:
                # Останній варіант - body
                main_content = soup.find('body')
            
            if main_content:
                # Витягуємо тільки параграфи з основного контенту
                paragraphs = main_content.find_all('p')
                seen_texts = set()  # Для уникнення дублікатів
                
                for p in paragraphs:
                    text = p.get_text(strip=True)
                    # Фільтруємо короткі фрагменти та дублікати
                    if text and len(text) > 30 and text not in seen_texts:
                        # Пропускаємо загальні фрази (навігація, підписка тощо)
                        skip_phrases = [
                            'subscribe', 'newsletter', 'sign up', 'follow us',
                            'підписатися', 'новини', 'newsletter', 'stay updated'
                        ]
                        if not any(phrase.lower() in text.lower() for phrase in skip_phrases):
                            article_text += text + "\n\n"
                            seen_texts.add(text)
            
            # Якщо все ще немає тексту, беремо заголовки та параграфи
            if not article_text or len(article_text) < 100:
                for tag in ['h1', 'h2', 'h3', 'p']:
                    elements = soup.find_all(tag)
                    for elem in elements:
                        text = elem.get_text(strip=True)
                        if text and len(text) > 30:
                            article_text += text + "\n\n"
                            if len(article_text) > 5000:  # Обмежуємо довжину
                                break
                    if len(article_text) > 5000:
                        break
            
            # Очищаємо текст від зайвих пробілів
            article_text = '\n'.join(line.strip() for line in article_text.split('\n') if line.strip())
            
            # Витягуємо зображення
            images = []
            img_tags = soup.find_all('img', src=True)
            for img in img_tags:
                img_url = img.get('src', '')
                if img_url:
                    # Пропускаємо data: URLs (SVG, base64) - їх не можна завантажити
                    if img_url.startswith('data:'):
                        continue
                    
                    # Перетворюємо відносні URL на абсолютні
                    if img_url.startswith('//'):
                        img_url = 'https:' + img_url
                    elif img_url.startswith('/'):
                        img_url = urljoin(self.base_url, img_url)
                    elif not img_url.startswith('http'):
                        img_url = urljoin(article_url, img_url)
                    
                    # Фільтруємо маленькі іконки та логотипи
                    if any(skip in img_url.lower() for skip in ['icon', 'logo', 'avatar', 'button']):
                        continue
                    
                    images.append(img_url)
            
            # Витягуємо дату (якщо доступна)
            date = ""
            date_tags = soup.find_all(['time', 'span', 'div'], class_=lambda x: x and 'date' in x.lower() if x else False)
            if date_tags:
                date = date_tags[0].get_text(strip=True)
            
            # Перевіряємо, чи текст не порожній і не занадто короткий
            if not article_text or len(article_text.strip()) < 50:
                print(f"⚠️ Попередження: стаття '{title}' має дуже короткий текст ({len(article_text)} символів)")
            
            return {
                'url': article_url,
                'title': title if title else "Без назви",
                'text': article_text[:15000] if article_text else "",  # Збільшуємо ліміт для повного тексту
                'images': images[:5],  # Обмежуємо кількість зображень
                'date': date
            }
        except Exception as e:
            print(f"Помилка при обробці статті {article_url}: {e}")
            return None
    
    def collect_data(self, max_articles=None):
        """Основний метод для збору даних"""
        print("Отримуємо посилання на статті...")
        article_links = self.get_article_links(max_pages=50)  # Збільшуємо кількість сторінок
        print(f"Знайдено {len(article_links)} унікальних посилань")
        
        # Обмежуємо кількість статей тільки якщо вказано
        if max_articles:
            article_links = article_links[:max_articles]
            print(f"Обмежено до {max_articles} статей")
        
        articles_data = []
        
        print("\nОбробляємо статті...")
        # Перевіряємо вже зібрані статті, щоб не дублювати
        existing_articles = set()
        if self.articles_dir.exists():
            for existing_file in self.articles_dir.glob("*.json"):
                try:
                    with open(existing_file, 'r', encoding='utf-8') as f:
                        existing_data = json.load(f)
                        if existing_data.get('url'):
                            existing_articles.add(existing_data['url'])
                except:
                    pass
        
        collected_count = 0
        skipped_count = 0
        
        for i, link in enumerate(tqdm(article_links, desc="Збір даних")):
            # Пропускаємо вже зібрані статті
            if link in existing_articles:
                skipped_count += 1
                continue
                
            article_data = self.extract_article_data(link)
            if article_data and article_data.get('text'):
                # Використовуємо унікальний ID на основі URL
                import hashlib
                url_hash = hashlib.md5(link.encode()).hexdigest()[:8]
                article_id = f"article_{url_hash}"
                article_data['id'] = article_id
                
                # Завантажуємо зображення
                downloaded_images = []
                for img_url in article_data.get('images', [])[:3]:  # Завантажуємо до 3 зображень
                    img_path = self.download_image(img_url, article_id)
                    if img_path:
                        downloaded_images.append(img_path)
                
                article_data['local_images'] = downloaded_images
                
                # Зберігаємо дані статті
                article_file = self.articles_dir / f"{article_id}.json"
                with open(article_file, 'w', encoding='utf-8') as f:
                    json.dump(article_data, f, ensure_ascii=False, indent=2)
                
                articles_data.append(article_data)
                collected_count += 1
            
            time.sleep(0.5)  # Затримка між запитами
        
        # Зберігаємо метадані
        metadata = {
            'total_articles': len(articles_data),
            'new_articles': collected_count,
            'skipped_articles': skipped_count,
            'collection_date': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        
        metadata_file = self.data_dir / "metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        print(f"\nЗібрано {collected_count} нових статей (пропущено {skipped_count} вже існуючих)")
        print(f"Всього статей в базі: {len(articles_data)}")
        return articles_data

if __name__ == "__main__":
    collector = BatchDataCollector()
    # Збираємо всі доступні статті (без обмеження)
    articles = collector.collect_data(max_articles=None)

