import os
import logging
import sys
from flask import Flask, render_template, request, jsonify, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix
import nltk
from file_watcher import start_watching_lyrics
from lyrics_analyzer import get_lyrics, search_lyrics, get_emotion_based_suggestions, get_trending_songs, get_artists

# Set up logging
logging.basicConfig(level=logging.DEBUG)

# Download required NLTK data - ensuring we have all needed resources
try:
    # Force download all required NLTK data packages regardless of whether they appear to exist
    print("Downloading NLTK data packages...")
    nltk.download('punkt', quiet=False)
    nltk.download('stopwords', quiet=False)
    nltk.download('vader_lexicon', quiet=False)
    # Check that downloads were successful
    nltk.data.find('tokenizers/punkt')
    nltk.data.find('corpora/stopwords')
    nltk.data.find('sentiment/vader_lexicon')
    print("NLTK data packages successfully downloaded and verified.")
except Exception as e:
    print(f"Error downloading NLTK data: {str(e)}")
    logging.error(f"Error downloading NLTK data: {str(e)}")

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "development_secret_key")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Configure the database
# Use PostgreSQL if DATABASE_URL is available, otherwise fallback to SQLite for local development
db_url = os.environ.get("DATABASE_URL")
if not db_url:
    # For local development in VS Code, use SQLite
    base_dir = os.path.abspath(os.path.dirname(__file__))
    db_url = 'sqlite:///' + os.path.join(base_dir, 'lyrics.db')
    logging.info(f"Using SQLite database at {db_url}")
else:
    logging.info("Using PostgreSQL database")

app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Lyrics folder
app.config["LYRICS_FOLDER"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lyrics")
os.makedirs(app.config["LYRICS_FOLDER"], exist_ok=True)

# Initialize the app with the extension
db.init_app(app)

with app.app_context():
    # Import models
    from models import Contact, Lyric
    
    # Create tables
    db.create_all()
    
    # Start the file watcher
    start_watching_lyrics(app.config["LYRICS_FOLDER"], app)

# Routes
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/search')
def search():
    query = request.args.get('q', '')
    results = []
    suggestions = []
    
    if query:
        results = search_lyrics(query, app.config["LYRICS_FOLDER"])
        if results:
            suggestions = get_emotion_based_suggestions(results[0]['content'], app.config["LYRICS_FOLDER"])
    
    return render_template('search.html', query=query, results=results, suggestions=suggestions)

@app.route('/lyrics/<filename>')
def lyrics(filename):
    content = get_lyrics(filename, app.config["LYRICS_FOLDER"])
    if content:
        return jsonify({"lyrics": content})
    return jsonify({"error": "Lyrics not found"}), 404

@app.route('/trending')
def trending():
    trending_songs = get_trending_songs(app.config["LYRICS_FOLDER"])
    return render_template('trending.html', trending_songs=trending_songs)

@app.route('/artists')
def artists():
    all_artists = get_artists(app.config["LYRICS_FOLDER"])
    return render_template('artists.html', artists=all_artists)

@app.route('/team')
def team():
    return render_template('team.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    message = None
    
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        message_content = request.form.get('message')
        
        if name and email and message_content:
            new_contact = Contact(name=name, email=email, message=message_content)
            db.session.add(new_contact)
            db.session.commit()
            message = "Your message has been sent successfully!"
        else:
            message = "Please fill all required fields."
    
    return render_template('contact.html', message=message)

@app.route('/api/search', methods=['GET'])
def api_search():
    query = request.args.get('q', '')
    results = search_lyrics(query, app.config["LYRICS_FOLDER"])
    return jsonify(results)

@app.route('/api/suggestions', methods=['POST'])
def api_suggestions():
    lyrics = request.json.get('lyrics', '')
    suggestions = get_emotion_based_suggestions(lyrics, app.config["LYRICS_FOLDER"])
    return jsonify(suggestions)

@app.route('/api/submit_contact', methods=['POST'])
def submit_contact():
    data = request.json
    if data and 'name' in data and 'email' in data and 'message' in data:
        try:
            new_contact = Contact(name=data['name'], email=data['email'], message=data['message'])
            db.session.add(new_contact)
            db.session.commit()
            return jsonify({"success": True, "message": "Contact form submitted successfully"})
        except Exception as e:
            logging.error(f"Error saving contact form: {str(e)}")
            return jsonify({"success": False, "message": "Error saving contact form"}), 500
    return jsonify({"success": False, "message": "Missing required fields"}), 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
