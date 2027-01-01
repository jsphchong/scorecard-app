from functools import lru_cache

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

def load_cards():
    """Return {(round, card_id): {team: {hole: strokes}}} for every saved score."""
    cards = {}
    for row in db.all_scores():
        card = cards.setdefault((row.round, row.card_id), {"red": {}, "blue": {}})
        card[row.team][row.hole] = row.strokes
    return cards

def calculate_totals(cards):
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

def longest_par_streak(holes):
    """Most holes in a row at par or better. A hole with no score ends the run."""
    longest = current = 0
    for hole, par in enumerate(COURSE["par"]):
        current = current + 1 if hole in holes and holes[hole] <= par else 0
        longest = max(longest, current)
    return longest

def hottest(cards, round_number, sides):
    """The sides with the longest par-or-better streak in a round. Ties share it."""
    streaks = []
    for card_id, team, name in sides:
        holes = cards.get((round_number, card_id), {}).get(team, {})
        streaks.append({"name": name, "team": team, "streak": longest_par_streak(holes)})

    best = max(s["streak"] for s in streaks)
    return [s for s in streaks if best and s["streak"] == best]

def calculate_awards(cards):
    pairs = [(card_id, team, name)
             for card_id, match_pairs in enumerate(MATCHES, start=1)
             for team, name in zip(("red", "blue"), match_pairs)]
    crews = [(card_id, group["team"], group["name"])
             for card_id, group in enumerate(ROUND2_GROUPS, start=1)]
    return {"hottest_pair": hottest(cards, 1, pairs), "hottest_crew": hottest(cards, 2, crews)}

# Win probability assumes every team has the same odds on every hole still to play
BIRDIE, PAR, BOGEY = 0.2, 0.4, 0.4

# Round 1: how the lead (red points - blue points) can change on one match hole
MATCH_WIN = BIRDIE * (PAR + BOGEY) + PAR * BOGEY
MATCH_HOLE = ((1, MATCH_WIN), (0, 1 - 2 * MATCH_WIN), (-1, MATCH_WIN))
# Round 2: the same for one red group's hole, then one blue group's hole
RED_GROUP_HOLE = ((1, BIRDIE), (0, PAR), (-1, BOGEY))
BLUE_GROUP_HOLE = ((-1, BIRDIE), (0, PAR), (1, BOGEY))

@lru_cache(maxsize=4096)
def red_win_probability(lead, match_holes_left, red_holes_left, blue_holes_left):
    """Chance red finishes ahead. A tied finish counts as half to each team."""
    odds = {lead: 1.0}
    steps = ([MATCH_HOLE] * match_holes_left
             + [RED_GROUP_HOLE] * red_holes_left
             + [BLUE_GROUP_HOLE] * blue_holes_left)
    for step in steps:
        updated = {}
        for margin, chance in odds.items():
            for change, step_chance in step:
                updated[margin + change] = updated.get(margin + change, 0) + chance * step_chance
        odds = updated
    total = sum(chance if margin > 0 else chance / 2
                for margin, chance in odds.items() if margin >= 0)
    return round(total, 6)  # so an even match is exactly 0.5

def reported_results(cards):
    """Every result so far, round by round, in the order it was reported.

    Round 1: one per match hole, once both pairs have a score.
    Round 2: one per group hole, as groups score against par.
    """
    times = db.report_times()
    results = []

    def add(round_number, hole, name, change, *score_keys):
        # Scores saved before times were recorded sort first
        reported = max(times.get((round_number, card_id, team, hole), 0)
                       for card_id, team in score_keys)
        results.append({"round": round_number, "hole": hole, "name": name,
                        "change": change, "time": reported,
                        "team": score_keys[0][1] if round_number == 2 else None})

    for card_id in range(1, len(MATCHES) + 1):
        card = cards.get((1, card_id), {"red": {}, "blue": {}})
        for hole in sorted(card["red"].keys() & card["blue"].keys()):
            red, blue = card["red"][hole], card["blue"][hole]
            add(1, hole, f"Match {card_id}", (red < blue) - (blue < red),
                (card_id, "red"), (card_id, "blue"))

    for card_id, group in enumerate(ROUND2_GROUPS, start=1):
        team = group["team"]
        for hole, strokes in cards.get((2, card_id), {}).get(team, {}).items():
            points = COURSE["par"][hole] - strokes
            add(2, hole, group["name"], points if team == "red" else -points,
                (card_id, team))

    return sorted(results, key=lambda r: (r["round"], r["time"], r["hole"], r["name"]))

def win_probability_history(cards):
    """Red's chance before play, then after each reported result."""
    holes = len(COURSE["par"])
    match_holes_left = len(MATCHES) * holes
    group_holes_left = {team: sum(g["team"] == team for g in ROUND2_GROUPS) * holes
                        for team in ("red", "blue")}
    lead = 0

    def current_odds():
        return red_win_probability(lead, match_holes_left,
                                   group_holes_left["red"], group_holes_left["blue"])

    history = [{"round": 0, "number": 0, "red": current_odds()}]
    numbers = {1: 0, 2: 0}  # results so far in each round

    for result in reported_results(cards):
        lead += result["change"]
        if result["round"] == 1:
            match_holes_left -= 1
        else:
            group_holes_left[result["team"]] -= 1
        numbers[result["round"]] += 1
        history.append({"round": result["round"], "number": numbers[result["round"]],
                        "hole": result["hole"] + 1, "name": result["name"],
                        "red": current_odds()})
    return history

@app.route("/api/scoreboard")
def get_scoreboard():
    cards = load_cards()
    return jsonify({
        **calculate_totals(cards),
        "awards": calculate_awards(cards),
        "win_probability": win_probability_history(cards),
    })

def check_scorecard(round_number, card_id):
    card_count = {1: len(MATCHES), 2: len(ROUND2_GROUPS)}.get(round_number, 0)
    if not 1 <= card_id <= card_count:
        abort(404)

@app.route("/api/scores/<int:round_number>/<int:card_id>")
def get_scores(round_number, card_id):
    check_scorecard(round_number, card_id)
    return jsonify(db.card_scores(round_number, card_id, len(COURSE["par"])))

@app.route("/api/scores/<int:round_number>/<int:card_id>", methods=["POST"])
def save_score(round_number, card_id):
    check_scorecard(round_number, card_id)

    data = request.get_json(silent=True) or {}
    team, hole, strokes = data.get("team"), data.get("hole"), data.get("strokes")

    teams = ("red", "blue") if round_number == 1 else (ROUND2_GROUPS[card_id - 1]["team"],)
    if team not in teams or type(hole) is not int or not 0 <= hole < len(COURSE["par"]):
        return jsonify({"error": "Invalid team or hole"}), 400

    # "expected" is the score the user saw before choosing the new one
    expected = data.get("expected")
    if "expected" not in data or not (expected is None or type(expected) is int):
        return jsonify({"error": "Missing or invalid expected score"}), 400

    if strokes is not None:
        # Round 1 allows at most par + 3; round 2 has no upper limit
        highest = COURSE["par"][hole] + 3 if round_number == 1 else 99
        if type(strokes) is not int or not 1 <= strokes <= highest:
            return jsonify({"error": "Invalid score"}), 400

    saved = db.save_score(round_number, card_id, team, hole, strokes, expected)
    # Either way, send back the latest card so the page can show it
    card = db.card_scores(round_number, card_id, len(COURSE["par"]))
    return jsonify(card), 200 if saved else 409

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
