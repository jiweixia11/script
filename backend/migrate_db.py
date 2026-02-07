import sqlite3
import os

# 数据库文件路径（相对于脚本位置）
DB_FILE = "data/script_generator.db"

def migrate():
    if not os.path.exists(DB_FILE):
        print(f"Database {DB_FILE} not found. Skipping migration (it will be created with new schema).")
        return

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # 1. Check characters table
    print("Migrating characters table...")
    try:
        cursor.execute("ALTER TABLE characters ADD COLUMN voice_id TEXT")
        print("  Added voice_id column.")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print("  Column voice_id already exists.")
        else:
            print(f"  Error: {e}")

    try:
        cursor.execute("ALTER TABLE characters ADD COLUMN voice_name TEXT")
        print("  Added voice_name column.")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print("  Column voice_name already exists.")
        else:
            print(f"  Error: {e}")

    # 2. Check scenes table
    print("Migrating scenes table...")
    try:
        cursor.execute("ALTER TABLE scenes ADD COLUMN narration_audio TEXT")
        print("  Added narration_audio column.")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print("  Column narration_audio already exists.")
        else:
            print(f"  Error: {e}")
            
    # 3. Check scenes table for translations (just in case it was missing from my read)
    # The read showed translations column, so it should be fine.
    
    # 4. Check episodes table
    print("Migrating episodes table...")
    try:
        cursor.execute("ALTER TABLE episodes ADD COLUMN dialogues TEXT")
        print("  Added dialogues column.")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e) or "already exists" in str(e):
            print("  Column dialogues already exists.")
        else:
            print(f"  Error: {e}")
    
    try:
        cursor.execute("ALTER TABLE episodes ADD COLUMN inner_monologue TEXT")
        print("  Added inner_monologue column.")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e) or "already exists" in str(e):
            print("  Column inner_monologue already exists.")
        else:
            print(f"  Error: {e}")
    
    conn.commit()
    conn.close()
    print("Migration completed.")

if __name__ == "__main__":
    migrate()
