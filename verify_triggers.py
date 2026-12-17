import os
import sqlite3

os.chdir(r'C:\Users\user\Documents\Projet par défaut\journal-caisse')

from main import init_db, app, DB_PATH
init_db()
print('Base de données initialisée avec succès')

# Vérifier les triggers
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
triggers = cursor.fetchall()
print('Triggers:', triggers)

# Test deletion blocking on transactions
try:
    cursor.execute('DELETE FROM transactions WHERE id = 1')
    print('✗ Suppression transactions réussie (devrait être bloquée!)')
except sqlite3.Error as e:
    print(f'✓ Suppression transactions bloquée par trigger: {e}')

# Test deletion blocking on souscriptions
try:
    cursor.execute('DELETE FROM souscriptions WHERE id = 1')
    print('✗ Suppression souscriptions réussie (devrait être bloquée!)')
except sqlite3.Error as e:
    print(f'✓ Suppression souscriptions bloquée par trigger: {e}')

conn.close()

# Vérifier les données semences
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute('SELECT COUNT(*) FROM transactions')
tcount = cursor.fetchone()[0]
cursor.execute('SELECT COUNT(*) FROM souscriptions')
scount = cursor.fetchone()[0]
print(f'\nTransactions: {tcount}, Souscriptions: {scount}')
conn.close()