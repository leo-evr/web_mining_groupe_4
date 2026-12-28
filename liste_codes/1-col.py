import pandas as pd
import requests
import os
import time
import json,csv

def reparer(row): #auteurs multiples séparés par une virgule
    extra = len(row) - 12 #12 car 12 colonnes sur kaggle
    if extra <= 0:
        return None  # ligne trop courte : on ne peut pas la réparer
    # fusionner les champs en trop dans la colonne authors (index 2)
    auteurs = ",".join(row[2:3 + extra])
    return row[:2] + [auteurs] + row[3 + extra:]
def demander_action(raison):
    print(f"\nPROBLÈME : {raison}")
    while True:
        choix = input("r,retry s,skip q,quitter : ").strip().lower()
        if choix in ("r", "s", "q"):
            return choix
        print("Choix invalide.")
def charger_404():# création fichier pour les erreurs 404
    if os.path.exists(NOT_FOUND_FILE):
        with open(NOT_FOUND_FILE, "r", encoding="utf-8") as f:
            return {line.strip() for line in f if line.strip()}
    return set()
def interpreter_statut(code):
    if code == 200:
        return True, "OK"
    if code == 404:
        return True, "404"
    if code == 429:
        return False, "429"
    if code in (401, 403):
        return False, "401 ou 403"
    return False, f"code"


BASE_URL = "https://openlibrary.org/isbn/{}.json"
NOT_FOUND_FILE = "isbn_404.txt"  # ISBN absents d'Open Library (pour la reprise)
OUT_DIR = "json_books"
books = pd.read_csv("books.csv", sep=",",quoting=csv.QUOTE_NONE,engine="python", on_bad_lines=reparer)

# Création dossier pour stocker si n'existe pas déjà et du fichier pour les 404
os.makedirs("json_books", exist_ok=True)
deja_404 = charger_404()
# Nettoyer les ISBN
isbn_clean = books["isbn13"].dropna().astype(str).str.replace(r"\.0$", "", regex=True)


total = len(isbn_clean)
deja_faits = 0

for idx, code in enumerate(isbn_clean):
    if not code or code == "nan":
        continue
    filename = os.path.join(OUT_DIR, f"{code}.json")
    # ne request pas a nouveau si reprise programme
    if os.path.exists(filename) or code in deja_404:
        deja_faits += 1
        continue
    url = BASE_URL.format(code)
    while True:  # boucle de réessai pour cet ISBN
        try:
            r = requests.get(url, timeout=10)
        except requests.exceptions.Timeout:
            print(f"[{idx + 1}/{total}] {code} TIMEOUT")
            action = demander_action("Timeout de la requête")
        except requests.exceptions.RequestException as e:
            print(f"[{idx + 1}/{total}] {code} erreur réseau : {e}")
            action = demander_action(f"Erreur réseau : {e}")
        else:
            ok, desc = interpreter_statut(r.status_code)
            print(f"[{idx + 1}/{total}] {code} -> {r.status_code} | {desc}")
            if ok:
                if r.status_code == 200:
                    with open(filename, "w", encoding="utf-8") as f:
                        f.write(r.text)
                elif r.status_code == 404:
                    with open(NOT_FOUND_FILE, "a", encoding="utf-8") as f:
                        f.write(code + "\n")
                    deja_404.add(code)
                break
            action = demander_action(desc)
        if action == "r":
            continue
        elif action == "s":
            break
        else:
            print("Stop")
            raise SystemExit
    time.sleep(1)  # dans les conditions usage sans header faut 1 sec par req
print("Terminé")


#Refaire le tout pour les works

#Prendre tout les works dans les json pour refaire des requetes pour obtenir description, thèmes et autres (ce qui nous interesse ici).

SOURCE_DIRECTORY = "json_books"
OUTPUT_DIRECTORY = "json_works"
os.makedirs(OUTPUT_DIRECTORY,exist_ok=True)

liste_works = set()
for nom in os.listdir(SOURCE_DIRECTORY):
    if not nom.endswith(".json"):
        continue
    with open(os.path.join(SOURCE_DIRECTORY,nom),encoding="utf-8") as f:
        data = json.load(f)
    for works in data.get("works",[]):
        liste_works.add(works["key"].split("/")[-1])

liste_works = sorted(liste_works)
print("reste",len(liste_works),"a download")
#Téléchargement des works
for i, workid in enumerate(liste_works, start=1):
    chemin = os.path.join(OUTPUT_DIRECTORY, f"{workid}.json")
    if os.path.exists(chemin):
        continue # Ne pas prendre ceux déjà fait
    while True:
        try:
            r = requests.get(f"https://openlibrary.org/works/{workid}.json",timeout=10)
            print(f"[{i}/{len(liste_works)}] {workid} -> {r.status_code}")
            if r.status_code == 200:
                with open(chemin, "w", encoding="utf-8") as f:
                    f.write(r.text)
                break
            if r.status_code == 404:
                break
            raison = f"Statut {r.status_code}"
        except requests.exceptions.RequestException as e:
            raison = f"Erreur réseau : {e}"
        print(f"\n{raison}")
        choix = input("r,retry s,skip q,quit:").strip().lower()
        if choix == "q":
            raise SystemExit
        if choix == "s":
            break
    time.sleep(1)
print("Terminé.")
