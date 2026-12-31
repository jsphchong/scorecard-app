from flask import Flask, render_template, abort

app = Flask(__name__)

MATCHES = [
    ("Peyton/Eric", "Tim Hu/Dylan"),
    ("Stephen/Nathan", "Derek/Amy"),
    ("Anthony/Tim Do", "Leu/Chow"),
    ("Deadshot/Kalim", "Chet/JHC")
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
