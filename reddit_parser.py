import requests
import csv
import time
import json
from datetime import datetime

# --- Налаштування ---
SUBREDDITS = ["studying", "GetStudying", "Notion", "learnprogramming", "selfimprovement"]
KEYWORDS = ["quizlet", "anki", "notion", "study app", "flashcard", "lms", "learning tool", "study tool"]
OUTPUT_FILE = "reddit_results.csv"
POSTS_PER_SEARCH = 25  # максимум 100, але 25 надійніше

HEADERS = {"User-Agent": "market-research-script/1.0"}

def search_subreddit(subreddit, keyword, limit=25):
    url = f"https://www.reddit.com/r/{subreddit}/search.json"
    params = {
        "q": keyword,
        "restrict_sr": True,  # тільки в цьому сабреддіті
        "sort": "relevance",
        "limit": limit,
        "t": "year"           # за останній рік
    }
    try:
        response = requests.get(url, headers=HEADERS, params=params, timeout=10)
        if response.status_code == 200:
            return response.json()["data"]["children"]
        else:
            print(f"  Помилка {response.status_code} для r/{subreddit} + '{keyword}'")
            return []
    except Exception as e:
        print(f"  Виняток: {e}")
        return []

def parse_post(post_data, subreddit, keyword):
    p = post_data["data"]
    return {
        "subreddit": subreddit,
        "keyword": keyword,
        "title": p.get("title", ""),
        "text": p.get("selftext", "")[:500],  # перші 500 символів тексту
        "score": p.get("score", 0),
        "comments": p.get("num_comments", 0),
        "url": "https://reddit.com" + p.get("permalink", ""),
        "date": datetime.utcfromtimestamp(p.get("created_utc", 0)).strftime("%Y-%m-%d"),
        "author": p.get("author", "")
    }

def main():
    all_posts = []
    seen_urls = set()  # щоб не дублювати пости

    for subreddit in SUBREDDITS:
        for keyword in KEYWORDS:
            print(f"Шукаю: r/{subreddit} | '{keyword}'...")
            posts = search_subreddit(subreddit, keyword, POSTS_PER_SEARCH)

            for post in posts:
                parsed = parse_post(post, subreddit, keyword)
                if parsed["url"] not in seen_urls:
                    seen_urls.add(parsed["url"])
                    all_posts.append(parsed)

            time.sleep(1)  # пауза щоб не забанили

    # Зберегти у CSV
    if all_posts:
        with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_posts[0].keys())
            writer.writeheader()
            writer.writerows(all_posts)
        print(f"\nГотово! Знайдено {len(all_posts)} унікальних постів")
        print(f"Збережено у файл: {OUTPUT_FILE}")
    else:
        print("Нічого не знайдено")

if __name__ == "__main__":
    main()