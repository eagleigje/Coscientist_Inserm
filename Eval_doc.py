import json
import os
import time
from source import traduire_francais_vers_anglais, rechercher_pmid_articles, extraire_contexte_et_sources
from config import client, NB_MAX_RESULTATS


def generer_question_ciblee(extrait: str) -> str:
    prompt = f"""
    À partir de l'extrait d'article scientifique ci-dessous, rédige UNE question courte et précise
    en français portant sur 2 ou 3 notions clés très spécifiques à cet article.

    Règles strictes :
    - N'utilise pas le titre exact de l'article.
    - Ne cite ni PMID, ni PMCID, ni noms d'auteurs.
    - Privilégie des termes médicaux/biologiques distinctifs présents dans l'extrait.
    - Donne uniquement la question, sans autre texte.

    Extrait :
    {extrait[:3500]}
    """
    reponse = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return (reponse.text or "").strip()


def appel_gemini_robuste(fn, *args, pause_base=4.0, max_tentatives=4, **kwargs):
    for tentative in range(max_tentatives):
        try:
            res = fn(*args, **kwargs)
            time.sleep(pause_base)
            return res
        except Exception as e:
            attente = pause_base * (2 ** tentative) + 15
            print(f"  [!] Erreur Gemini (tentative {tentative + 1}/{max_tentatives}) : {e}")
            print(f"      Pause de {attente:.0f}s avant réessai...")
            time.sleep(attente)
    raise RuntimeError("Échec répété de l'appel Gemini après plusieurs tentatives.")


def charger_pmids_deja_traites(fichier_jsonl: str) -> set[str]:
    deja_faits = set()
    if os.path.exists(fichier_jsonl):
        with open(fichier_jsonl, "r", encoding="utf-8") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne:
                    data = json.loads(ligne)
                    deja_faits.add(str(data["pmid_cible"]))
    return deja_faits


def evaluer_en_masse(
    pmids_test: list[str],
    k: int = NB_MAX_RESULTATS,
    fichier_sortie: str = "resultats_eval.jsonl",
    pause_gemini: float = 4.5,
    pause_entrez: float = 1.0,
):
    deja_traites = charger_pmids_deja_traites(fichier_sortie)
    pmids_restants = [str(p) for p in pmids_test if str(p) not in deja_traites]

    print(f"Total PMIDs prévus : {len(pmids_test)} | Déjà traités : {len(deja_traites)} | Restants : {len(pmids_restants)}")

    if pmids_restants:
        # On récupère les textes par paquets de 25 pour éviter les trop gros XML d'un coup
        sources_map = {}
        taille_lot = 25
        for i in range(0, len(pmids_restants), taille_lot):
            lot = pmids_restants[i:i + taille_lot]
            _, sources_lot = extraire_contexte_et_sources(lot)
            for s in sources_lot:
                sources_map[str(s["pmid"])] = s
            time.sleep(pause_entrez)

        with open(fichier_sortie, "a", encoding="utf-8") as f_out:
            for idx, pmid_cible in enumerate(pmids_restants, start=1):
                s = sources_map.get(pmid_cible)
                if not s:
                    continue

                extrait = f"Titre: {s['titre']}\nRésumé: {s['résumé']}"
                print(f"[{idx}/{len(pmids_restants)}] Test du PMID {pmid_cible}...")

                question_fr = appel_gemini_robuste(
                    generer_question_ciblee, extrait, pause_base=pause_gemini
                )
                requete_pubmed = appel_gemini_robuste(
                    traduire_francais_vers_anglais, question_fr, pause_base=pause_gemini
                )

                try:
                    ids_retournes = [str(x) for x in rechercher_pmid_articles(requete_pubmed, k)]
                except Exception as e:
                    print(f"  [!] Erreur Entrez : {e} -> pause 10s")
                    time.sleep(10)
                    ids_retournes = []

                time.sleep(pause_entrez)

                rang = (ids_retournes.index(pmid_cible) + 1) if pmid_cible in ids_retournes else None
                ligne_res = {
                    "pmid_cible": pmid_cible,
                    "question_fr": question_fr,
                    "requete_pubmed": requete_pubmed,
                    "ids_retournes": ids_retournes,
                    "rang": rang,
                    "hit_top1": 1 if rang == 1 else 0,
                    f"hit_top{k}": 1 if rang is not None else 0,
                }
                f_out.write(json.dumps(ligne_res, ensure_ascii=False) + "\n")
                f_out.flush()

    # Calcul des statistiques globales sur tout le fichier (y compris reprises précédentes)
    tous_resultats = []
    if os.path.exists(fichier_sortie):
        with open(fichier_sortie, "r", encoding="utf-8") as f:
            for ligne in f:
                if ligne.strip():
                    tous_resultats.append(json.loads(ligne))

    n = len(tous_resultats)
    return {
        "nb_articles": n,
        "top1_rate": sum(r["hit_top1"] for r in tous_resultats) / n if n else 0.0,
        f"top{k}_rate": sum(r[f"hit_top{k}"] for r in tous_resultats) / n if n else 0.0,
    }, tous_resultats


if __name__ == "__main__":
    # Exemple pour rassembler ~60 PMIDs variés
    requetes_amorce = [
        "microbiome[tiab] AND therapy[tiab]",
        "CRISPR[tiab] AND mutation[tiab]",
        "biomarker[tiab] AND diagnosis[tiab]",
    ]
    pmids_collectes = []
    for req in requetes_amorce:
        pmids_collectes.extend(rechercher_pmid_articles(req, 20))
        time.sleep(1.0)

    # Déduplication en conservant l'ordre
    pmids_uniques = list(dict.fromkeys(pmids_collectes))

    stats, _ = evaluer_en_masse(
        pmids_uniques,
        k=min(NB_MAX_RESULTATS, 2),
        fichier_sortie="resultats_eval.jsonl",
        pause_gemini=4.5,
        pause_entrez=1.0,
    )

    print("\n=== BILAN GLOBAL ===")
    print(f"Articles évalués : {stats['nb_articles']}")
    print(f"Top 1 : {stats['top1_rate']:.2%}")
    print(f"Top {min(NB_MAX_RESULTATS, 2)} : {stats[f'top{min(NB_MAX_RESULTATS, 2)}_rate']:.2%}")