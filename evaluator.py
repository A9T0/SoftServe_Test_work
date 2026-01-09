"""
Модуль для оцінки продуктивності RAG-системи
"""
import json
from typing import List, Dict, Any
from rag_system import MultimodalRAGSystem
import config

class RAGEvaluator:
    def __init__(self, rag_system: MultimodalRAGSystem):
        self.rag_system = rag_system
    
    def evaluate_query(self, query: str, expected_keywords: List[str] = None) -> Dict[str, Any]:
        """Оцінює якість пошуку для одного запиту"""
        results = self.rag_system.query(query)
        
        evaluation = {
            'query': query,
            'num_results': results['num_results'],
            'has_answer': len(results['answer']) > 50,
            'articles_found': len(results['articles']),
            'articles_with_images': sum(1 for a in results['articles'] if a.get('images')),
        }
        
        # Перевіряємо наявність очікуваних ключових слів
        if expected_keywords:
            answer_lower = results['answer'].lower()
            found_keywords = [kw for kw in expected_keywords if kw.lower() in answer_lower]
            evaluation['keyword_coverage'] = len(found_keywords) / len(expected_keywords) if expected_keywords else 0
        
        # Оцінюємо релевантність (покращений підхід)
        # Створюємо словник перекладів ключових термінів
        keyword_translations = {
            'openai': ['openai', 'gpt', 'chatgpt', 'claude'],
            'мультимодальн': ['multimodal', 'vision', 'image', 'text', 'visual'],
            'агентн': ['agent', 'autonomous', 'automation', 'ai agent'],
            'трансформер': ['transformer', 'attention', 'bert', 'gpt'],
            'reinforcement': ['reinforcement', 'rl', 'reward', 'learning'],
            'безпек': ['safety', 'security', 'alignment', 'risk'],
            'nlp': ['nlp', 'natural language', 'language model'],
            'етик': ['ethics', 'ethical', 'fairness', 'bias'],
            'комп\'ютерн': ['computer vision', 'cv', 'image recognition', 'visual'],
            'велик': ['large', 'llm', 'language model', 'foundation model']
        }
        
        # Витягуємо ключові слова з запиту
        query_lower = query.lower()
        relevant_keywords = []
        for ukr_term, eng_terms in keyword_translations.items():
            if ukr_term in query_lower:
                relevant_keywords.extend(eng_terms)
        
        # Додаємо також слова запиту (якщо вони англійські)
        query_words = [w for w in query.lower().split() if len(w) > 3 and w.isalpha()]
        relevant_keywords.extend(query_words)
        
        # Якщо немає ключових слів, використовуємо всі слова запиту
        if not relevant_keywords:
            relevant_keywords = [w for w in query.lower().split() if len(w) > 2]
        
        # Перевіряємо релевантність статей
        relevant_count = 0
        for article in results['articles']:
            article_text = (article.get('title', '') + ' ' + article.get('full_text', '')).lower()
            
            # Перевіряємо наявність ключових слів
            found_keywords = sum(1 for keyword in relevant_keywords if keyword in article_text)
            
            # Стаття вважається релевантною, якщо знайдено хоча б одне ключове слово
            if found_keywords > 0:
                relevant_count += 1
        
        evaluation['relevance_score'] = relevant_count / len(results['articles']) if results['articles'] else 0
        evaluation['keywords_checked'] = len(relevant_keywords)
        evaluation['relevant_articles'] = relevant_count
        
        return evaluation
    
    def evaluate_batch(self, test_queries: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Оцінює систему на наборі тестових запитів"""
        evaluations = []
        
        for test_case in test_queries:
            query = test_case.get('query', '')
            expected_keywords = test_case.get('expected_keywords', [])
            
            eval_result = self.evaluate_query(query, expected_keywords)
            evaluations.append(eval_result)
        
        # Обчислюємо метрики
        avg_results = sum(e['num_results'] for e in evaluations) / len(evaluations) if evaluations else 0
        avg_relevance = sum(e['relevance_score'] for e in evaluations) / len(evaluations) if evaluations else 0
        avg_keyword_coverage = sum(e.get('keyword_coverage', 0) for e in evaluations) / len(evaluations) if evaluations else 0
        articles_with_images_pct = sum(e['articles_with_images'] for e in evaluations) / sum(e['articles_found'] for e in evaluations) if sum(e['articles_found'] for e in evaluations) > 0 else 0
        
        summary = {
            'total_queries': len(evaluations),
            'avg_results_per_query': avg_results,
            'avg_relevance_score': avg_relevance,
            'avg_keyword_coverage': avg_keyword_coverage,
            'articles_with_images_percentage': articles_with_images_pct,
            'individual_evaluations': evaluations
        }
        
        return summary
    
    def generate_report(self, evaluation_summary: Dict[str, Any], output_file: str = "evaluation_report.json"):
        """Генерує звіт про оцінку"""
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(evaluation_summary, f, ensure_ascii=False, indent=2)
        
        print("\n" + "="*50)
        print("ЗВІТ ПРО ОЦІНКУ RAG-СИСТЕМИ")
        print("="*50)
        print(f"\nЗагальна кількість запитів: {evaluation_summary['total_queries']}")
        print(f"Середня кількість результатів на запит: {evaluation_summary['avg_results_per_query']:.2f}")
        print(f"Середній бал релевантності: {evaluation_summary['avg_relevance_score']:.2%}")
        if evaluation_summary['avg_relevance_score'] < 0.3:
            print("  ⚠️  Низька релевантність може бути через:")
            print("     - Запити українською, а статті англійською")
            print("     - Недостатньо релевантних статей в базі")
            print("     - Семантичний пошук знаходить статті, але вони не містять точних ключових слів")
        print(f"Покриття ключових слів: {evaluation_summary['avg_keyword_coverage']:.2%}")
        print(f"Відсоток статей зі зображеннями: {evaluation_summary['articles_with_images_percentage']:.2%}")
        print("\n" + "="*50)
        print(f"Детальний звіт збережено в {output_file}")

if __name__ == "__main__":
    # Приклад використання
    print("Ініціалізація RAG-системи для оцінки...")
    rag = MultimodalRAGSystem()
    
    # Тестові запити
    test_queries = [
        {
            'query': 'Що нового в OpenAI?',
            'expected_keywords': ['OpenAI', 'GPT', 'модель']
        },
        {
            'query': 'Які новини про мультимодальні моделі?',
            'expected_keywords': ['мультимодальний', 'зображення', 'текст']
        },
        {
            'query': 'Що таке агентна AI?',
            'expected_keywords': ['агент', 'AI', 'автоматизація']
        }
    ]
    
    evaluator = RAGEvaluator(rag)
    summary = evaluator.evaluate_batch(test_queries)
    evaluator.generate_report(summary)

