"""Collecte des données agricoles du Bénin issues de FAOSTAT par l'interface de la Banque mondiale."""
import json
import os

import pandas as pd
import requests

PAYS = "BEN"
API = "https://api.worldbank.org/v2/country/{pays}/indicator/{code}"
INDICATEURS = {
    "AG.YLD.CREL.KG": "rendement_cereales_kg_ha",
    "AG.PRD.CREL.MT": "production_cereales_tonnes",
    "AG.LND.CREL.HA": "superficie_cereales_ha",
}
COLONNES = list(INDICATEURS.values())


def telecharger_indicateur(code, session=requests):
    """Retourne toutes les observations d'un indicateur, page après page."""
    observations, page = [], 1
    while True:
        r = session.get(
            API.format(pays=PAYS, code=code),
            params={"format": "json", "per_page": 100, "page": page},
            timeout=20,
        )
        r.raise_for_status()
        payload = r.json()
        if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
            msg = payload[0].get("message") if payload and isinstance(payload[0], dict) else payload
            raise ValueError(f"Reponse inattendue pour {code} : {msg}")
        observations.extend(payload[1])
        if page >= int(payload[0].get("pages", 1)):
            return observations
        page += 1


def collecter_donnees(session=requests):
    """Fusionne les indicateurs par année et ne garde que les années complètes."""
    par_annee = {}
    for code, colonne in INDICATEURS.items():
        for obs in telecharger_indicateur(code, session):
            if obs.get("value") is not None:
                annee = int(obs["date"])
                par_annee.setdefault(annee, {"annee": annee})[colonne] = float(obs["value"])

    df = pd.DataFrame(list(par_annee.values()))
    if df.empty or any(c not in df.columns for c in COLONNES):
        raise ValueError("Donnees insuffisantes : au moins un indicateur est vide.")
    df = df.dropna(subset=COLONNES).sort_values("annee")
    df["annee"] = df["annee"].astype(int)
    # La conversion par to_json donne des types Python natifs, ce qui évite les erreurs d'envoi vers Supabase
    return json.loads(df.to_json(orient="records"))


def charger_vers_supabase(client, session=requests):
    lignes = collecter_donnees(session)
    client.table("agri_benin_fao").upsert(lignes, on_conflict="annee").execute()
    return len(lignes)


if __name__ == "__main__":
    from supabase import create_client

    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    print(f"{charger_vers_supabase(client)} années synchronisées.")
