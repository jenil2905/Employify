from app import db, User, app

USERNAME = 'superadmin'
EMAIL = 'superadmin@example.com'
PASSWORD = 'SuperAdmin!2025'

with app.app_context():
    user = User.query.filter_by(username=USERNAME).first()
    if not user:
        user = User.query.filter_by(email=EMAIL).first()
    if user:
        user.set_password(PASSWORD)
        user.is_admin = True
        db.session.commit()
        print('Updated existing user:', user.username, user.email)
    else:
        new = User(username=USERNAME, email=EMAIL, is_admin=True)
        new.set_password(PASSWORD)
        db.session.add(new)
        db.session.commit()
        print('Created new user:', new.username, new.email)
