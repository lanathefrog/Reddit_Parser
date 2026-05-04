import pandas as pd
import re
from collections import defaultdict

POSTS_CSV = "reddit_results.csv"
COMMENTS_CSV = "reddit_comments.csv"
OUTPUT = "segments_raw.csv"

# --- Сегменти і їх маркери ---
SEGMENTS = {
    "K-12 / школяр": [
        "high school", "highschool", "secondary school", "gcse", "a-level",
        "a level", "sat ", "act ", "college application", "underclassman",
        "sophomore", "freshman", "junior year", "senior year", "grade ",
        "homework", "my teacher", "my class", "my professor assigned"
    ],
    "Студент університету": [
        "university", "college student", "undergrad", "undergraduate",
        "semester", "finals", "midterm", "gpa", "major in", "studying for exam",
        "my professor", "lecture", "med school", "law school", "premed",
        "pre-med", "engineering student", "cs student", "bio student"
    ],
    "Студент з високими ставками": [
        "premed", "pre-med", "med school", "mcat", "usmle", "lsat",
        "bar exam", "cpa exam", "board exam", "licensing exam",
        "medical student", "law student", "residency", "anatomy",
        "organic chemistry", "orgo", "biochem"
    ],
    "Self-taught / кар'єрна зміна": [
        "self-taught", "self taught", "career change", "career switch",
        "bootcamp", "teaching myself", "learning on my own", "no degree",
        "switched career", "left my job", "quit my job to learn",
        "industry switch", "upskilling", "reskilling", "learning to code",
        "learning programming"
    ],
    "Lifelong learner / дорослий": [
        "lifelong learner", "learning after work", "30 years old",
        "in my 30s", "in my 40s", "adult learner", "learning in my free time",
        "hobby learning", "learning for fun", "personal development",
        "self improvement", "after work", "side project", "autodidact"
    ],
    "Вчитель / викладач": [
        "i'm a teacher", "i am a teacher", "as a teacher", "my students",
        "i teach", "professor here", "i'm a professor", "educator",
        "i work in education", "classroom", "curriculum", "my class of"
    ],
}

# --- Додаткові сигнали для болей і willingness to pay ---
WTP_SIGNALS = [
    "worth it", "paying for", "subscription", "i pay", "spent money",
    "too expensive", "can't afford", "free alternative", "lifetime deal",
    "student discount", "worth the money", "waste of money"
]

OUTCOME_WORDS = [
    "exam", "test", "grade", "gpa", "passed", "failed", "score",
    "certification", "degree", "job", "interview", "promotion"
]

def detect_segments(text):
    text_lower = text.lower()
    found = []
    for segment, markers in SEGMENTS.items():
        if any(marker in text_lower for marker in markers):
            found.append(segment)
    return found if found else ["невизначений"]

def has_signal(text, signals):
    text_lower = text.lower()
    return any(s in text_lower for s in signals)

def extract_context(text, keyword, window=80):
    """Витягти контекст навколо ключового слова"""
    idx = text.lower().find(keyword.lower())
    if idx == -1:
        return ""
    start = max(0, idx - window)
    end = min(len(text), idx + len(keyword) + window)
    return "..." + text[start:end].strip() + "..."

def main():
    results = []

    # Завантажуємо пости
    try:
        posts = pd.read_csv(POSTS_CSV)
        posts['text'] = posts['text'].fillna('')
        posts['title'] = posts['title'].fillna('')
        posts['source'] = 'post'
        posts['content'] = posts['title'] + " " + posts['text']
        posts['score_col'] = posts['score']
        print(f"Постів: {len(posts)}")
    except FileNotFoundError:
        print(f"Не знайдено {POSTS_CSV}")
        posts = pd.DataFrame()

    # Завантажуємо коментарі
    try:
        comments = pd.read_csv(COMMENTS_CSV)
        comments['comment_text'] = comments['comment_text'].fillna('')
        comments['source'] = 'comment'
        comments['content'] = comments['comment_text']
        comments['score_col'] = comments['comment_score']
        print(f"Коментарів: {len(comments)}")
    except FileNotFoundError:
        print(f"Не знайдено {COMMENTS_CSV}")
        comments = pd.DataFrame()

    # Обробляємо всі тексти
    all_data = []
    if not posts.empty:
        for _, r in posts.iterrows():
            all_data.append({
                'source': 'post',
                'content': r['content'],
                'score': r['score_col'],
                'url': r.get('url', ''),
                'title': r.get('title', '')
            })

    if not comments.empty:
        for _, r in comments.iterrows():
            all_data.append({
                'source': 'comment',
                'content': r['content'],
                'score': r['score_col'],
                'url': r.get('post_url', ''),
                'title': r.get('post_title', '')
            })

    print(f"\nОбробляємо {len(all_data)} текстів...")

    segment_stats = defaultdict(lambda: {
        'count': 0,
        'total_score': 0,
        'wtp_signals': 0,
        'outcome_focus': 0,
        'examples': []
    })

    for item in all_data:
        text = item['content']
        segments = detect_segments(text)

        for seg in segments:
            segment_stats[seg]['count'] += 1
            segment_stats[seg]['total_score'] += item['score']

            if has_signal(text, WTP_SIGNALS):
                segment_stats[seg]['wtp_signals'] += 1

            if has_signal(text, OUTCOME_WORDS):
                segment_stats[seg]['outcome_focus'] += 1

            # Зберігаємо до 5 прикладів на сегмент
            if len(segment_stats[seg]['examples']) < 5:
                segment_stats[seg]['examples'].append({
                    'source': item['source'],
                    'title': item['title'][:80],
                    'snippet': text[:200],
                    'score': item['score']
                })

        # Для CSV — рядок на кожен сегмент
        for seg in segments:
            results.append({
                'segment': seg,
                'source': item['source'],
                'score': item['score'],
                'wtp_signal': has_signal(text, WTP_SIGNALS),
                'outcome_focus': has_signal(text, OUTCOME_WORDS),
                'title': item['title'][:100],
                'snippet': text[:300],
                'url': item['url']
            })

    # Зберігаємо CSV
    df_out = pd.DataFrame(results)
    df_out.to_csv(OUTPUT, index=False, encoding='utf-8')

    # Підсумок у консоль
    print(f"\n{'='*55}")
    print(f"{'СЕГМЕНТ':<35} {'К-сть':>6} {'Avg score':>9} {'WTP%':>6} {'Out%':>6}")
    print(f"{'='*55}")

    for seg, stats in sorted(segment_stats.items(), key=lambda x: -x[1]['count']):
        count = stats['count']
        avg_score = stats['total_score'] / count if count else 0
        wtp_pct = round(stats['wtp_signals'] / count * 100) if count else 0
        out_pct = round(stats['outcome_focus'] / count * 100) if count else 0
        print(f"{seg:<35} {count:>6} {avg_score:>9.0f} {wtp_pct:>5}% {out_pct:>5}%")

    print(f"\nДетальний CSV збережено: {OUTPUT}")
    print(f"\n--- Приклади по сегментах ---")
    for seg, stats in sorted(segment_stats.items(), key=lambda x: -x[1]['count']):
        if seg == "невизначений":
            continue
        print(f"\n[{seg}]")
        for ex in stats['examples'][:2]:
            print(f"  [{ex['score']} pts] {ex['title']}")

if __name__ == "__main__":
    main()