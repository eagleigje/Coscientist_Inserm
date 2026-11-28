"""Sélection du routeur LLM et génération de texte."""

import random
import time
from functools import cache

from config import LLM_DEFAULT_ROUTER, LLM_ROUTERS, LLM_TASKS

# Nombre de tentatives supplémentaires après un premier échec, et bornes de
# temporisation (secondes) entre deux tentatives.
REESSAIS_MAX = 3
DELAI_MIN = 5.0
DELAI_MAX = 60.0

# Journal des appels réussis : routeur, modèle, tokens et coût.
USAGES: list[dict] = []


def _premier_attr(objet, *noms: str):
    """Renvoie le premier attribut existant parmi les noms donnés.

    :param objet: Objet à inspecter (peut être None).
    :param noms: Noms d'attributs candidats.
    :returns: Valeur du premier attribut trouvé, sinon None.
    """
    if objet is None:
        return None
    for nom in noms:
        valeur = getattr(objet, nom, None)
        if valeur is not None:
            return valeur
    return None


def _enregistrer_usage(routeur: str, modele: str, entree: int, sortie: int, cout) -> None:
    """Ajoute un appel réussi au journal des usages.

    :param routeur: Nom du routeur utilisé.
    :param modele: Identifiant du modèle.
    :param entree: Tokens d'entrée consommés.
    :param sortie: Tokens de sortie consommés.
    :param cout: Coût en dollars renvoyé par OpenRouter, None si indisponible.
    """
    USAGES.append(
        {
            "routeur": routeur,
            "modele": modele,
            "entree": int(entree or 0),
            "sortie": int(sortie or 0),
            "cout": cout,
        }
    )


def resume_usage() -> str:
    """Résume les appels LLM enregistrés depuis le démarrage.

    :returns: Texte multi-lignes avec un bloc par appel, puis un total.
    """
    if not USAGES:
        return "Aucun appel LLM enregistré."

    lignes = []
    total_entree = total_sortie = 0
    total_cout = 0.0
    cout_connu = False
    for usage in USAGES:
        lignes.append(
            f"- {usage['routeur']} / {usage['modele']} : "
            f"{usage['entree']} tokens en entrée, {usage['sortie']} en sortie"
            + (f", coût {usage['cout']:.6f} $" if usage["cout"] is not None else "")
        )
        total_entree += usage["entree"]
        total_sortie += usage["sortie"]
        if usage["cout"] is not None:
            cout_connu = True
            total_cout += usage["cout"]

    lignes.append(f"Total : {total_entree} tokens en entrée, {total_sortie} en sortie")
    if cout_connu:
        lignes.append(f"Coût total : {total_cout:.6f} $ (selon OpenRouter)")
    return "\n".join(lignes)


def _resolve_task(task: str) -> tuple[str, dict, str]:
    """Résout le routeur et le modèle associés à une tâche.

    :param task: Nom de la tâche définie dans [llm.tasks].
    :returns: Nom du routeur, configuration du routeur et modèle.
    :raises KeyError: Si la tâche ou le routeur est inconnu.
    :raises ValueError: Si aucun modèle n'est défini.
    """
    try:
        task_config = LLM_TASKS[task]
    except KeyError as exc:
        raise KeyError(f"Tâche LLM inconnue : {task}") from exc

    router_name = task_config.get("router", LLM_DEFAULT_ROUTER)
    try:
        router_config = LLM_ROUTERS[router_name]
    except KeyError as exc:
        raise KeyError(f"Routeur LLM inconnu : {router_name}") from exc

    model = task_config.get("model") or router_config.get("default_model")
    if not model:
        raise ValueError(f"Aucun modèle défini pour la tâche '{task}' (routeur '{router_name}').")

    return router_name, router_config, model


@cache
def _gemini_client(api_key: str):
    from google import genai

    return genai.Client(api_key=api_key)


@cache
def _openrouter_client(api_key: str, base_url: str):
    from openai import OpenAI

    return OpenAI(
        base_url=base_url,
        api_key=api_key,
        default_headers={"X-Title": "CoScientist Inserm"},
    )


def _delai_reessai(tentative: int) -> float:
    """Temporisation exponentielle avec variations aléatoires.

    :param tentative: Index de la tentative échouée (0 pour la première).
    :returns: Délai en secondes, borné entre DELAI_MIN et DELAI_MAX.
    """
    delai = min(DELAI_MIN * 2**tentative, DELAI_MAX)
    return delai * (0.5 + random.random())


