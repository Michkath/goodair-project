import os
import requests
import time
import psycopg2
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()


OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
AQICN_API_KEY = os.getenv("AQICN_API_KEY")
VILLES_FRANCE = ["Paris", "Lyon", "Marseille", "Toulouse", "Lille"]

# ==========================================
# 1. EXTRACTION
# ==========================================
def recuperer_toutes_les_donnees():
    liste_resultats = []
    
    for ville in VILLES_FRANCE:
        try:
           
            url_geocodage = f"http://api.openweathermap.org/geo/1.0/direct?q={ville},FR&limit=1&appid={OPENWEATHER_API_KEY}"
            reponse_geo = requests.get(url_geocodage)
            reponse_geo.raise_for_status()
            donnees_geo = reponse_geo.json()

            if not donnees_geo:
                print(f"Localisation non trouvée pour : {ville}")
                continue

            latitude = donnees_geo[0]['lat']
            longitude = donnees_geo[0]['lon']

            # Météo
            url_meteo = f"https://api.openweathermap.org/data/3.0/onecall?lat={latitude}&lon={longitude}&exclude=minutely,hourly,daily,alerts&appid={OPENWEATHER_API_KEY}&units=metric"
            reponse_meteo = requests.get(url_meteo)
            reponse_meteo.raise_for_status()
            donnees_meteo = reponse_meteo.json()

            # Air
            url_air = f"https://api.waqi.info/feed/{ville}/?token={AQICN_API_KEY}"
            reponse_air = requests.get(url_air)
            reponse_air.raise_for_status()
            donnees_air = reponse_air.json()

            # Extraction
            meteo_actuelle = donnees_meteo.get('current', {})
            infos_air = donnees_air.get('data', {})
            indices_polluants = infos_air.get('iaqi', {})

            liste_resultats.append({
                "ville": ville,
                "timestamp": meteo_actuelle.get("dt"),
                "temperature": meteo_actuelle.get("temp"),
                "humidite": meteo_actuelle.get("humidity"),
                "pression": meteo_actuelle.get("pressure"),
                "indice_aqi": infos_air.get("aqi"),
                "particules_pm25": indices_polluants.get("pm25", {}).get("v"),
                "particules_pm10": indices_polluants.get("pm10", {}).get("v"),
                "dioxyde_azote_no2": indices_polluants.get("no2", {}).get("v")
            })
            
            time.sleep(0.5)

        except Exception as erreur:
            print(f"Erreur lors de la récupération pour {ville} : {erreur}")
            
    return liste_resultats


# ==========================================
# 2. ALERTE MAIL
# ==========================================

def envoyer_mail_alerte(tableau_messages):
    texte_des_erreurs = "\n".join(tableau_messages)
    sujet = "🚨 Alertes Pipeline GoodAir"
    
    expediteur = os.getenv("EMAIL_SENDER") 
    mot_de_passe = os.getenv("EMAIL_PASSWORD") 
    destinataire = os.getenv("EMAIL_RECEIVER") 

    
    if not expediteur or not mot_de_passe:
        print(" Impossible d'envoyer le mail : identifiants manquants dans le .env")
        print("Voici les erreurs qui auraient été envoyées :\n", texte_des_erreurs)
        return

    msg = MIMEMultipart()
    msg['From'] = expediteur
    msg['To'] = destinataire
    msg['Subject'] = sujet
    msg.attach(MIMEText(f"Bonjour, voici les erreurs du pipeline :\n\n{texte_des_erreurs}", 'plain'))

    try:
        serveur = smtplib.SMTP('smtp.gmail.com', 587)
        serveur.starttls() 
        serveur.login(expediteur, mot_de_passe)
        serveur.send_message(msg)
        serveur.quit()
        print(f"📧 Email d'alerte envoyé avec succès !")
    except Exception as e:
        print(f" Échec de l'envoi de l'email : {e}")


