import os
import re
import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
import logging
import random

# Initialize NLTK components
try:
    nltk.data.find('tokenizers/punkt')
    nltk.data.find('corpora/stopwords')
    nltk.data.find('sentiment/vader_lexicon.zip')
except LookupError:
    nltk.download('punkt')
    nltk.download('stopwords')
    nltk.download('vader_lexicon')

sentiment_analyzer = SentimentIntensityAnalyzer()
stop_words = set(stopwords.words('english'))

def parse_lyrics_file(filepath):
    """Parse a lyrics file and extract metadata and content."""
    try:
        with open(filepath, 'r', encoding='utf-8') as file:
            content = file.read()
            
        # Extract metadata (assuming first few lines might contain title and artist)
        lines = content.split('\n')
        title = "Unknown Title"
        artist = "Unknown Artist"
        
        # Try to parse title and artist from the filename or content
        filename = os.path.basename(filepath)
        filename_parts = os.path.splitext(filename)[0].split(' - ')
        
        if len(filename_parts) >= 2:
            artist = filename_parts[0].strip()
            title = filename_parts[1].strip()
        elif len(lines) > 0 and ':' in lines[0]:
            # Try to extract from first line if it has a colon
            parts = lines[0].split(':', 1)
            if parts[0].lower().strip() in ['title', 'song']:
                title = parts[1].strip()
                content = '\n'.join(lines[1:])
            
        # If second line contains artist info
        if len(lines) > 1 and ':' in lines[1]:
            parts = lines[1].split(':', 1)
            if parts[0].lower().strip() in ['artist', 'by']:
                artist = parts[1].strip()
                if len(lines) > 2:
                    content = '\n'.join(lines[2:])
        
        # Calculate sentiment
        sentiment_score = get_sentiment_score(content)
        
        return {
            'filename': filename,
            'title': title,
            'artist': artist,
            'content': content,
            'sentiment_score': sentiment_score
        }
    except Exception as e:
        logging.error(f"Error parsing lyrics file {filepath}: {str(e)}")
        return None

def get_lyrics(filename, lyrics_folder):
    """Get lyrics content from a file."""
    filepath = os.path.join(lyrics_folder, filename)
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as file:
            return file.read()
    return None

def search_lyrics(query, lyrics_folder):
    """Search lyrics files for the given query."""
    results = []
    
    try:
        if not query or not os.path.exists(lyrics_folder):
            logging.warning(f"Invalid search parameters: query='{query}', lyrics_folder='{lyrics_folder}'")
            return results
        
        query = query.lower()
        
        for filename in os.listdir(lyrics_folder):
            if filename.endswith('.txt'):
                try:
                    filepath = os.path.join(lyrics_folder, filename)
                    lyrics_data = parse_lyrics_file(filepath)
                    
                    if lyrics_data:
                        # Check if query appears in title, artist, or lyrics content
                        if (query in lyrics_data['title'].lower() or 
                            query in lyrics_data['artist'].lower() or 
                            query in lyrics_data['content'].lower()):
                            results.append(lyrics_data)
                except Exception as e:
                    logging.error(f"Error processing file {filename} during search: {str(e)}")
    except Exception as e:
        logging.error(f"Error during lyrics search: {str(e)}")
    
    return results

def get_sentiment_score(text):
    """Calculate sentiment score for the given text."""
    sentiment = sentiment_analyzer.polarity_scores(text)
    return sentiment['compound']

def get_keywords(text, num_keywords=10):
    """Extract important keywords from text."""
    tokens = word_tokenize(text.lower())
    filtered_tokens = [token for token in tokens if token.isalnum() and token not in stop_words]
    
    # Get frequency distribution
    freq_dist = nltk.FreqDist(filtered_tokens)
    return [word for word, _ in freq_dist.most_common(num_keywords)]

def get_emotion_based_suggestions(lyrics_content, lyrics_folder, max_suggestions=5):
    """Get song suggestions based on emotional similarity."""
    suggestions = []
    
    try:
        if not lyrics_content or not os.path.exists(lyrics_folder):
            logging.warning(f"Invalid parameters for emotion suggestions: content length={len(lyrics_content) if lyrics_content else 0}, folder={lyrics_folder}")
            return suggestions
        
        # Get sentiment score for the input lyrics
        input_sentiment = get_sentiment_score(lyrics_content)
        input_keywords = set(get_keywords(lyrics_content))
        logging.debug(f"Input sentiment: {input_sentiment}, keywords: {input_keywords}")
        
        for filename in os.listdir(lyrics_folder):
            if filename.endswith('.txt'):
                try:
                    filepath = os.path.join(lyrics_folder, filename)
                    lyrics_data = parse_lyrics_file(filepath)
                    
                    if lyrics_data and lyrics_data['content'] != lyrics_content:
                        # Calculate sentiment difference
                        sentiment_diff = abs(lyrics_data['sentiment_score'] - input_sentiment)
                        
                        # Calculate keyword overlap
                        suggestion_keywords = set(get_keywords(lyrics_data['content']))
                        keyword_overlap = len(input_keywords.intersection(suggestion_keywords))
                        
                        # Score is a combination of sentiment similarity and keyword overlap
                        score = (1 - sentiment_diff) + (keyword_overlap / 10)
                        
                        suggestions.append({
                            'filename': lyrics_data['filename'],
                            'title': lyrics_data['title'],
                            'artist': lyrics_data['artist'],
                            'score': score,
                            'sentiment_score': lyrics_data['sentiment_score']
                        })
                except Exception as e:
                    logging.error(f"Error processing file {filename} for suggestions: {str(e)}")
        
        # Sort by score and return top suggestions
        suggestions.sort(key=lambda x: x['score'], reverse=True)
        return suggestions[:max_suggestions]
    except Exception as e:
        logging.error(f"Error generating emotion-based suggestions: {str(e)}")
        return suggestions

def get_trending_songs(lyrics_folder, count=10):
    """Get a list of trending songs (for demonstration, just returns random songs)."""
    all_songs = []
    
    for filename in os.listdir(lyrics_folder):
        if filename.endswith('.txt'):
            filepath = os.path.join(lyrics_folder, filename)
            lyrics_data = parse_lyrics_file(filepath)
            
            if lyrics_data:
                all_songs.append({
                    'filename': lyrics_data['filename'],
                    'title': lyrics_data['title'],
                    'artist': lyrics_data['artist']
                })
    
    # If we have more songs than requested count, return a random selection
    if len(all_songs) > count:
        return random.sample(all_songs, count)
    return all_songs

def get_artists(lyrics_folder):
    """Get a list of all artists with their songs."""
    artists = {}
    
    for filename in os.listdir(lyrics_folder):
        if filename.endswith('.txt'):
            filepath = os.path.join(lyrics_folder, filename)
            lyrics_data = parse_lyrics_file(filepath)
            
            if lyrics_data:
                artist = lyrics_data['artist']
                if artist not in artists:
                    artists[artist] = []
                
                artists[artist].append({
                    'filename': lyrics_data['filename'],
                    'title': lyrics_data['title']
                })
    
    # Convert to list of artist objects
    result = []
    for artist_name, songs in artists.items():
        result.append({
            'name': artist_name,
            'songs': songs,
            'song_count': len(songs)
        })
    
    # Sort by number of songs (most songs first)
    result.sort(key=lambda x: x['song_count'], reverse=True)
    return result
