from app import app, db

def recreate_database():
    with app.app_context():
        # Drop all tables
        db.drop_all()
        print("Dropped all tables.")
        
        # Create all tables with updated schema
        db.create_all()
        print("Created all tables with updated schema.")

if __name__ == "__main__":
    recreate_database() 