import sqlite3
import os

db_path = r'C:\Users\user\Documents\Projet par défaut\journal-caisse\caisse.db'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', tables)

# Check counts
cursor.execute('SELECT COUNT(*) FROM transactions')
print('Transactions count:', cursor.fetchone()[0])

cursor.execute('SELECT COUNT(*) FROM souscriptions')
print('Souscriptions count:', cursor.fetchone()[0])

# Show all data
cursor.execute('SELECT * FROM transactions')
rows = cursor.fetchall()
print('Transactions data:')
for r in rows:
    print(r)

cursor.execute('SELECT * FROM souscriptions')
rows = cursor.fetchall()
print('Souscriptions data:')
for r in rows:
    print(r)

# Backup the database before modification
backup_path = r'C:\Users\user\Documents\Projet par défaut\journal-caisse\backups\caisse_backup.db'
os.makedirs(os.path.dirname(backup_path), exist_ok=True)
import shutil
shutil.copy2(db_path, backup_path)
print('Database backed up to:', backup_path)

# Empty the tables while keeping schema
cursor.execute('DELETE FROM souscriptions')
cursor.execute('DELETE FROM transactions')
conn.commit()

# Verify emptied
cursor.execute('SELECT COUNT(*) FROM transactions')
print('Transactions count after empty:', cursor.fetchone()[0])

cursor.execute('SELECT COUNT(*) FROM souscriptions')
print('Souscriptions count after empty:', cursor.fetchone()[0])

conn.close()