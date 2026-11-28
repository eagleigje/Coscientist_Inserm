"""Chargement de la configuration locale depuis config.toml."""

import tomllib
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().with_name("config.toml")

if not CONFIG_PATH.is_file():
    raise FileNotFoundError(
        f"Configuration introuvable : {CONFIG_PATH}. "
        "Copiez config.toml.example vers config.toml et renseignez les valeurs."
    )

with CONFIG_PATH.open("rb") as fichier:
    _config = tomllib.load(fichier)

try:
    ENTREZ_EMAIL = _config["entrez"]["email"]
except KeyError as exc:
    raise KeyError(f"Clé de configuration manquante dans config.toml : {exc}") from exc

if not ENTREZ_EMAIL:
    raise ValueError("Le champ entrez.email doit être renseigné.")

NB_MAX_RESULTATS = int(_config.get("search", {}).get("max_results", 3))

LLM_CONFIG = _config.get("llm", {})
LLM_DEFAULT_ROUTER = LLM_CONFIG.get("default_router", "gemini")
LLM_ROUTERS = LLM_CONFIG.get("routers", {})
LLM_TASKS = LLM_CONFIG.get("tasks", {})

if not LLM_ROUTERS:
    raise ValueError("La section [llm.routers] est absente ou vide.")

if LLM_DEFAULT_ROUTER not in LLM_ROUTERS:
    raise ValueError(f"Le routeur par défaut '{LLM_DEFAULT_ROUTER}' n'existe pas dans [llm.routers].")

REQUIRED_TASKS = ("traduction", "reponse")
for task_name in REQUIRED_TASKS:
    if task_name not in LLM_TASKS:
        raise ValueError(f"La tâche LLM '{task_name}' est absente de [llm.tasks].")

for task_name, task_config in LLM_TASKS.items():
    router_name = task_config.get("router", LLM_DEFAULT_ROUTER)
    if router_name not in LLM_ROUTERS:
        raise ValueError(f"La tâche '{task_name}' référence un routeur inconnu : '{router_name}'.")

    model = task_config.get("model") or LLM_ROUTERS[router_name].get("default_model")
    if not model:
        raise ValueError(f"Aucun modèle n'est défini pour la tâche '{task_name}' (routeur '{router_name}').")
