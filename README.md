# CoScientist Inserm

Assistant de recherche scientifique basé sur un pipeline RAG (Retrieval-Augmented Generation).
Le projet s'inscrit dans le cadre du **CoScientist de l'Inserm**, un partenaire multi-agent IA
pour la recherche médicale, inspiré des travaux de Google DeepMind sur Co-Scientist.

Ce dépôt correspond à l'**étape 1 de la feuille de route** : un agent capable de répondre à des
questions médicales en français en s'appuyant sur la littérature scientifique PubMed/PMC et en
citant précisément ses sources.

> Ce logiciel est un outil de recherche bibliographique. Il ne remplace pas l'avis d'un
> professionnel de santé et ne doit pas être utilisé comme aide à la décision médicale.

## Sommaire

- [Contexte du projet](#contexte-du-projet)
- [Périmètre de ce dépôt](#périmètre-de-ce-dépôt)
- [Fonctionnement](#fonctionnement)
- [Structure du dépôt](#structure-du-dépôt)
- [Prérequis](#prérequis)
- [Configuration](#configuration)
- [Installation avec venv et pip](#installation-avec-venv-et-pip)
- [Installation et gestion avec uv et ruff](#installation-et-gestion-avec-uv-et-ruff)
- [Utilisation](#utilisation)
- [Vérifier un routeur et un modèle](#vérifier-un-routeur-et-un-modèle)
- [Dépannage](#dépannage)
- [Limites connues](#limites-connues)
- [Ressources](#ressources)

## Contexte du projet

L'Inserm est un institut public dédié à la recherche biologique, médicale et en santé.
Les chercheurs font face à plusieurs difficultés :

- **Surcharge d'information** : il est impossible de lire tous les nouveaux articles publiés chaque jour.
- **Silos de données** : les données cliniques, génomiques et épidémiologiques sont dispersées.
- **Tâches répétitives** : revue de littérature, nettoyage de données, rédaction administrative.

Le CoScientist vise à fournir un assistant qui collabore activement avec le chercheur :
il propose des hypothèses, aide à valider des protocoles et identifie des corrélations.

La feuille de route du projet est organisée en quatre étapes :

1. **Cœur** : un agent capable de lire et de répondre avec des sources (pipeline RAG).
2. **Harness** : rendre l'agent autonome grâce à des outils (recherche web, calcul, PubMed, DataGouv, etc.).
3. **Multi-agents** : plusieurs agents spécialisés avec un système de mémoire partagée.
4. **Production** : centralisation via une gateway, outils MCP, communication A2A et scalabilité.

La cible finale associe une interface utilisateur (Chat Inserm), une gateway centralisant les
agents et les outils MCP, et un orchestrateur CoScientist parent.

## Périmètre de ce dépôt

Ce dépôt implémente uniquement l'**étape 1 (Cœur)** :

- une interface en ligne de commande ;
- une question médicale posée en français ;
- une recherche d'articles sur PubMed ;
- une récupération du texte intégral sur PMC lorsque disponible, sinon du résumé ;
- une réponse rédigée en français par un modèle Gemini, strictement fondée sur les extraits
  récupérés ;
- l'affichage des sources (titre, type de contenu et lien).

Les étapes 2 à 4 (outils MCP, multi-agents, A2A, gateway, interface Chat Inserm) ne sont pas
encore implémentées dans ce dépôt.

## Fonctionnement

Le pipeline est le suivant :

1. **Saisie de la question** en français dans `main.py`.
2. **Traduction et extraction des concepts** : le modèle configuré pour la tâche `traduction`
   extrait les concepts médicaux majeurs et produit une requête PubMed en anglais, avec
   l'opérateur `AND` et la balise `[tiab]` sur chaque terme (`source.py`).
3. **Recherche PubMed** : Biopython/Entrez (`esearch`) renvoie les identifiants PMID des
   articles, dans la limite de `NB_MAX_RESULTATS`.
4. **Récupération du contenu** :
   - `elink` détermine quels PMID disposent d'un texte intégral gratuit sur PMC ;
   - `efetch` récupère les textes intégraux PMC disponibles ;
   - les articles sans texte intégral sont récupérés sous forme de résumé PubMed.
5. **Construction du contexte** : titre, résumé et corps du texte sont assemblés dans un
   prompt adressé au routeur configuré pour la tâche `reponse`.
6. **Réponse** : le modèle configuré rédige une synthèse en français à partir des extraits,
   puis le programme affiche la réponse et la liste des sources.

## Structure du dépôt

```text
.
├── main.py            # Point d'entrée : saisie de la question, orchestration, affichage
├── source.py          # Traduction de la requête, recherche PubMed/PMC, extraction du contexte
├── config.py          # Chargement et validation de la configuration TOML
├── llm.py             # Sélection du routeur LLM et appels associés
├── config.toml        # Configuration locale (non versionnée, à créer)
├── config.toml.example # Modèle de configuration locale versionné, sans secret
├── pyproject.toml     # Métadonnées, dépendances de production et groupe de développement
├── uv.lock            # Versions verrouillées des dépendances
├── requirements.txt   # Mêmes dépendances pour l'installation avec venv et pip
├── .python-version    # Version de Python utilisée par uv (3.14.10)
├── .gitignore         # Fichiers locaux et secrets exclus de Git
├── docs/
│   └── Inserm_CoScientist_presentation.pptx   # Présentation du projet
└── README.md
```

## Prérequis

- **Python 3.14 ou supérieur** (version de référence : **3.14.10**).
  Le projet cible volontairement Python > 3.13. Le fichier `.python-version` épingle
  `3.14.10` pour uv.
- **Une adresse email** pour NCBI/Entrez. Elle est obligatoire pour utiliser l'API NCBI.
- **Au moins une clé API LLM** : Gemini (Google AI Studio) et/ou OpenRouter.
- **Un accès réseau** vers PubMed, PMC et les APIs LLM configurées.

Les versions testées lors de la rédaction de ce document sont `biopython==1.88`,
`google-genai==3.6.1` et `openai==3.60.0`, avec Python 3.14.10. Les versions plus récentes
devraient fonctionner, mais peuvent modifier le comportement des modèles ou des API.

## Configuration

Principe fondamental du projet : **tous les secrets vivent exclusivement dans `config.toml`**.
Aucune clé d'API n'apparaît dans le code, dans `config.py` ni dans aucun fichier versionné.
La configuration locale est lue depuis `config.toml`, un fichier TOML **non versionné** ;
`config.toml.example` sert de modèle et est versionné sans aucun secret.

### Créer la configuration locale

```bash
cp config.toml.example config.toml
chmod 600 config.toml
```

Renseigner ensuite les clés d'API dans `config.toml`, et uniquement là.

### Schéma TOML

```toml
[entrez]
email = "prenom.nom@example.org"

[search]
max_results = 3

[llm]
# Routeur utilisé lorsqu'une tâche ne précise pas explicitement le sien.
default_router = "gemini"

[llm.routers.gemini]
api_key = "votre_cle_api_gemini"
default_model = "gemini-3.5-flash"

[llm.routers.openrouter]
# Optionnel. Les variantes ":free" sont soumises à des quotas stricts :
# erreurs 429 fréquentes, relances automatiques dans llm.py.
api_key = "sk-or-v1-..."
base_url = "https://openrouter.ai/api/v1"
default_model = "google/gemma-4-26b-a4b-it:free"

# Traduction de la question française en requête PubMed.
[llm.tasks.traduction]
router = "gemini"
model = "gemini-3.5-flash-lite"

# Rédaction de la réponse RAG.
[llm.tasks.reponse]
router = "gemini"
model = "gemini-3.5-flash"
```

Principe :

- `llm.default_router` désigne le routeur utilisé par une tâche qui ne précise pas `router`.
- `llm.routers.<nom>` décrit un routeur. Deux routeurs sont pris en charge :
  `gemini` et `openrouter`.
- `base_url` est utilisé par OpenRouter. Pour Gemini, seul `api_key` est nécessaire.
- `default_model` est le modèle utilisé si une tâche ne précise pas `model`.
- `llm.tasks.traduction` et `llm.tasks.reponse` définissent le routeur et le modèle
  de chaque appel LLM.

Le fichier `config.py` charge et valide cette configuration. Le fichier `llm.py` sélectionne
le routeur et appelle le SDK correspondant :

- `gemini` → `google-genai` ;
- `openrouter` → `openai` avec `base_url = https://openrouter.ai/api/v1`.

`source.py` appelle `generate_text(prompt, "traduction")` et `main.py` appelle
`generate_text(prompt, "reponse")`.

### Changer de routeur ou de modèle

Par défaut, les deux tâches utilisent Gemini : c'est l'option à coût nul pour démarrer, mais
le palier gratuit d'AI Studio est vite atteint en usage régulier. Pour un usage soutenu, la
combinaison recommandée est **Gemma payante via OpenRouter** (environ 0,006 $ par question,
repartie sur de nombreux fournisseurs). Les variantes gratuites d'OpenRouter (`:free`)
empruntent un pool partagé très bridé : les 429 y sont systématiques dès quelques centaines
de tokens (voir le dépannage).

- **Tout OpenRouter** : passer `default_router = "openrouter"`, puis mettre
  `router = "openrouter"` dans `[llm.tasks.traduction]` avec, par exemple,
  `model = "google/gemma-4-26b-a4b-it:free"`.
- **Configuration mixte** : par exemple Gemini pour la traduction, OpenRouter pour la
  réponse, en renseignant `router = "openrouter"` dans `[llm.tasks.reponse]`.
- **Un seul routeur et un seul modèle pour tout** : définir `default_router` et le
  `default_model` du routeur, puis laisser `[llm.tasks.traduction]` et
  `[llm.tasks.reponse]` vides. Les deux tâches utiliseront alors le routeur et le modèle
  par défaut.

Pour ajouter un autre routeur, il faut ajouter un bloc `[llm.routers.<nom>]` et une branche
correspondante dans `llm.py`.

### Sécurité

`config.toml` est exclu par `.gitignore` et ne doit jamais être versionné. Le fichier
`config.toml.example` ne contient que des valeurs fictives. Ne commitez jamais de clé réelle.

Les modèles `:free` d'OpenRouter peuvent journaliser les prompts ou les utiliser pour
l'entraînement. Pour des données sensibles ou des données patient, utiliser des fournisseurs
avec zéro rétention, des modèles payants/entreprise, ou un hébergement interne.

## Installation avec venv et pip

Cette méthode utilise uniquement les outils standard de Python.

### Création de l'environnement

```bash
cd Coscientist_Inserm

# Créer l'environnement virtuel
python3 -m venv .venv

# L'activer (Linux / macOS)
source .venv/bin/activate

# Sous Windows (PowerShell)
# .venv\Scripts\Activate.ps1
```

### Installation des dépendances

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` contient les versions exactes des dépendances de production, sans les
outils de développement. Il est généré depuis `uv.lock` (voir ci-dessous) : les deux
fichiers décrivent le même environnement.

Pour supprimer complètement l'environnement, désactivez-le puis supprimez le dossier :

```bash
deactivate
rm -rf .venv
```

### Lancement

```bash
python main.py
```

## Installation et gestion avec uv et ruff

[uv](https://docs.astral.sh/uv/) gère l'environnement, les dépendances et le fichier de
verrouillage. [ruff](https://docs.astral.sh/ruff/) sert au lint et au formatage.

Par défaut, uv crée un unique environnement `.venv` à la racine du projet. Il suffit donc de
`uv sync` puis `uv run` :

| Dépendance | Rôle |
| --- | --- |
| `biopython`, `google-genai`, `openai` | Exécution de l'application |
| `ruff` | Développement (groupe `dev`) |

`uv sync` installe les dépendances de production et le groupe `dev`. `uv run` complète
automatiquement l'environnement avant d'exécuter une commande.

### Installer uv et ruff

Si `uv` n'est pas déjà disponible :

```bash
# Linux / macOS
curl -LsSf https://astral.sh/uv/install.sh | sh
```

D'autres méthodes d'installation sont décrites dans la documentation officielle :
<https://docs.astral.sh/uv/getting-started/installation/>.

`ruff` n'a pas besoin d'être installé globalement : il est déjà déclaré dans le groupe de
développement de `pyproject.toml`. Pour l'utiliser hors du projet, on peut aussi l'installer
avec `uv tool install ruff` ou `pipx install ruff`.

### Fichiers de projet fournis

Le dépôt contient déjà `pyproject.toml`, `uv.lock`, `.python-version` et `requirements.txt`.
Il n'est donc pas nécessaire de lancer `uv init` ni `uv add` pour démarrer.

`pyproject.toml` définit :

- les dépendances de production : `biopython`, `google-genai`, `openai` ;
- le groupe de développement `dev` : `ruff` ;
- la configuration ruff (version cible, longueur de ligne, exclusions, règles).

```toml
[project]
name = "coscientist-inserm"
version = "0.1.0"
description = "Agent RAG CoScientist pour la recherche médicale (Inserm)"
readme = "README.md"
requires-python = ">=3.14"
dependencies = [
    "biopython>=1.88",
    "google-genai>=3.6.1",
    "openai>=3.60.0",
]

[dependency-groups]
dev = [
    "ruff>=0.17.6",
]

[tool.ruff]
target-version = "py314"
line-length = 120
extend-exclude = [".venv*"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

`uv.lock` fige les versions exactes résolues. Il doit être versionné pour garantir des
installations reproductibles.

Si aucun interpréteur Python 3.14+ n'est disponible, uv peut en télécharger un :

```bash
uv python install 3.14.10
```

### Installation de l'environnement

```bash
uv sync --locked
```

L'option `--locked` garantit que les versions installées correspondent exactement à `uv.lock`.

### Lancement

```bash
uv run main.py
```

Rien d'autre n'est nécessaire : `uv run` active `.venv` et installe les dépendances
manquantes avant d'exécuter le programme.

### Lint et formatage avec ruff

```bash
# Vérifier le code
uv run ruff check .

# Vérifier le formatage sans modifier les fichiers
uv run ruff format --check .

# Appliquer les corrections automatiques et le formatage
uv run ruff check --fix .
uv run ruff format .
```

`ruff` appartient au groupe `dev`, installé par défaut. Pour un environnement sans outils de
développement :

```bash
uv sync --no-dev --locked
uv run --no-dev main.py
```

### Gestion des dépendances et du verrouillage

```bash
# Ajouter une dépendance de production
uv add nom-du-paquet

# Ajouter une dépendance de développement
uv add --dev nom-du-paquet

# Retirer une dépendance
uv remove nom-du-paquet

# Mettre à jour le fichier de verrouillage
uv lock --upgrade

# Régénérer requirements.txt pour l'installation avec venv et pip
uv export --format requirements-txt --no-dev --no-hashes -o requirements.txt

# Réinstaller exactement les versions verrouillées
uv sync --locked

# Afficher l'arbre des dépendances
uv tree
```

`requirements.txt` n'est pas édité à la main : après chaque `uv add`, `uv remove` ou
`uv lock --upgrade`, régénérez-le avec la commande ci-dessus et versionnez-le.

### Fichiers versionnés et fichiers ignorés

Le fichier `.gitignore` est déjà fourni. Il exclut notamment :

- les secrets et configurations locales : `config.toml`, `.env`, `.env.*`,
  `config.local.py`, `secrets/`, `*.pem`, `*.key` ;
- les environnements virtuels : `.venv/`, `.venv-*/`, `venv/` ;
- les caches et artefacts Python : `__pycache__/`, `*.py[cod]`, `.ruff_cache/`,
  `.pytest_cache/`, `.mypy_cache/`, `.coverage`, `htmlcov/`.

`pyproject.toml`, `uv.lock`, `.python-version` et `requirements.txt` doivent être versionnés.
`config.toml.example` l'est également : il ne contient aucun secret et sert de modèle.
En revanche, **aucun secret ne doit jamais figurer dans un fichier versionné** : les clés
d'API appartiennent uniquement à `config.toml`, ignoré par Git.

## Utilisation

Le programme est interactif et ne prend pas d'arguments en ligne de commande.

```bash
python main.py
# ou, avec uv
uv run main.py
```

Exemple de session :

```text
Quelle est votre question médicale : Quel est l'effet de la metformine sur la longévité ?

Traduction de la question vers l'anglais ...

Mots-clés PubMed : metformin[tiab] AND longevity[tiab] AND ...

Recherche des articles sur PubMed en cours...
Vérification de la disponibilité des textes intégraux...
Téléchargement de 3 article(s) complet(s)...
Recherche sur PubMed / PMC d'articles en cours...

================ RÉPONSE DU RAG ================

...

==================== SOURCES ===================

- Titre : ...
  Type  : Texte intégral
  Lien  : https://www.ncbi.nlm.nih.gov/pmc/articles/PMC.../

==================== USAGE ====================

- gemini / gemini-3.5-flash-lite : 310 tokens en entrée, 45 en sortie
- openrouter / google/gemma-4-26b-a4b-it : 60123 tokens en entrée, 842 en sortie, coût 0.005411 $
Total : 60433 tokens en entrée, 887 en sortie
Coût total : 0.005411 $ (selon OpenRouter)
```

Les sources affichées indiquent si le contenu exploité est un **texte intégral** (PMC) ou un
**résumé uniquement** (PubMed), avec le lien correspondant.

## Vérifier un routeur et un modèle

Avant de lancer une recherche complète, il est utile de vérifier que la configuration résout
bien le routeur et le modèle attendus :

```bash
uv run python -c "
from llm import _resolve_task
for tache in ('traduction', 'reponse'):
    routeur, _, modele = _resolve_task(tache)
    print(f'{tache}: {routeur} / {modele}')
"
```

Un appel direct permet ensuite de tester l'accès au modèle OpenRouter sans passer par PubMed :

```bash
export OPENROUTER_API_KEY="sk-or-v1-..."
curl -s https://openrouter.ai/api/v1/chat/completions \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "google/gemma-4-26b-a4b-it:free",
    "messages": [{"role": "user", "content": "Réponds uniquement par OK."}]
  }' | jq -r '.choices[0].message.content'
```

Les codes d'erreur HTTP usuels sont `401` (clé invalide), `402` (crédit insuffisant), `404`
(modèle inconnu) et `429` (débit dépassé, fréquent sur les variantes `:free`). En cas de 429,
`llm.py` relance automatiquement l'appel jusqu'à trois fois avant d'abandonner. Vérifier les
identifiants de modèles disponibles avec :

```bash
curl -s https://openrouter.ai/api/v1/models \
  | jq -r '.data[] | select(.id | test("gemma-4-26b|nemotron-3")) | .id'
```

Pour comparer deux modèles, modifier `[llm.tasks.reponse]` dans `config.toml`, puis relancer
`main.py` avec la même question et comparer la requête PubMed, la réponse, la latence et les
erreurs éventuelles.

## Dépannage

### `ModuleNotFoundError: No module named 'Bio'`

L'environnement virtuel n'est pas activé, ou les dépendances ne sont pas installées.

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

Avec uv, vérifiez que vous utilisez bien le bon environnement :

```bash
uv run python -c "import Bio; print(Bio.__version__)"
```

### `ModuleNotFoundError: No module named 'google'`

Le paquet à installer est `google-genai`, pas `google-generativeai`. Il figure dans
`requirements.txt` :

```bash
pip install -r requirements.txt
```

### `ModuleNotFoundError: No module named 'openai'`

Le routeur OpenRouter utilise le SDK OpenAI, inclus dans `requirements.txt` :

```bash
pip install -r requirements.txt
```

### Erreur liée à une clé API LLM

Vérifiez que `[llm.routers.<routeur>].api_key` est renseignée dans `config.toml` et que la clé
est active. Une clé vide ou un fichier `config.toml` absent provoque une erreur dès l'import
de `config.py`.

### Erreur « model not found » ou « model is not supported »

Le modèle demandé doit être disponible chez le routeur sélectionné. Vérifiez
`[llm.tasks.<tâche>].model` ou, à défaut, `default_model` du routeur dans `config.toml`.

### Erreur de routeur ou de tâche inconnue

`config.py` vérifie que `default_router`, les routeurs référencés par les tâches et les tâches
`traduction` / `reponse` existent. Corrigez les noms dans `config.toml` ou ajoutez le routeur
correspondant dans `llm.py`.

### OpenRouter renvoie une erreur 429 « Provider returned error »

C'est la limite de débit d'OpenRouter, fréquente sur les variantes `:free` : quotas par minute
et par jour sur les modèles gratuits, et parfois saturation du fournisseur en amont. Les
conditions exactes (nombre de requêtes, quota quotidien) sont visibles sur la page de votre
clé : <https://openrouter.ai/settings/keys>.

`llm.py` relance automatiquement l'appel jusqu'à trois fois, en respectant le délai indiqué
par OpenRouter (`retry-after`) ou, à défaut, une temporisation croissente de 5 à 60 s. Si
l'erreur persiste, `main.py` affiche un message propre commençant par `Erreur :` et s'arrête
avec un code de sortie 1, sans traceback. Solutions :

- patientez quelques minutes, ou changez de modèle dans `config.toml` (par exemple passer de
  `google/gemma-4-26b-a4b-it:free` à `nvidia/nemotron-3.5-lightning:free`) ;
- vérifiez votre quota quotidien sur la page de la clé : s'il est épuisé, aucun appel gratuit
  ne passera avant sa réinitialisation ;
- utilisez la variante payante du même modèle (sans le suffixe `:free`) : elle n'est pas
  soumise aux quotas gratuits et reste très bon marché pour quelques questions ;
- ou basculez la tâche concernée sur le routeur `gemini` (c'est la configuration par défaut
  du `config.toml.example`).

Si les variantes `:free` sont systématiquement refusées dès la première requête, votre compte
est probablement déjà à son quota quotidien : préférez Gemini pour un usage régulier.

À savoir : les variantes `:free` ne sont pas hébergées par OpenRouter. Elles passent par
l'infrastructure gratuite de l'éditeur, via un fournisseur unique (Google AI Studio pour
`gemma-4-26b-a4b-it:free`, Nvidia pour les Nemotron `:free`). La limite rencontrée est donc
celle de l'éditeur, pas celle d'OpenRouter, et créditer son compte n'y change rien. La
variante payante du même modèle est servie par de nombreux fournisseurs et n'a pas cette
contrainte. À noter aussi : les Nemotron sont des modèles de raisonnement ; le texte final
arrive dans `message.content` (utilisé par `llm.py`), mais chaque appel consomme des tokens
de réflexion supplémentaires.

### Gemini renvoie une erreur 503 « high demand »

Surcharge temporaire côté Google : le modèle demandé est saturé. `llm.py` relance
automatiquement l'appel jusqu'à trois fois (temporisation croissante de 5 à 60 s). Si
l'erreur persiste, `main.py` affiche un message propre et s'arrête. Solutions :

- relancer dans quelques minutes ;
- changer de modèle Gemini dans `config.toml` (par exemple passer de
  `gemini-3.5-flash-lite` à `gemini-3.5-flash`) ;
- ou basculer la tâche sur le routeur `openrouter` (variante payante de Gemma, ~0,002 $
  par question).

Les erreurs non transitoires (clé invalide, modèle inconnu) ne sont pas relancées : elles
remontent directement avec leur message.

### NCBI renvoie une erreur 429 ou bloque les requêtes

- Vérifiez que `entrez.email` est renseigné avec une adresse valide dans `config.toml` ;
  `source.py` l'affecte à `Entrez.email` à l'import.
- NCBI limite le débit à environ 3 requêtes par seconde sans clé API.
- Le code actuel ne configure pas de clé API NCBI ; pour un usage intensif, ajoutez-en une
  via `Entrez.api_key` dans `source.py`.

### Aucun article trouvé

La requête générée est peut-être trop restrictive. Reformulez la question avec des termes
médicaux plus généraux, ou augmentez `search.max_results` dans `config.toml`.

### Les réponses sont incomplètes

Le pipeline ne dispose que des textes intégraux disponibles gratuitement sur PMC. Les autres
articles sont exploités sous forme de résumé, ce qui peut limiter la précision de la réponse.

## Limites connues

- Interface en ligne de commande uniquement, sans historique de conversation ni mémoire.
- Routeurs LLM pris en charge : Gemini et OpenRouter. Un nouveau routeur nécessite une
  branche dans `llm.py`.
- Pas encore de système multi-agent, d'outils MCP, de communication A2A ni de gateway.
- Pas de tests automatisés ni de packaging Python dans le dépôt actuel.
- Dépendance forte à la disponibilité et à la qualité des données PubMed/PMC.
- Les réponses générées par un LLM peuvent contenir des erreurs ; les sources affichées
  permettent de les vérifier.
- Les noms de modèles et les quotas Gemini peuvent évoluer indépendamment du code.

## Ressources

- Présentation du projet : `docs/Inserm_CoScientist_presentation.pptx`
- Article fondateur cité dans la présentation : « Accelerating scientific discovery with
  Co-Scientist », Google DeepMind, Nature 2026.
- PubMed : <https://pubmed.ncbi.nlm.nih.gov/>
- PMC : <https://www.ncbi.nlm.nih.gov/pmc/>
- Biopython, module Entrez : <https://biopython.org/docs/latest/Tutorial/index.html>
- SDK Google Gen AI : <https://googleapis.github.io/python-genai/>
- uv : <https://docs.astral.sh/uv/>
- ruff : <https://docs.astral.sh/ruff/>
