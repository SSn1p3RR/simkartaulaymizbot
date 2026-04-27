import sqlite3

def migrate():
    conn = sqlite3.connect(r'd:\antigravity\simkartabot\database.db')
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN location TEXT")
        print("Column 'location' added successfully.")
    except sqlite3.OperationalError as e:
        print(f"Error: {e}")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    migrate()
