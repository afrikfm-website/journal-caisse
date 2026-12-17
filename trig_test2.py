#!/usr/bin/env python3
import os, sqlite3

os.chdir(r'C:\Users\user\Documents\Projet par défaut\journal-caisse')
from main import init_db
init_db()

conn = sqlite3.connect('caisse.db')
cursor = conn.cursor()

# Test transactions trigger
cursor.execute('INSERT INTO transactions (reference, date_operation, type, rubrique, libelle, montant, mode_paiement) VALUES (?, ?, ?, ?, ?, ?, ?)',
    ('TEST-REC', '2026-12-17', 'RECETTE', 'Commission', 'Test recette', 50000, 'Virements'))
conn.commit()
tid = cursor.lastrowid
try:
    cursor.execute('DELETE FROM transactions WHERE id = ?', (tid,))
    print('✗ Transactions trigger: suppression non bloquée')
except sqlite3.Error as e:
    print(f'✓ Transactions trigger: suppression bloquée ({e})')

# Test souscriptions trigger
cursor.execute('INSERT INTO souscriptions (transaction_id, nom_assure, telephone_client, immatriculation, date_effet, date_echeance, prime_encaissée, statut_alerte) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
    (999, 'Test Assuré', '+237 697 000 000', 'AB 123 CD', '2026-12-17', '2027-12-17', 150000, 'ACTIF'))
conn.commit()
sid = cursor.lastrowid
try:
    cursor.execute('DELETE FROM souscriptions WHERE id = ?', (sid,))
    print('✗ Souscriptions trigger: suppression non bloquée')
except sqlite3.Error as e:
    print(f'✓ Souscriptions trigger: suppression bloquée ({e})')

# Verify no test data left
cursor.execute('SELECT COUNT(*) FROM transactions')
tcount = cursor.fetchone()[0]
cursor.execute('SELECT COUNT(*) FROM souscriptions')
scount = cursor.fetchone()[0]
print(f'\nTransactions restantes: {tcount}')
print(f'Souscriptions restantes: {scount}')

conn.close()
print('\nTous les tests terminés.')