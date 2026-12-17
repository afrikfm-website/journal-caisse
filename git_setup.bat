@echo off
cd /d "C:\Users\user\Documents\Projet par défaut\journal-caisse"
git init
git add .
git commit -m "Deploy ready: Render configuration and persistent SQLite"
echo Remote non configuré - ajouter manuellement sur GitHub
pause