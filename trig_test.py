#!/usr/bin/env python3
import os, sqlite3

os.chdir(r'C:\Users\user\Documents\Projet par défaut\journal-caisse')
from main import init_db
init_db()

conn = sqlite3.connect('caisse.db')
cursor = conn.cursor()

# Get the trigger definition
cursor.execute("SELECT sql FROM sqlite_master WHERE type='trigger'")
triggers = cursor.fetchall()
print('Triggers found:')
for t in triggers:
    print(f'  {t[0]}')

# Create a test transaction
cursor.execute('INSERT INTO transactions (reference, date_operation, type, rubrique, libelle, montant, mode_paiement) VALUES (?, ?, ?, ?, ?, ?, ?)',
    ('TEST-001', '2026-12-17', 'RECETTE', 'Test', 'Test', 1000, 'Espèces'))
conn.commit()
tid = cursor.lastrowid
print(f'Test transaction created with id={tid}')

# Try to delete it
try:
    cursor.execute('DELETE FROM transactions WHERE id = ?', (tid,))
    print('RESULT: Deletion succeeded (trigger NOT working)')
except sqlite3.Error as e:
    print(f'RESULT: Deletion blocked by trigger: {e}')

conn.close()