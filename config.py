from Bio import Entrez
from google import genai
from openai import OpenAI
import os

# =========================================================================
# === CONFIGURATION
# =========================================================================

# Entrez votre adresse mail ici (obligatoire pour NCBI)
Entrez.email = ""

# Entrez votre clé API Gemini ici
CLE_API_GEMINI = ""

api_key = os.environ.get("OPENROUTER_API_KEY")
if not api_key:
    raise RuntimeError("La variable d'environnement OPENROUTER_API_KEY est introuvable.")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key,
)

MODEL_OPEN_ROOTER = "nvidia/nemotron-3-ultra-550b-a55b:free"
#client = genai.Client(api_key=CLE_API_GEMINI)
MODEL_TRAD = "gemini-3.5-flash-lite"
MODEL_REPONSE = "gemini-3.5-flash"

NB_MAX_RESULTATS = 3
