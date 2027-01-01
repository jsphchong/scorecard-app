from flask import Flask, render_template, abort, request, jsonify, redirect, url_for

import db

app = Flask(__name__)

MATCHES = [
    ("Peyton/Eric", "Tim Hu/Dylan"),
    ("Stephen/Nathan", "Derek/Amy"),
    ("Anthony/Tim Do", "Leu/Chow"),
    ("Deadshot/Kalim", "Chet/JHC")
]

COURSE = {
    "name": "Watters Creek - Players Course",
    "par": [3, 3, 3, 3, 4, 4, 3, 3, 4],
    "yardages": {
        "white_tees": [170, 104, 68, 137, 300, 279, 114, 150, 376],
        "red_tees": [111, 81, 68, 104, 236, 241, 90, 116, 340]
    }
}

# Listed red, blue, red, blue so that each team gets its own column on /round2
ROUND2_GROUPS = [
    {"team": "red", "name": "Red/White Group 1",
     "players": "Peyton, Eric, Stephen, Nathan"},
    {"team": "blue", "name": "Blue/Black Group 1",
     "players": "Derek, Amy, Tim Hu, Dylan"},
    {"team": "red", "name": "Red/White Group 2",
     "players": "Anthony, Tim Do, Deadshot, Kalim"},
    {"team": "blue", "name": "Blue/Black Group 2",
     "players": "Chet, JHC, Andrew Leu, Andrew Chow"}
]

@app.route("/")
def index():
    return render_template(
        "index.html",
        red_score=0,
        blue_score=0,
        matches=MATCHES
    )

@app.route("/round1")
def round1():
    return render_template(
        "round1.html",
        matches=MATCHES
    )

@app.route("/round1/closest-to-pin", methods=["GET", "POST"])
def ctp():
    players = sorted({
        player.strip()
        for match in MATCHES
        for pair in match
        for player in pair.split("/")
    })

    if request.method == "POST":
        player = request.form.get("player")
        feet = request.form.get("feet", type=int)
        inches = request.form.get("inches", type=int)

        if (
            player not in players
            or feet is None
            or inches is None
            or feet < 0
            or not 0 <= inches <= 11
        ):
            abort(400)

        db.save_ctp_distance(player, feet * 12 + inches)

        return redirect(url_for("ctp"))

    return render_template(
        "closest_to_pin.html",
        players=players,
        leaderboard=db.get_ctp_leaderboard()
    )

def calculate_totals():
    cards = {}
    for row in db.all_scores():
        card = cards.setdefault((row.round, row.card_id), {"red": {}, "blue": {}})
        card[row.team][row.hole] = row.strokes

    totals = {"red": 0, "blue": 0}
    for (round_number, _), card in cards.items():
        if round_number == 1:
            # Match play: a point for each hole where one team took fewer strokes
            for hole in card["red"].keys() & card["blue"].keys():
                if card["red"][hole] < card["blue"][hole]:
                    totals["red"] += 1
                elif card["blue"][hole] < card["red"][hole]:
                    totals["blue"] += 1
        else:
            # +1 point per stroke under par, -1 per stroke over
            for team, holes in card.items():
                totals[team] += sum(
                    COURSE["par"][hole] - strokes for hole, strokes in holes.items())
    return totals

@app.route("/api/scoreboard")
def get_scoreboard():
    return jsonify(calculate_totals())

@app.route("/api/scores/<int:round_number>/<int:card_id>", methods=["POST"])
def save_score(round_number, card_id):
    card_count = {1: len(MATCHES), 2: len(ROUND2_GROUPS)}.get(round_number, 0)
    if not 1 <= card_id <= card_count:
        return jsonify({"error": "Invalid scorecard"}), 404

    data = request.get_json(silent=True) or {}
    team, hole, strokes = data.get("team"), data.get("hole"), data.get("strokes")

    teams = ("red", "blue") if round_number == 1 else (ROUND2_GROUPS[card_id - 1]["team"],)
    if team not in teams or type(hole) is not int or not 0 <= hole < len(COURSE["par"]):
        return jsonify({"error": "Invalid team or hole"}), 400

    if strokes is not None:
        # Round 1 allows at most par + 3; round 2 has no upper limit
        highest = COURSE["par"][hole] + 3 if round_number == 1 else 99
        if type(strokes) is not int or not 1 <= strokes <= highest:
            return jsonify({"error": "Invalid score"}), 400

    db.save_score(round_number, card_id, team, hole, strokes)
    return jsonify({"success": True})

# Testing only: remove this route and its home page button before the tournament
@app.route("/api/clear", methods=["POST"])
def clear_database():
    db.clear_scores()
    return jsonify({"success": True})

# Stop browsers showing an old copy of a scorecard, e.g. after pressing Back
@app.after_request
def disable_caching(response):
    if response.mimetype == "text/html":
        response.headers["Cache-Control"] = "no-store"
    return response

@app.route("/round2")
def round2():
    return render_template(
        "round2.html",
        groups=ROUND2_GROUPS
    )

@app.route("/round2/group/<int:group_id>")
def round2_group(group_id):
    if not 1 <= group_id <= len(ROUND2_GROUPS):
        abort(404)

    return render_template(
        "round2_scorecard.html",
        group_id=group_id,
        group=ROUND2_GROUPS[group_id - 1],
        course=COURSE,
        saved=db.card_scores(2, group_id, len(COURSE["par"]))
    )

@app.route("/match/<int:match_id>")
def match(match_id):
    if not 1 <= match_id <= len(MATCHES):
        abort(404)
    red_team, blue_team = MATCHES[match_id - 1]

    return render_template(
        "match_scorecard.html",
        match_id=match_id,
        red_team=red_team,
        blue_team=blue_team,
        course=COURSE,
        saved=db.card_scores(1, match_id, len(COURSE["par"]))
    )

if __name__ == "__main__":
    app.run(debug=True)
