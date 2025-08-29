from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
import yfinance as yf
import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer
import time

# ensure vader is available
try:
    nltk.data.find('sentiment/vader_lexicon')
except LookupError:
    nltk.download('vader_lexicon')

app = Flask(__name__)

sia = SentimentIntensityAnalyzer()

NEWSAPI_URL = "https://newsapi.org/v2/everything"


def get_headlines_from_newsapi(api_key, ticker, limit=5):
    params = {
        'q': ticker,
        'language': 'en',
        'pageSize': limit,
        'sortBy': 'publishedAt',
    }
    headers = {'Authorization': api_key} if api_key else {}
    try:
        r = requests.get(NEWSAPI_URL, params=params, timeout=10, headers=headers)
        r.raise_for_status()
        data = r.json()
        articles = []
        for a in data.get('articles', []):
            title = a.get('title') or ''
            desc = a.get('description') or ''
            articles.append((title, desc))
        return articles
    except Exception:
        return []


def get_headlines_from_yfinance(ticker, limit=5):
    try:
        t = yf.Ticker(ticker)
        news = t.news
        articles = []
        for item in news[:limit]:
            title = item.get('title') or ''
            summary = item.get('summary') or ''
            articles.append((title, summary))
        return articles
    except Exception:
        return []


def scrape_yahoo_finance(ticker, limit=5):
    url = f'https://finance.yahoo.com/quote/{ticker}/news'
    try:
        r = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
        r.raise_for_status()
        soup = BeautifulSoup(r.text, 'html.parser')
        articles = []
        # Yahoo uses h3 tags in the news list
        for h in soup.select('h3'):
            text = h.get_text(strip=True)
            if text:
                articles.append((text, ''))
            if len(articles) >= limit:
                break
        return articles
    except Exception:
        return []


def analyze_sentiment(texts):
    # texts: list of strings
    results = []
    for t in texts:
        score = sia.polarity_scores(t)['compound']
        if score >= 0.05:
            label = 'Positive'
        elif score <= -0.05:
            label = 'Negative'
        else:
            label = 'Neutral'
        results.append({'text': t, 'score': score, 'label': label})
    return results


def aggregate_article_sentiments(articles):
    # articles: list of (title, desc)
    texts = [ (t + ' ' + d).strip() for t, d in articles if (t or d) ]
    if not texts:
        return {'avg_compound': None, 'counts': {'Positive':0,'Neutral':0,'Negative':0}, 'articles': []}
    analyzed = analyze_sentiment(texts)
    total = 0.0
    counts = {'Positive':0,'Neutral':0,'Negative':0}
    for a in analyzed:
        total += a['score']
        counts[a['label']] += 1
    avg = total / len(analyzed)
    return {'avg_compound': avg, 'counts': counts, 'articles': analyzed}

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/index2')
def index2():
    return render_template('index2.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    data = request.json or {}
    tickers_raw = data.get('tickers', '')
    api_key = data.get('newsapi_key', '').strip()
    limit = int(data.get('limit', 5))

    tickers = [t.strip().upper() for t in tickers_raw.split(',') if t.strip()]
    out = {}
    for tk in tickers:
        # 1) try NewsAPI if key provided
        articles = []
        if api_key:
            articles = get_headlines_from_newsapi(api_key, tk, limit=limit)
        # 2) try yfinance
        if not articles:
            articles = get_headlines_from_yfinance(tk, limit=limit)
        # 3) fallback to scraping
        if not articles:
            articles = scrape_yahoo_finance(tk, limit=limit)

        agg = aggregate_article_sentiments(articles)
        out[tk] = agg
        # small sleep to be polite when scraping/making many requests
        time.sleep(0.2)

    return jsonify({'status':'ok', 'results': out})


if __name__ == '__main__':
    app.run(debug=True, port=5000)