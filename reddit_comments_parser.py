import requests
import csv
import time
import pandas as pd
from datetime import datetime

# --- Налаштування ---
POSTS_CSV = "reddit_results.csv"          # твій існуючий файл з постами
COMMENTS_OUTPUT = "reddit_comments.csv"   # куди зберігати коментарі
MIN_SCORE = 50          # брати пости з upvotes більше цього
TOP_N_POSTS = 30        # скільки постів аналізувати
MIN_COMMENT_SCORE = 3   # ігнорувати коментарі з менш ніж N upvotes
MAX_COMMENTS_PER_POST = 50  # максимум коментарів з одного посту

HEADERS = {"User-Agent": "market-research-script/1.0"}

# Ключові слова для фільтрації релевантних коментарів
RELEVANT_WORDS = [
    "anki", "quizlet", "notion", "flashcard", "lms", "canvas",
    "study app", "learning", "tool", "alternative", "switched",
    "paywall", "expensive", "hard to", "difficult", "can't",
    "wish", "missing", "problem", "issue", "frustrat", "annoying",
    "better than", "worse than", "instead", "recommend", "use"
]

def get_comments(post_url):
    """Отримати коментарі для одного посту через JSON endpoint"""
    # Перетворюємо URL посту в JSON endpoint
    json_url = post_url.rstrip("/") + ".json"
    params = {
        "limit": MAX_COMMENTS_PER_POST,
        "sort": "top",   # спочатку найпопулярніші
        "depth": 2       # беремо тільки 2 рівні вкладеності
    }
    try:
        response = requests.get(json_url, headers=HEADERS, params=params, timeout=15)
        if response.status_code == 200:
            data = response.json()
            # Reddit повертає [пост, коментарі]
            if len(data) >= 2:
                return data[1]["data"]["children"]
        else:
            print(f"  Помилка {response.status_code} для {post_url}")
        return []
    except Exception as e:
        print(f"  Виняток: {e}")
        return []

def parse_comment(comment, post_url, post_title):
    """Розпарсити один коментар"""
    c = comment.get("data", {})
    body = c.get("body", "")

    # Пропускаємо видалені або порожні
    if body in ["[deleted]", "[removed]", ""]:
        return None

    # Пропускаємо нерелевантні коментарі
    body_lower = body.lower()
    if not any(word in body_lower for word in RELEVANT_WORDS):
        return None

    score = c.get("score", 0)
    if score < MIN_COMMENT_SCORE:
        return None

    return {
        "post_title": post_title,
        "post_url": post_url,
        "comment_score": score,
        "comment_text": body[:800],   # перші 800 символів
        "author": c.get("author", ""),
        "date": datetime.utcfromtimestamp(
            c.get("created_utc", 0)
        ).strftime("%Y-%m-%d") if c.get("created_utc") else ""
    }

def flatten_comments(children, post_url, post_title, results):
    """Рекурсивно збираємо коментарі і відповіді"""
    for child in children:
        if child.get("kind") != "t1":  # t1 = коментар
            continue

        parsed = parse_comment(child, post_url, post_title)
        if parsed:
            results.append(parsed)

        # Відповіді на коментар (другий рівень)
        replies = child.get("data", {}).get("replies", "")
        if isinstance(replies, dict):
            reply_children = replies.get("data", {}).get("children", [])
            flatten_comments(reply_children, post_url, post_title, results)

def main():
    # Завантажуємо пости
    try:
        df = pd.read_csv(POSTS_CSV)
    except FileNotFoundError:
        print(f"Файл {POSTS_CSV} не знайдено. Спочатку запусти reddit_parser.py")
        return

    # Вибираємо топові пости
    df_top = df[df['score'] >= MIN_SCORE].nlargest(TOP_N_POSTS, 'score')
    print(f"Аналізую {len(df_top)} постів з {len(df)} загальних...\n")

    all_comments = []

    for i, (_, post) in enumerate(df_top.iterrows()):
        post_url = post['url']
        post_title = post['title']
        score = post['score']
        comments_count = post['comments']

        print(f"[{i+1}/{len(df_top)}] {post_title[:60]}...")
        print(f"  Score: {score} | Comments: {comments_count}")

        children = get_comments(post_url)
        before = len(all_comments)
        flatten_comments(children, post_url, post_title, all_comments)
        found = len(all_comments) - before
        print(f"  Знайдено релевантних коментарів: {found}")

        time.sleep(1.5)  # пауза між запитами

    # Зберігаємо результат
    if all_comments:
        with open(COMMENTS_OUTPUT, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_comments[0].keys())
            writer.writeheader()
            writer.writerows(all_comments)

        print(f"\n{'='*50}")
        print(f"Готово! Зібрано {len(all_comments)} релевантних коментарів")
        print(f"Збережено у файл: {COMMENTS_OUTPUT}")

        # Короткий підсумок — топ коментарі
        print(f"\nТОП-5 коментарів по score:")
        top_comments = sorted(all_comments, key=lambda x: x['comment_score'], reverse=True)[:5]
        for c in top_comments:
            print(f"\n  [{c['comment_score']} upvotes] {c['post_title'][:50]}")
            print(f"  {c['comment_text'][:200]}")
    else:
        print("Релевантних коментарів не знайдено")

if __name__ == "__main__":
    main()