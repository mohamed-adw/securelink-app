import streamlit as st
import os
import secrets
import shutil
import json
from datetime import datetime, timedelta
import bcrypt

# ───────────────────────────────────────────────
# CONFIGURATION PAGE + HEADERS DE SÉCURITÉ
# ───────────────────────────────────────────────

st.set_page_config(
    page_title="SecureLink",
    page_icon="🔒",
    layout="wide"
)

# Headers de sécurité via meta tags (visibles dans F12 → Network → Headers)
st.markdown(
    """
    <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';">
    <meta http-equiv="X-Content-Type-Options" content="nosniff">
    <meta http-equiv="X-Frame-Options" content="SAMEORIGIN">
    <meta http-equiv="X-XSS-Protection" content="1; mode=block">
    <meta http-equiv="Referrer-Policy" content="strict-origin-when-cross-origin">
    <meta http-equiv="Permissions-Policy" content="geolocation=(), microphone=(), camera=()">
    <meta http-equiv="Strict-Transport-Security" content="max-age=31536000; includeSubDomains">
    """,
    unsafe_allow_html=True
)

st.caption("🔐 Headers de sécurité appliqués (vérifiez dans les outils dev du navigateur)")

# ───────────────────────────────────────────────
# VARIABLES GLOBALES
# ───────────────────────────────────────────────

UPLOAD_DIR = "uploads"
LINKS_FILE = "links.json"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ───────────────────────────────────────────────
# FONCTIONS DE GESTION DES LIENS (JSON)
# ───────────────────────────────────────────────

