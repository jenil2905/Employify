from app import app, db, DailyChallenge

"""
Script to update existing DailyChallenge rows to have points based on difficulty:
  easy -> 20, medium -> 40, hard -> 60

Run with the project's virtualenv active:
  python update_challenge_points.py
"""

POINTS_MAP = {
    'easy': 20,
    'medium': 40,
    'hard': 60
}

def main():
    with app.app_context():
        challenges = DailyChallenge.query.all()
        updated = 0
        for c in challenges:
            desired = POINTS_MAP.get((c.difficulty or '').lower(), None)
            if desired is not None and c.points != desired:
                print(f"Updating challenge id={c.id} '{c.title}': {c.points} -> {desired}")
                c.points = desired
                updated += 1
        if updated:
            db.session.commit()
        print(f"Done. {updated} challenges updated.")

if __name__ == '__main__':
    main()
