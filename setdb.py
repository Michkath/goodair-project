import os

import psycopg2
import os

from dotenv import load_dotenv


load_dotenv()


url_bdd = os.getenv("DATABASE_URL")

print("🔄 Tentative de connexion à Supabase...")

try:
    
    connexion = psycopg2.connect(url_bdd)
    
    
    curseur = connexion.cursor()
    curseur.execute("SELECT version();")
    version = curseur.fetchone()
    
    print("Connexion réussie ! 🎉")
    print(f" Version de la base : {version[0]}")
    
   
    curseur.close()
    connexion.close()

except Exception as e:
    print(f"Erreur de connexion : {e}")