# ==========================================
# 3. NETTOYAGE ET VALIDATION
# ==========================================
def nettoyer_donnees(tableau_donnees_brutes):
    tableau_messages_alerte = []
    tableau_donnees_propres = [] 

    
    for donnees_brutes in tableau_donnees_brutes:
        ville_actuelle = donnees_brutes.get("ville", "Ville inconnue")
        ligne_rejetee = False
        donnees_propres = {}

        # 1. Gestion des valeurs nulles
        champs_obligatoires = ["ville", "timestamp", "temperature", "indice_aqi"]
        for champ in champs_obligatoires:
            if donnees_brutes.get(champ) is None:
                tableau_messages_alerte.append(f"Rejet : Le champ vital '{champ}' manque pour {ville_actuelle}.")
                ligne_rejetee = True
                break 
                
        if ligne_rejetee:
            continue 

        # 2. Standardisation des types
        try:
            donnees_propres["ville"] = str(donnees_brutes["ville"])
            donnees_propres["timestamp"] = int(donnees_brutes["timestamp"])
            donnees_propres["temperature"] = float(donnees_brutes["temperature"])
            donnees_propres["indice_aqi"] = int(donnees_brutes["indice_aqi"])
            
            for champ in ["humidite", "pression", "particules_pm25", "particules_pm10", "dioxyde_azote_no2"]:
                valeur = donnees_brutes.get(champ)
                donnees_propres[champ] = float(valeur) if valeur is not None else None
                
        except (ValueError, TypeError) as erreur:
            tableau_messages_alerte.append(f"Rejet : Erreur de format de donnée pour {ville_actuelle} -> {erreur}")
            continue

        # 3. Vérification des valeurs aberrantes
        if not (-30.0 <= donnees_propres["temperature"] <= 50.0):
            tableau_messages_alerte.append(f"Alerte : Température impossible ({donnees_propres['temperature']}°C) à {ville_actuelle}")
            continue
            
        if not (0 <= donnees_propres["indice_aqi"] <= 1000):
            tableau_messages_alerte.append(f"Alerte : AQI aberrant ({donnees_propres['indice_aqi']}) à {ville_actuelle}")
            continue

        humidite = donnees_propres["humidite"]
        if humidite is not None and not (0.0 <= humidite <= 100.0):
            tableau_messages_alerte.append(f"Alerte non bloquante : Humidité fausse à {ville_actuelle}. Valeur ignorée.")
            donnees_propres["humidite"] = None

        for polluant in ["particules_pm25", "particules_pm10", "dioxyde_azote_no2"]:
            valeur_polluant = donnees_propres[polluant]
            if valeur_polluant is not None and valeur_polluant < 0:
                donnees_propres[polluant] = None

      
        tableau_donnees_propres.append(donnees_propres)

   
    if len(tableau_messages_alerte) > 0:
        envoyer_mail_alerte(tableau_messages_alerte)

    return tableau_donnees_propres




def charger_donnees_en_base(tableau_donnees_propres):
    
    if not tableau_donnees_propres:
        print("Aucune donnée propre à insérer.")
        return

    url_bdd = os.getenv("DATABASE_URL")
    
    try:
       
        connexion = psycopg2.connect(url_bdd)
        curseur = connexion.cursor()
        lignes_inserees = 0

        
        for donnee in tableau_donnees_propres:
            try:
                
                curseur.execute("SELECT id_ville FROM dim_ville WHERE nom_ville = %s;", (donnee["ville"],))
                resultat = curseur.fetchone()
                
                if not resultat:
                    print(f"Ignoré : La ville {donnee['ville']} n'est pas dans dim_ville.")
                    continue
                    
                id_ville = resultat[0]

                #
                requete_insertion = """
                    INSERT INTO fact_mesure (
                        id_ville, timestamp_mesure, temperature, humidite, pression, 
                        indice_aqi, pm25, pm10, no2
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id_ville, timestamp_mesure) DO NOTHING;
                """
                
                
                valeurs = (
                    id_ville,
                    donnee["timestamp"],
                    donnee["temperature"],
                    donnee.get("humidite"),
                    donnee.get("pression"),
                    donnee["indice_aqi"],
                    donnee.get("particules_pm25"),
                    donnee.get("particules_pm10"),
                    donnee.get("dioxyde_azote_no2")
                )
                
                
                curseur.execute(requete_insertion, valeurs)
                lignes_inserees += 1
                
            except Exception as e:
                print(f"Erreur lors de l'insertion pour {donnee['ville']} : {e}")
                connexion.rollback() 
                continue

        
        connexion.commit()
        print(f"SUCCÈS : {lignes_inserees} nouvelles mesures enregistrées dans la base de données !")

    except Exception as e:
        print(f"Erreur critique de connexion : {e}")
    finally:
        
        if 'connexion' in locals():
            curseur.close()
            connexion.close()

# ==========================================
# ORCHESTRATION (Main)
# ==========================================
if __name__ == "__main__":
    print("Démarrage du pipeline GoodAir...")
    
    # 1. Extract
    donnees_brutes = recuperer_toutes_les_donnees()
    print(f"{len(donnees_brutes)} lignes récupérées depuis les API.")
    
    # 2. Transform (Nettoyage)
    donnees_finales = nettoyer_donnees(donnees_brutes)
    print(f"{len(donnees_finales)} lignes propres et validées.")
    
    # 3. Load (Stockage en base)
    charger_donnees_en_base(donnees_finales)
    
    print("Pipeline terminé avec succès !")