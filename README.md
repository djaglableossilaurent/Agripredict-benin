# AgriPredict Bénin

Application web de collecte, d'analyse et de prévision de la production céréalière du Bénin.

## Fonctionnement

1. **Extraction** : `etl.py` interroge l'API de la Banque Mondiale (données FAOSTAT) pour le Bénin : rendement céréalier (`AG.YLD.CREL.KG`), production céréalière (`AG.PRD.CREL.MT`) et superficie céréalière (`AG.LND.CREL.HA`).
2. **Chargement** : les années complètes sont écrites dans PostgreSQL (Supabase) par upsert.
3. **Modélisation** : `modele.py` ajuste une tendance linéaire, la valide sur les dernières années gardées à l'écart et la compare à un modèle naïf.
4. **Interface** : `app.py` (Streamlit) présente les séries, la prévision avec son erreur de test, et un simulateur rendement x superficie.

## Sécurité

La table est en lecture publique (RLS). Aucune policy d'écriture n'existe : seule la clé `service_role`, stockée dans les secrets Streamlit, peut écrire. Elle ne doit jamais être publiée sur GitHub.

## Installation

1. Exécuter `schema.sql` dans le SQL Editor de Supabase.
2. Publier ce dépôt sur GitHub.
3. Sur share.streamlit.io, créer l'application (fichier `app.py`) et renseigner les secrets (modèle dans `.streamlit/secrets.toml.example`).
4. Ouvrir l'application et cliquer sur le bouton de synchronisation.

Exécution locale de l'ETL :

    export SUPABASE_URL=... SUPABASE_SERVICE_KEY=...
    python etl.py

Tests : `pip install pytest && python -m pytest tests`

## Limites

La série s'arrête à la dernière année publiée par la source. Le modèle de tendance ne tient pas compte du climat ni des prix ; il illustre un pipeline complet et n'est pas un outil de prévision opérationnel. Améliorations possibles : pluviométrie (NASA POWER, CHIRPS), données par culture et par département (FAOSTAT, annuaires statistiques du MAEP).