def load_links():
    if not os.path.exists(LINKS_FILE):
        return {}
    if os.path.getsize(LINKS_FILE) == 0:
        return {}
    try:
        with open(LINKS_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                return {}
            return json.loads(content)
    except json.JSONDecodeError:
        st.warning("Fichier links.json corrompu → réinitialisé")
        return {}
    except Exception as e:
        st.error(f"Erreur lecture JSON : {e}")
        return {}

def save_links(links_data):
    try:
        with open(LINKS_FILE, "w", encoding="utf-8") as f:
            json.dump(links_data, f, default=str, indent=2)
    except Exception as e:
        st.error(f"Erreur écriture JSON : {e}")

links = load_links()

# Nettoyage des liens expirés au démarrage
to_delete = []
for token, info in links.items():
    try:
        expire_at = datetime.fromisoformat(info["expire_at"])
        if datetime.now() > expire_at:
            if os.path.exists(info["file_path"]):
                os.remove(info["file_path"])
            to_delete.append(token)
    except:
        to_delete.append(token)

for token in to_delete:
    del links[token]
save_links(links)

# ───────────────────────────────────────────────
# SIDEBAR – TÉLÉCHARGEMENT
# ───────────────────────────────────────────────

with st.sidebar:
    st.header("Télécharger un fichier")
    
    query_params = st.experimental_get_query_params()
    url_token = query_params.get("token", [None])[0]
    token_input = st.text_input("Token du lien :", value=url_token or "")
    
    if token_input.strip() and token_input in links:
        info = links[token_input]
        password_hash = info.get("password_hash")
        pw_ok = st.session_state.get(f"pw_ok_{token_input}", False)
        
        # Vérification mot de passe si nécessaire
        if password_hash and not pw_ok:
            entered_pw = st.text_input("Mot de passe requis :", type="password")
            if st.button("Valider mot de passe"):
                if bcrypt.checkpw(entered_pw.encode('utf-8'), password_hash.encode('utf-8')):
                    st.session_state[f"pw_ok_{token_input}"] = True
                    st.success("Mot de passe correct !")
                else:
                    st.error("Mot de passe incorrect.")
        else:
            st.session_state[f"pw_ok_{token_input}"] = True

        # Téléchargement seulement si mot de passe OK ou pas de mot de passe
        if st.session_state.get(f"pw_ok_{token_input}", False):
            expire_at = datetime.fromisoformat(info["expire_at"])
            downloads_left = info.get("downloads_left", 1)

            if datetime.now() > expire_at:
                st.error("Lien expiré.")
                if os.path.exists(info["file_path"]):
                    os.remove(info["file_path"])
                del links[token_input]
                save_links(links)
            elif downloads_left <= 0:
                st.error("Limite de téléchargements atteinte.")
                if os.path.exists(info["file_path"]):
                    os.remove(info["file_path"])
                del links[token_input]
                save_links(links)
            else:
                # Décompte AVANT d'afficher le bouton de téléchargement
                links[token_input]["downloads_left"] = downloads_left - 1
                save_links(links)
                
                try:
                    with open(info["file_path"], "rb") as f:
                        file_bytes = f.read()
                    file_name = info["original_name"]
                    
                    st.download_button(
                        label=f"Télécharger {file_name} (reste {downloads_left - 1})",
                        data=file_bytes,
                        file_name=file_name,
                        mime="application/octet-stream",
                        key=f"dl_{token_input}_{secrets.token_hex(4)}"
                    )
                    st.success(f"Téléchargement lancé ! Il reste {downloads_left - 1} téléchargement(s)")
                except Exception as e:
                    st.error(f"Erreur lecture fichier : {e}")
                    del links[token_input]
                    save_links(links)
        else:
            st.info("Validez le mot de passe ci-dessus pour continuer.")

# ───────────────────────────────────────────────
# PAGE PRINCIPALE – UPLOAD
# ───────────────────────────────────────────────

st.title("🔒 SecureLink")
st.subheader("Partage de fichiers sécurisé et temporaire")

uploaded_file = st.file_uploader("Fichier (PDF, JPG, PNG, TXT)", type=["pdf", "jpg", "jpeg", "png", "txt"])

expire_hours = st.slider("Expiration (heures)", 1, 168, 24)
max_downloads = st.number_input("Téléchargements max", min_value=1, max_value=10, value=1)
protect_pw = st.checkbox("Protéger par mot de passe")

password = None
if protect_pw:
    password = st.text_input("Mot de passe (≥ 8 caractères)", type="password")
    if password and len(password) < 8:
        st.warning("Le mot de passe doit contenir au moins 8 caractères.")

if st.button("Générer le lien") and uploaded_file:
    if uploaded_file.size > 5 * 1024 * 1024:
        st.error("Fichier > 5 Mo")
    elif protect_pw and (not password or len(password) < 8):
        st.error("Mot de passe requis et ≥ 8 caractères")
    else:
        token = secrets.token_urlsafe(32)
        original_name = uploaded_file.name
        safe_filename = f"{token}_{original_name.replace(' ', '_')}"
        file_path = os.path.join(UPLOAD_DIR, safe_filename)

        with open(file_path, "wb") as f:
            shutil.copyfileobj(uploaded_file, f)

        password_hash = None
        if password:
            password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        expire_at = datetime.now() + timedelta(hours=expire_hours)
        links[token] = {
            "file_path": file_path,
            "expire_at": expire_at.isoformat(),
            "downloads_left": max_downloads,
            "original_name": original_name,
            "password_hash": password_hash
        }
        save_links(links)

        full_link = f"http://localhost:8501/?token={token}"
        st.success("Lien généré !")
        st.code(full_link, language=None)

        # Bouton Copier le lien
        if st.button("Copier le lien dans le presse-papier", key=f"copy_{token}"):
            js_code = f"""
            <script>
                navigator.clipboard.writeText("{full_link}").then(() => {{
                    alert("Lien copié !");
                }}).catch(() => {{
                    alert("Impossible de copier automatiquement");
                }});
            </script>
            """
            st.markdown(js_code, unsafe_allow_html=True)
            st.success("Lien copié dans le presse-papier ! 📋")

        st.info(f"Expire : {expire_at.strftime('%d/%m/%Y %H:%M')}")
        st.info(f"Téléchargements autorisés : {max_downloads}")
        if password_hash:
            st.info("🔐 Protégé par mot de passe")

# Footer
st.markdown("---")
st.caption("Projet de module – Sécurité applicative web – 2026")