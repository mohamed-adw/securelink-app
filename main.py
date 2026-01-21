from fastapi import FastAPI

app = FastAPI(title="SecureLink - Projet Sécurité Web")

@app.get("/")
def read_root():
    return {
        "message": "Bienvenue sur SecureLink !",
        "status": "API fonctionnelle",
        "date": "2026",
        "étape": "Étape 4 réussie"
    }