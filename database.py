import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sellers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE,
            seller_id TEXT UNIQUE,
            full_name TEXT,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE,
            seller_id INTEGER,
            passport_front TEXT,
            passport_back TEXT,
            sim_qr TEXT,
            operator TEXT,
            location TEXT,
            status TEXT DEFAULT 'pending',
            price INTEGER DEFAULT 0,
            reason TEXT,
            archived INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(seller_id) REFERENCES sellers(id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_seller_by_tg_id(tg_id):
    conn = get_db()
    seller = conn.execute("SELECT * FROM sellers WHERE telegram_id = ?", (tg_id,)).fetchone()
    conn.close()
    return seller

def create_seller(tg_id, full_name, phone):
    conn = get_db()
    cursor = conn.cursor()
    # Generate seller_id (e.g. S001, S002...)
    cursor.execute("SELECT COUNT(*) FROM sellers")
    count = cursor.fetchone()[0]
    seller_id = f"S{count + 1:03d}"
    
    cursor.execute('''
        INSERT INTO sellers (telegram_id, seller_id, full_name, phone)
        VALUES (?, ?, ?, ?)
    ''', (tg_id, seller_id, full_name, phone))
    conn.commit()
    conn.close()
    return seller_id

def create_order(seller_tg_id, passport_front, passport_back, sim_qr, operator, location):
    conn = get_db()
    cursor = conn.cursor()
    
    # Get seller internal ID
    seller = cursor.execute("SELECT id FROM sellers WHERE telegram_id = ?", (seller_tg_id,)).fetchone()
    if not seller:
        conn.close()
        return None
        
    # Generate order_number (#0001, #0002...)
    cursor.execute("SELECT COUNT(*) FROM orders")
    count = cursor.fetchone()[0]
    order_number = f"#{count + 1:04d}"
    
    # Get current price
    price = get_price()
    
    cursor.execute('''
        INSERT INTO orders (order_number, seller_id, passport_front, passport_back, sim_qr, operator, location, price)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (order_number, seller['id'], passport_front, passport_back, sim_qr, operator, location, price))
    
    conn.commit()
    conn.close()
    return order_number

def get_order_by_number(order_number):
    conn = get_db()
    order = conn.execute('''
        SELECT orders.*, sellers.telegram_id as seller_tg_id 
        FROM orders 
        JOIN sellers ON orders.seller_id = sellers.id 
        WHERE order_number = ?
    ''', (order_number,)).fetchone()
    conn.close()
    return order

def update_order_status(order_number, status, reason=None):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE orders 
        SET status = ?, reason = ? 
        WHERE order_number = ?
    ''', (status, reason, order_number))
    conn.commit()
    conn.close()

def get_price():
    conn = get_db()
    price = conn.execute("SELECT value FROM settings WHERE key = 'price'").fetchone()
    conn.close()
    if price:
        return int(price['value'])
    return 0

def set_price(price):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO settings (key, value) VALUES ('price', ?)
        ON CONFLICT(key) DO UPDATE SET value = ?
    ''', (str(price), str(price)))
    conn.commit()
    conn.close()

def get_seller_statistics(seller_tg_id):
    conn = get_db()
    cursor = conn.cursor()
    
    seller = cursor.execute("SELECT id FROM sellers WHERE telegram_id = ?", (seller_tg_id,)).fetchone()
    if not seller:
        conn.close()
        return None
        
    stats = cursor.execute('''
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
            SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected,
            SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending,
            SUM(CASE WHEN status = 'approved' THEN price ELSE 0 END) as total_earned
        FROM orders
        WHERE seller_id = ? AND archived = 0
    ''', (seller['id'],)).fetchone()
    
    conn.close()
    return stats

def get_admin_statistics():
    conn = get_db()
    cursor = conn.cursor()
    
    overall = cursor.execute('''
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
            SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) as rejected,
            SUM(CASE WHEN status = 'approved' THEN price ELSE 0 END) as total_payout
        FROM orders
        WHERE archived = 0
    ''').fetchone()
    
    sellers_stats = cursor.execute('''
        SELECT 
            s.full_name, s.seller_id,
            COUNT(o.id) as total_sims,
            SUM(CASE WHEN o.status = 'approved' THEN o.price ELSE 0 END) as to_pay
        FROM sellers s
        LEFT JOIN orders o ON s.id = o.seller_id AND o.archived = 0 AND o.status = 'approved'
        GROUP BY s.id
        HAVING total_sims > 0
    ''').fetchall()
    
    conn.close()
    return overall, sellers_stats

def get_pending_orders():
    conn = get_db()
    orders = conn.execute('''
        SELECT orders.*, sellers.full_name, sellers.seller_id 
        FROM orders 
        JOIN sellers ON orders.seller_id = sellers.id 
        WHERE status = 'pending' AND archived = 0
    ''').fetchall()
    conn.close()
    return orders

def get_all_sellers():
    conn = get_db()
    sellers = conn.execute("SELECT * FROM sellers").fetchall()
    conn.close()
    return sellers

def get_seller_by_id_str(seller_id_str):
    conn = get_db()
    seller = conn.execute("SELECT * FROM sellers WHERE seller_id = ?", (seller_id_str,)).fetchone()
    conn.close()
    return seller

def clear_month():
    conn = get_db()
    conn.execute("UPDATE orders SET archived = 1 WHERE archived = 0")
    conn.commit()
    conn.close()
