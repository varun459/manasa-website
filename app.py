from flask import Flask, request, jsonify, render_template, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
import threading

# ==========================================
# APP SETUP
# ==========================================
app = Flask(__name__)
CORS(app)

app.config['SECRET_KEY'] = 'your-super-secret-key-change-this'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///manasa.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ==========================================
# RDBMS MODELS
# ==========================================
class Admin(UserMixin, db.Model):
    __tablename__ = 'admins'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

class MenuItem(db.Model):
    __tablename__ = 'menu_items'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=False)
    total_price = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='Pending') 
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    # PAYMENTS COLUMNS (Generic fields retained)
    payment_method = db.Column(db.String(50), default='COD')
    payment_status = db.Column(db.String(20), default='Pending') 
    
    details = db.relationship('OrderDetail', backref='order', lazy=True, cascade="all, delete-orphan")

class OrderDetail(db.Model):
    __tablename__ = 'order_details'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    menu_item_id = db.Column(db.Integer, db.ForeignKey('menu_items.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    item = db.relationship('MenuItem')

@login_manager.user_loader
def load_user(user_id):
    return Admin.query.get(int(user_id))

# ==========================================
# EMAIL ALERT SYSTEM
# ==========================================
def send_email_alert(order_id, total):
    SENDER_EMAIL = "your_restaurant_email@gmail.com"
    SENDER_PASSWORD = "your_app_password"
    OWNER_EMAIL = "owner_email@gmail.com"

    msg = MIMEText(f"New Order #{order_id} received!\nTotal: ₹{total}\nPlease check the admin dashboard.")
    msg['Subject'] = f"New Order Alert - Manasa (Order #{order_id})"
    msg['From'] = SENDER_EMAIL
    msg['To'] = OWNER_EMAIL

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
    except Exception as e:
        pass # Silently fail if email isn't set up yet

# ==========================================
# API: ORDER PLACEMENT
# ==========================================
@app.route('/api/order', methods=['POST'])
def place_order():
    data = request.json
    try:
        total_price = sum([MenuItem.query.get(item['item_id']).price * item['quantity'] for item in data['items']])
        
        new_order = Order(
            customer_name=data['customerName'],
            phone=data['customerPhone'],
            address=data['customerAddress'],
            total_price=total_price,
            payment_method=data.get('paymentMethod', 'COD') # Defaults to COD if not provided
        )
        db.session.add(new_order)
        db.session.flush()

        for item_data in data['items']:
            db.session.add(OrderDetail(order_id=new_order.id, menu_item_id=item_data['item_id'], quantity=item_data['quantity']))

        db.session.commit()
        
        threading.Thread(target=send_email_alert, args=(new_order.id, total_price)).start()
        
        return jsonify({"status": "success", "message": "Order placed successfully!"}), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

# ==========================================
# ADMIN DASHBOARD & AUTHENTICATION
# ==========================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(username=username).first()
        
        if admin and check_password_hash(admin.password_hash, password):
            login_user(admin)
            return redirect(url_for('dashboard'))
        flash('Invalid username or password')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/orders', methods=['GET'])
@login_required
def get_orders():
    orders = Order.query.order_by(Order.timestamp.desc()).all()
    orders_data = []
    
    for order in orders:
        items = [{"name": d.item.name, "qty": d.quantity} for d in order.details]
        orders_data.append({
            "id": order.id,
            "customer_name": order.customer_name,
            "phone": order.phone,
            "address": order.address,
            "total_price": order.total_price,
            "status": order.status,
            "payment_method": order.payment_method,
            "payment_status": order.payment_status,
            "timestamp": order.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "items": items
        })
    return jsonify(orders_data)

@app.route('/api/orders/<int:order_id>/status', methods=['POST'])
@login_required
def update_status(order_id):
    order = Order.query.get_or_404(order_id)
    data = request.json
    if 'status' in data:
        order.status = data['status']
        db.session.commit()
        return jsonify({"message": "Status updated successfully"})
    return jsonify({"error": "No status provided"}), 400

if __name__ == '__main__':
    app.run(debug=True, port=5000)