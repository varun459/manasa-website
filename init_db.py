from app import app, db, Admin, MenuItem
from werkzeug.security import generate_password_hash

with app.app_context():
    # This creates all the tables based on your SQLAlchemy models
    db.create_all()

    # Create a default admin account
    if not Admin.query.filter_by(username='admin').first():
        hashed_pw = generate_password_hash('manasa2026') 
        admin = Admin(username='admin', password_hash=hashed_pw)
        db.session.add(admin)

    # Populate the initial Menu Items
    if not MenuItem.query.first():
        menu_items = [
            MenuItem(id=1, name='Masala Dosa', price=80.0),
            MenuItem(id=2, name='Hyderabadi Chicken Biryani', price=250.0),
            MenuItem(id=3, name='Idli Vada Combo', price=70.0),
            MenuItem(id=4, name='Veg Hakka Noodles', price=150.0),
            MenuItem(id=5, name='Gobi Manchurian', price=130.0),
            MenuItem(id=6, name='Chilli Paneer', price=180.0)
        ]
        db.session.bulk_save_objects(menu_items)

    db.session.commit()
    print("Database tables created and populated successfully!")