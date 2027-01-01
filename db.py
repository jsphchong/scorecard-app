"""Score storage: one row per hole, per team, per scorecard."""
import os
from pathlib import Path

from sqlalchemy import (Column, Integer, MetaData, String, Table,
                        create_engine, delete, select)
from sqlalchemy.dialects import postgresql, sqlite


def database_url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        # No database configured: use a local file next to the app
        return f"sqlite:///{Path(__file__).resolve().parent / 'scorecard.db'}"

    # Hosts such as Neon give postgres:// URLs; tell SQLAlchemy which driver to use
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


engine = create_engine(database_url(), pool_pre_ping=True)
metadata = MetaData()

scores = Table(
    "scores", metadata,
    Column("round", Integer, primary_key=True),
    Column("card_id", Integer, primary_key=True),  # match (round 1) or group (round 2)
    Column("team", String(4), primary_key=True),   # "red" or "blue"
    Column("hole", Integer, primary_key=True),     # 0-8
    Column("strokes", Integer, nullable=False),
)

closest_to_pin = Table(
    "closest_to_pin",
    metadata,
    Column("player", String(100), primary_key=True),
    Column("distance_inches", Integer, nullable=False)
)

metadata.create_all(engine)


def save_score(round_number, card_id, team, hole, strokes):
    """Store one hole's strokes. Passing None removes the score."""
    key = {"round": round_number, "card_id": card_id, "team": team, "hole": hole}

    with engine.begin() as conn:
        if strokes is None:
            conn.execute(delete(scores).where(
                *(scores.c[name] == value for name, value in key.items())))
            return

        dialect = postgresql if engine.dialect.name == "postgresql" else sqlite
        statement = dialect.insert(scores).values(**key, strokes=strokes)
        conn.execute(statement.on_conflict_do_update(
            index_elements=list(key), set_={"strokes": strokes}))
        
def save_ctp_distance(player, distance_inches):
    dialect = (
        postgresql
        if engine.dialect.name == "postgresql"
        else sqlite
    )

    statement = dialect.insert(closest_to_pin).values(
        player=player,
        distance_inches=distance_inches
    )

    with engine.begin() as conn:
        conn.execute(statement.on_conflict_do_update(
            index_elements=["player"],
            set_={"distance_inches": distance_inches}
        ))

def get_ctp_leaderboard():
    query = select(closest_to_pin).order_by(
        closest_to_pin.c.distance_inches.asc()
    )

    with engine.connect() as conn:
        return conn.execute(query).all()

def all_scores():
    with engine.connect() as conn:
        return conn.execute(select(scores)).all()


def card_scores(round_number, card_id, holes):
    """Return {team: [strokes or None for each hole]} for one scorecard."""
    card = {"red": [None] * holes, "blue": [None] * holes}
    query = select(scores).where(scores.c.round == round_number,
                                 scores.c.card_id == card_id)

    with engine.connect() as conn:
        for row in conn.execute(query):
            card[row.team][row.hole] = row.strokes
    return card


def clear_scores():
    with engine.begin() as conn:
        conn.execute(delete(scores))
