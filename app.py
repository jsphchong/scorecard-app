from flask import Flask, render_template, abort, request, jsonify

app = Flask(__name__)

MATCHES = [
    ("Peyton/Eric", "Tim Hu/Dylan"),
    ("Stephen/Nathan", "Derek/Amy"),
    ("Anthony/Tim Do", "Leu/Chow"),
    ("Deadshot/Kalim", "Chet/JHC")
]

MATCH_POINTS = {
    match_id: {"red": 0, "blue": 0}
    for match_id in range(1, len(MATCHES) + 1)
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

ROUND2_POINTS = {
    group_id: 0
    for group_id in range(1, len(ROUND2_GROUPS) + 1)
}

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

@app.route("/api/match/<int:match_id>/points", methods=["POST"])
def update_match_points(match_id):
    if match_id not in MATCH_POINTS:
        return jsonify({"error": "Invalid match"}), 404

    data = request.get_json()

    MATCH_POINTS[match_id] = {
        "red": data["red"],
        "blue": data["blue"]
    }

    return jsonify({"success": True})

@app.route("/api/scoreboard")
def get_scoreboard():
    red_total = sum(
        match["red"] for match in MATCH_POINTS.values()
    )

    blue_total = sum(
        match["blue"] for match in MATCH_POINTS.values()
    )

    for group_id, points in ROUND2_POINTS.items():
        if ROUND2_GROUPS[group_id - 1]["team"] == "red":
            red_total += points
        else:
            blue_total += points

    return jsonify({
        "red": red_total,
        "blue": blue_total
    })

@app.route("/round2")
def round2():
    return render_template(
        "round2.html",
        groups=ROUND2_GROUPS
    )

@app.route("/round2/group/<int:group_id>")
def round2_group(group_id):
    if group_id not in ROUND2_POINTS:
        abort(404)

    return render_template(
        "round2_scorecard.html",
        group_id=group_id,
        group=ROUND2_GROUPS[group_id - 1]
    )

@app.route("/api/round2/group/<int:group_id>/points", methods=["POST"])
def update_round2_points(group_id):
    if group_id not in ROUND2_POINTS:
        return jsonify({"error": "Invalid group"}), 404

    data = request.get_json()
    ROUND2_POINTS[group_id] = data["points"]

    return jsonify({"success": True})

@app.route("/match/<int:match_id>")
def match(match_id):
    if not 1 <= match_id <= len(MATCHES):
        abort(404)
    red_team, blue_team = MATCHES[match_id - 1]

    return render_template(
        "match_scorecard.html",
        match_id=match_id,
        red_team=red_team,
        blue_team=blue_team
    )

if __name__ == "__main__":
    app.run(debug=True)
