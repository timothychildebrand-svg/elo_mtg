from flask import Flask, render_template, request, jsonify
import sqlite3

app = Flask(__name__)
DB_FILE = 'elo_rankings.db'


# --- 1. Your Elo & Database Functions ---
def expected_score(rating_a, rating_b):
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def update_match_result(winner_name, loser_name, k=32):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Get current ratings
    cursor.execute("SELECT rating FROM cards WHERE name = ?", (winner_name,))
    rating_winner = cursor.fetchone()[0]
    cursor.execute("SELECT rating FROM cards WHERE name = ?", (loser_name,))
    rating_loser = cursor.fetchone()[0]

    # Calculate new ratings (winner gets score of 1)
    expected_winner = expected_score(rating_winner, rating_loser)
    new_rating_winner = rating_winner + k * (1 - expected_winner)

    expected_loser = expected_score(rating_loser, rating_winner)
    new_rating_loser = rating_loser + k * (0 - expected_loser)

    # Save back to DB
    cursor.execute("UPDATE cards SET rating = ? WHERE name = ?", (new_rating_winner, winner_name))
    cursor.execute("UPDATE cards SET rating = ? WHERE name = ?", (new_rating_loser, loser_name))

    conn.commit()
    conn.close()


def get_two_random_cards():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # This grabs 50 cards with the lowest match counts, then shuffles them
    # and picks 2. This prevents the same two cards from being stuck together.
    cursor.execute('''
        SELECT name, rating FROM (
            SELECT name, rating FROM cards 
            ORDER BY matches_played ASC 
            LIMIT 50
        ) ORDER BY RANDOM() LIMIT 2
    ''')

    matchup = cursor.fetchall()
    conn.close()
    return matchup


# --- 2. Flask Web Routes ---

# Route 1: Load the main page
@app.route('/')
def index():
    cards = get_two_random_cards()
    # We pass the cards to the HTML template so it can display them
    return render_template('index.html', card_a=cards[0], card_b=cards[1])


# Route 2: Handle the vote sent from JavaScript
@app.route('/vote', methods=['POST'])
def vote():
    data = request.json
    winner = data['winner']
    loser = data['loser']

    # Run the Elo math and update the database
    update_match_result(winner, loser)

    # Grab two new cards for the next round
    new_cards = get_two_random_cards()

    # Send the new cards back to the webpage so it can update without refreshing
    return jsonify({
        'card_a': {'name': new_cards[0][0], 'rating': round(new_cards[0][1])},
        'card_b': {'name': new_cards[1][0], 'rating': round(new_cards[1][1])}
    })

# Add this right below your get_two_random_cards() function
def get_top_cards(limit=100):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # ORDER BY rating DESC sorts from highest to lowest
    cursor.execute("SELECT name, rating FROM cards ORDER BY rating DESC LIMIT ?", (limit,))
    top_cards = cursor.fetchall()
    conn.close()
    return top_cards

# Add this right below your @app.route('/') index route
@app.route('/leaderboard')
def leaderboard():
    # Fetch the top 100 cards from the database
    top_100 = get_top_cards(100)
    # Send them to a new HTML template
    return render_template('leaderboard.html', cards=top_100)

@app.route('/skip', methods=['GET'])
def skip():
    new_cards = get_two_random_cards()
    return jsonify({
        'card_a': {'name': new_cards[0][0], 'rating': round(new_cards[0][1])},
        'card_b': {'name': new_cards[1][0], 'rating': round(new_cards[1][1])}
    })

if __name__ == '__main__':
    # This runs the local server
    app.run(debug=True)