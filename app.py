import os
import logging
from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
import nltk
from file_watcher import start_watching_lyrics
from lyrics_analyzer import get_lyrics, search_lyrics, get_emotion_based_suggestions, get_trending_songs
from extensions import db
from models import Contact, Lyrics, Artist
if __name__ == "__main__":
    # Delay import to avoid circular import
    from routes import init_sample_artists
    init_sample_artists()
    
    app.run(debug=True)

# Set up logging
logging.basicConfig(level=logging.DEBUG)

# Create Flask app
app = Flask(__name__)

# Determine the database URI
db_url = os.environ.get("DATABASE_URL")
if not db_url:
    base_dir = os.path.abspath(os.path.dirname(__file__))
    db_url = 'sqlite:///' + os.path.join(base_dir, 'lyrics.db')
    logging.info(f"Using SQLite database at {db_url}")
else:
    logging.info("Using PostgreSQL database")

# Set configurations
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["LYRICS_FOLDER"] = os.path.join(os.path.dirname(__file__), "lyrics")

# Initialize extensions
db.init_app(app)

# Setup tables and background tasks
with app.app_context():
    db.create_all()
    start_watching_lyrics(app.config["LYRICS_FOLDER"], app)
    init_sample_artists()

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

@app.route('/artists')
def artists():
    all_artists = Artist.query.all()
    return render_template('artists.html', artists=[artist.to_dict() for artist in all_artists])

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

# API Routes
@app.route('/api/trending')
def api_trending():
    limit = request.args.get('limit', 10, type=int)
    trending = get_trending_songs(limit)
    return jsonify(trending)

@app.route('/api/search', methods=['GET'])
def api_search():
    query = request.args.get('q', '')
    if not query:
        return jsonify([])
    results = search_lyrics(query, app.config["LYRICS_FOLDER"])
    return jsonify(results)

@app.route('/api/artists')
def api_artists():
    try:
        artists = Artist.query.all()
        return jsonify([artist.to_dict() for artist in artists])
    except Exception as e:
        logging.error(f"Error getting artists: {str(e)}")
        return jsonify({'error': 'Failed to retrieve artists'}), 500

@app.route('/api/suggestions', methods=['POST'])
def api_suggestions():
    lyrics = request.json.get('lyrics', '')
    suggestions = get_emotion_based_suggestions(lyrics, app.config["LYRICS_FOLDER"])
    return jsonify(suggestions)

@app.route('/api/contact', methods=['POST'])
def api_contact():
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        required_fields = ['name', 'email', 'message']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({'error': f'Missing required field: {field}'}), 400

        contact = Contact(name=data['name'], email=data['email'], message=data['message'])
        db.session.add(contact)
        db.session.commit()

        logging.info(f"New contact form submission from {data['name']} ({data['email']})")
        return jsonify({'success': True})

    except Exception as e:
        logging.error(f"Error processing contact form: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to process contact form'}), 500

@app.route('/api/submit_contact', methods=['POST'])
def submit_contact():
    return api_contact()

@app.route('/api/stats')
def api_stats():
    try:
        lyrics_count = Lyrics.query.count()
        artists_count = Artist.query.count()
        views_count = db.session.query(db.func.sum(Lyrics.views)).scalar() or 0

        return jsonify({
            'lyrics_count': lyrics_count,
            'artists_count': artists_count,
            'views_count': int(views_count)
        })
    except Exception as e:
        logging.error(f"Error getting stats: {str(e)}")
        return jsonify({'error': 'Failed to retrieve stats'}), 500

@app.errorhandler(404)
def page_not_found(e):
    return render_template('index.html'), 404

@app.errorhandler(500)
def server_error(e):
    logging.error(f"Server error: {str(e)}")
    return jsonify({'error': 'Internal server error'}), 500

# Run the app
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
