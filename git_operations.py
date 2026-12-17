#!/usr/bin/env python3
import subprocess
import os

project = r"C:\Users\user\Documents\Projet par défaut\journal-caisse"
os.chdir(project)

# Initialize git
subprocess.run(["git", "init"], capture_output=True)
print("1. Git initialisé")

# Add all files
result = subprocess.run(["git", "add", "."], capture_output=True, text=True)
print(f"2. Git add: stdout={result.stdout[:100]}, stderr={result.stderr[:100] if result.stderr else 'aucun'}")

# Commit
result = subprocess.run(["git", "commit", "-m", "Deploy ready: Render configuration and persistent SQLite"], capture_output=True, text=True)
print(f"3. Git commit: {result.returncode}, stdout={result.stdout[:100]}")

# Set remote (will fail, that's expected - user needs to provide their GitHub URL)
result = subprocess.run(["git", "remote", "add", "origin", "https://github.com/utilisateur/journal-caisse.git"], capture_output=True, text=True)
print(f"4. Git remote add: stdout={result.stdout[:100]}, stderr={result.stderr[:100]}")

# Push (will fail without auth, but we capture the output)
result = subprocess.run(["git", "push", "-u", "origin", "main"], capture_output=True, text=True)
print(f"5. Git push: stdout={result.stdout[:200]}, stderr={result.stderr[:200]}")

print("\nOpération terminée. Voir les notes ci-dessus.")