def _generer_openrouter(client, model: str, prompt: str) -> str:
    """Appelle OpenRouter en réessayant automatiquement en cas de limite de débit.

    :param client: Client OpenAI configuré pour OpenRouter.
    :param model: Identifiant OpenRouter du modèle.
    :param prompt: Prompt envoyé au modèle.
    :returns: Contenu texte de la réponse.
    :raises RuntimeError: Si la limite de débit persiste après les nouvelles tentatives.
    """
    from openai import RateLimitError

    for tentative in range(REESSAIS_MAX + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
            )
            usage = getattr(response, "usage", None)
            _enregistrer_usage(
                "openrouter",
                model,
                _premier_attr(usage, "prompt_tokens") or 0,
                _premier_attr(usage, "completion_tokens") or 0,
                # Coût total renvoyé par OpenRouter (champ spécifique, dollars).
                _premier_attr(usage, "cost"),
            )
            return response.choices[0].message.content
        except RateLimitError as exc:
            if tentative == REESSAIS_MAX:
                raise RuntimeError(
                    f"Limite de débit OpenRouter persistante (429) sur '{model}' "
                    f"après {REESSAIS_MAX} nouvelles tentatives. Le quota gratuit de la clé "
                    "est probablement épuisé, ou le fournisseur est saturé : changez de "
                    "modèle ou de routeur dans config.toml, ou patientez avant de relancer."
                ) from exc
            # OpenRouter indique parfois le délai à respecter via retry-after.
            retry_after = 0.0
            if exc.response is not None:
                try:
                    retry_after = float(exc.response.headers.get("retry-after", 0) or 0)
                except ValueError:
                    retry_after = 0.0
            delai = min(max(retry_after, DELAI_MIN), DELAI_MAX) if retry_after else _delai_reessai(tentative)
            print(
                f"Limite de débit OpenRouter (429) sur '{model}', "
                f"nouvel essai {tentative + 1}/{REESSAIS_MAX} dans {delai:.0f} s..."
            )
            time.sleep(delai)
    raise RuntimeError("Tentatives de génération épuisées.")  # Inatteignable, sécurité.


def _generer_gemini(client, model: str, prompt: str):
    """Appelle Gemini en réessayant en cas d'erreur transitoire.

    :param client: Client google-genai.
    :param model: Identifiant du modèle Gemini.
    :param prompt: Prompt envoyé au modèle.
    :returns: Réponse complète du modèle (contenu et métadonnées d'usage).
    :raises RuntimeError: Si l'erreur transitoire persiste après les nouvelles tentatives.
    """
    from google.genai import errors as erreurs_genai

    for tentative in range(REESSAIS_MAX + 1):
        try:
            return client.models.generate_content(model=model, contents=prompt)
        except erreurs_genai.APIError as exc:
            # 503 (surcharge) et 429 (limite de débit) sont temporaires ;
            # les autres erreurs (clé invalide, modèle inconnu...) remontent direct.
            transitoire = exc.code == 429 or exc.code >= 500
            if tentative == REESSAIS_MAX or not transitoire:
                if not transitoire:
                    raise
                raise RuntimeError(
                    f"Modèle Gemini '{model}' indisponible (erreur {exc.code}) après "
                    f"{REESSAIS_MAX} nouvelles tentatives : surcharge ou limite de débit "
                    "côté Google. Relancez dans quelques minutes, ou basculez la tâche "
                    "sur le routeur openrouter dans config.toml."
                ) from exc
            delai = _delai_reessai(tentative)
            print(
                f"Modèle Gemini '{model}' momentanément indisponible (erreur {exc.code}), "
                f"nouvel essai {tentative + 1}/{REESSAIS_MAX} dans {delai:.0f} s..."
            )
            time.sleep(delai)
    raise RuntimeError("Tentatives de génération épuisées.")  # Inatteignable, sécurité.


def generate_text(prompt: str, task: str) -> str:
    """Génère une réponse texte avec le routeur configuré pour une tâche.

    :param prompt: Prompt envoyé au modèle.
    :param task: Nom de la tâche définie dans [llm.tasks].
    :returns: Contenu texte de la réponse, sans espaces superflus.
    :raises KeyError: Si la tâche ou le routeur est inconnu.
    :raises ValueError: Si la configuration est incomplète.
    :raises RuntimeError: Si le modèle renvoie une réponse vide, ou si la limite de débit
        OpenRouter persiste après les nouvelles tentatives.
    """
    router_name, router_config, model = _resolve_task(task)

    api_key = router_config.get("api_key")
    if not api_key:
        raise ValueError(f"Clé API manquante pour le routeur '{router_name}'.")

    if router_name == "gemini":
        response = _generer_gemini(_gemini_client(api_key), model, prompt)
        # Les noms des champs d'usage de google-genai varient selon les
        # versions : on tente les deux conventions connues.
        meta = getattr(response, "usage_metadata", None)
        _enregistrer_usage(
            "gemini",
            model,
            _premier_attr(meta, "prompt_token_count", "prompt_tokens") or 0,
            _premier_attr(meta, "candidates_token_count", "candidates_tokens") or 0,
            None,
        )
        content = response.text
    elif router_name == "openrouter":
        base_url = router_config.get("base_url", "https://openrouter.ai/api/v1")
        client = _openrouter_client(api_key, base_url)
        content = _generer_openrouter(client, model, prompt)
    else:
        raise ValueError(f"Routeur LLM non pris en charge : '{router_name}'.")

    if not content:
        raise RuntimeError(f"Réponse vide du routeur '{router_name}' (modèle '{model}').")

    return content.strip()
