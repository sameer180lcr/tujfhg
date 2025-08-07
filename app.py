from flask import Flask, request, jsonify, send_file
import wikipediaapi
import requests
import yfinance as yf
import plotly.graph_objs as go
from duckduckgo_search import DDGS
from PIL import Image
import io
import tempfile
import os
import json
import arxiv
from scholarly import scholarly
import re
from bs4 import BeautifulSoup
import random
import time
import requests
from lxml_html_clean import Cleaner

app = Flask(__name__)

# Initialize APIs
wiki_wiki = wikipediaapi.Wikipedia(
    language='en',
    user_agent='interstellar-bot/1.0'
)

ddg = DDGS()

# --- API Routes ---

@app.route('/api/wikipedia', methods=['POST'])
def wikipedia_search():
    data = request.get_json()
    query = data.get('query', '')
    
    if not query:
        return jsonify({'error': 'No query provided'}), 400
    
    page = wiki_wiki.page(query)
    if page.exists():
        return jsonify({
            'title': page.title,
            'summary': page.summary,
            'url': page.fullurl
        })
    else:
        return jsonify({'error': 'Page not found'}), 404

@app.route('/api/images', methods=['POST'])
def search_images():
    data = request.get_json()
    query = data.get('query', '')
    
    if not query:
        return jsonify({'error': 'No query provided'}), 400
    
    try:
        results = ddg.images(
            keywords=query,
            region='wt-wt',
            safesearch='moderate',
            size='Large',
            type_image=None,
            layout='Tall',
            license_image='any',
            max_results=10
        )
        return jsonify(results)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stock', methods=['POST'])
def get_stock_info():
    data = request.get_json()
    symbol = data.get('symbol', '').upper()
    
    if not symbol:
        return jsonify({'error': 'No stock symbol provided'}), 400
    
    try:
        stock = yf.Ticker(symbol)
        info = stock.info
        
        if not info:
            return jsonify({'error': 'Invalid stock symbol'}), 404
            
        # Get historical data
        hist = stock.history(period="6mo")
        
        # Convert DataFrame to JSON-serializable format
        hist_data = []
        for date, row in hist.iterrows():
            hist_data.append({
                'date': date.strftime('%Y-%m-%d'),
                'open': row['Open'],
                'high': row['High'],
                'low': row['Low'],
                'close': row['Close'],
                'volume': row['Volume']
            })
        
        return jsonify({
            'info': info,
            'history': hist_data
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/tts', methods=['POST'])
def text_to_speech():
    data = request.get_json()
    text = data.get('text', '')
    
    if not text:
        return jsonify({'error': 'No text provided'}), 400
    
    try:
        tts = gTTS(text=text, lang='en')
        temp = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
        tts.save(temp.name)
        temp.close()
        
        def generate():
            with open(temp.name, 'rb') as f:
                data = f.read(1024)
                while data:
                    yield data
                    data = f.read(1024)
            os.unlink(temp.name)
            
        return app.response_class(generate(), mimetype='audio/mp3')
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Serve the main HTML file
@app.route('/')
def index():
    return app.send_static_file('interstellar_chatbot.html')

# Serve static files
@app.route('/<path:path>')
def serve_static(path):
    return app.send_static_file(path)

def get_wikipedia_summary(query, max_words=100):
    """Get a 100-word summary from Wikipedia for the given query."""
    try:
        page = wiki_wiki.page(query)
        if page.exists():
            # Get the full summary and split into sentences
            summary = page.summary
            # Split into sentences and process to get exactly max_words
            sentences = summary.split('. ')
            result = []
            word_count = 0
            
            for sentence in sentences:
                words = sentence.split()
                if word_count + len(words) <= max_words:
                    result.extend(words)
                    word_count += len(words)
                    result.append('. ')  # Add period and space after each sentence
                else:
                    remaining = max_words - word_count
                    if remaining > 0:
                        result.extend(words[:remaining])
                    break
                    
            # Join and clean up the result
            return ' '.join(result).replace(' .', '.').strip()
    except Exception as e:
        print(f"Error fetching Wikipedia data: {e}")
    return ""

def get_arxiv_summary(query, max_words=100):
    """Search arXiv and return a 100-word summary of the top result."""
    try:
        search = arxiv.Search(
            query=query,
            max_results=1,
            sort_by=arxiv.SortCriterion.Relevance
        )
        
        result = next(search.results(), None)
        if result:
            # Get the abstract and process to get exactly max_words
            abstract = result.summary
            # Split into sentences and process to get exactly max_words
            sentences = abstract.split('. ')
            result = []
            word_count = 0
            
            for sentence in sentences:
                words = sentence.split()
                if word_count + len(words) <= max_words:
                    result.extend(words)
                    word_count += len(words)
                    result.append('. ')  # Add period and space after each sentence
                else:
                    remaining = max_words - word_count
                    if remaining > 0:
                        result.extend(words[:remaining])
                    break
                    
            # Join and clean up the result
            return ' '.join(result).replace(' .', '.').strip()
    except Exception as e:
        print(f"Error fetching arXiv data: {e}")
    return ""

def get_scholar_summary(query, max_words=100):
    """Search Google Scholar and return a 100-word summary of the top result."""
    try:
        search_query = scholarly.search_pubs(query)
        result = next(search_query, None)
        
        if result and 'abstract' in result['bib']:
            abstract = result['bib']['abstract']
            # Split into sentences and process to get exactly max_words
            sentences = abstract.split('. ')
            result = []
            word_count = 0
            
            for sentence in sentences:
                words = sentence.split()
                if word_count + len(words) <= max_words:
                    result.extend(words)
                    word_count += len(words)
                    result.append('. ')  # Add period and space after each sentence
                else:
                    remaining = max_words - word_count
                    if remaining > 0:
                        result.extend(words[:remaining])
                    break
                    
            # Join and clean up the result
            return ' '.join(result).replace(' .', '.').strip()
    except Exception as e:
        print(f"Error fetching Google Scholar data: {e}")
    return ""

@app.route('/api/combined_search', methods=['POST'])
def combined_search():
    """Endpoint that combines results from Wikipedia, arXiv, and Google Scholar."""
    data = request.get_json()
    query = data.get('query', '')
    
    if not query:
        return jsonify({'error': 'No query provided'}), 400
    
    try:
        # Get data from all sources
        wiki_text = get_wikipedia_summary(query)
        arxiv_text = get_arxiv_summary(query)
        scholar_text = get_scholar_summary(query)
        
        # Combine the results
        combined = {
            'wikipedia': wiki_text,
            'arxiv': arxiv_text,
            'scholar': scholar_text,
            'combined': f"""Here's what I found about '{query}':
                        
Wikipedia: {wiki_text}

Academic Papers (arXiv): {arxiv_text}

Google Scholar: {scholar_text}"""
        }
        
        return jsonify(combined)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Create static directory and move HTML file if running directly
if __name__ == '__main__':
    # Create static directory if it doesn't exist
    os.makedirs('static', exist_ok=True)
    # Move HTML file to static directory if it's not there
    if os.path.exists('interstellar_chatbot.html') and not os.path.exists('static/interstellar_chatbot.html'):
        import shutil
        shutil.move('interstellar_chatbot.html', 'static/')
    
    # Run the app
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
