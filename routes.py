import os
import json
import logging
from flask import render_template, request, jsonify, send_from_directory
from app import app, db
from models import Lyrics, Artist, Contact
from lyrics_analyzer import (
    search_lyrics, get_lyrics_content, increment_view_count,
    find_similar_songs, get_trending_songs, get_recent_songs
)

# Configure logging
logger = logging.getLogger(__name__)



@app.route('/')
def index():
    """Render the main page"""
    return render_template('index.html')

@app.route('/api/trending')
def api_trending():
    """Get trending songs"""
    limit = request.args.get('limit', 10, type=int)
    trending = get_trending_songs(limit)
    return jsonify(trending)

@app.route('/api/recent')
def api_recent():
    """Get recently added songs"""
    limit = request.args.get('limit', 10, type=int)
    recent = get_recent_songs(limit)
    return jsonify(recent)

@app.route('/api/search')
def api_search():
    """Search for lyrics"""
    query = request.args.get('q', '')
    if not query:
        return jsonify([])
    
    results = search_lyrics(query)
    return jsonify(results)

@app.route('/api/lyrics/<int:lyrics_id>')
def api_get_lyrics(lyrics_id):
    """Get lyrics details and content"""
    try:
        lyrics = Lyrics.query.get_or_404(lyrics_id)
        lyrics_content = get_lyrics_content(lyrics.filename)
        
        # Increment view count
        increment_view_count(lyrics_id)
        
        # Get similar songs
        similar = find_similar_songs(lyrics.emotions.split(',')[0], exclude_id=lyrics_id)
        
        return jsonify({
            'metadata': lyrics.to_dict(),
            'content': lyrics_content,
            'similar': similar
        })
    except Exception as e:
        logger.error(f"Error getting lyrics: {str(e)}")
        return jsonify({'error': 'Failed to retrieve lyrics'}), 500

@app.route('/api/artists')
def api_artists():
    """Get all artists"""
    try:
        artists = Artist.query.all()
        return jsonify([artist.to_dict() for artist in artists])
    except Exception as e:
        logger.error(f"Error getting artists: {str(e)}")
        return jsonify({'error': 'Failed to retrieve artists'}), 500

@app.route('/api/contact', methods=['POST'])
def api_contact():
    """Handle contact form submissions"""
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Validate required fields
        required_fields = ['name', 'email', 'message']
        for field in required_fields:
            if field not in data or not data[field].strip():
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Create and save contact entry
        contact = Contact(
            name=data['name'],
            email=data['email'],
            message=data['message']
        )
        
        db.session.add(contact)
        db.session.commit()
        
        logger.info(f"New contact form submission from {data['name']} ({data['email']})")
        return jsonify({'success': True})
    
    except Exception as e:
        logger.error(f"Error processing contact form: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to process contact form'}), 500

@app.route('/api/stats')
def api_stats():
    """Get site statistics"""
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
        logger.error(f"Error getting stats: {str(e)}")
        return jsonify({'error': 'Failed to retrieve stats'}), 500

@app.errorhandler(404)
def page_not_found(e):
    """Handle 404 errors"""
    return render_template('index.html'), 404

@app.errorhandler(500)
def server_error(e):
    """Handle 500 errors"""
    logger.error(f"Server error: {str(e)}")
    return jsonify({'error': 'Internal server error'}), 500
