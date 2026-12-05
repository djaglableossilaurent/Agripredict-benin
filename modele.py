"""Modèles de prévision. Plusieurs candidats sont comparés en les testant sur les années passées."""
from functools import partial

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

H_VALIDATION = 3      # horizon des previsions evaluees (annees)
N_ORIGINES = 8        # nombre de dates de prevision testees
MIN_ANNEES = 30


def _naif(train, cible, annees):
    return np.full(len(annees), float(train[cible].iloc[-1]))


def _tendance(train, cible, annees, fenetre=None, log=False):
    d = train.tail(fenetre) if fenetre else train
    y = d[cible].to_numpy(dtype=float)
    if log:
        y = np.log(y)
    m = LinearRegression().fit(d[["annee"]].to_numpy(dtype=float), y)
    p = m.predict(np.asarray(annees, dtype=float).reshape(-1, 1))
    return np.exp(p) if log else p


MODELES = {
    "Modèle de base, dernière valeur connue": _naif,
    "Tendance linéaire, toute la série": partial(_tendance),
    "Tendance linéaire, 10 dernières années": partial(_tendance, fenetre=10),
    "Tendance linéaire, 20 dernières années": partial(_tendance, fenetre=20),
    "Tendance exponentielle, 20 dernières années": partial(_tendance, fenetre=20, log=True),
}


def evaluer(df, cible):
    """Test sur les années passées. Pour chaque date d'origine, on entraîne sur le passé
    puis on prévoit les années suivantes. Retourne l'erreur moyenne en pourcentage de chaque modèle."""
    n = len(df)
    if n < MIN_ANNEES:
        return None
    scores = {nom: [] for nom in MODELES}
    for origine in range(n - N_ORIGINES - H_VALIDATION + 1, n - H_VALIDATION + 1):
        train, test = df.iloc[:origine], df.iloc[origine:origine + H_VALIDATION]
        reel = test[cible].to_numpy(dtype=float)
        for nom, f in MODELES.items():
            pred = f(train, cible, test["annee"].to_numpy())
            scores[nom].append(np.mean(np.abs((reel - pred) / reel)) * 100)
    return {nom: float(np.mean(v)) for nom, v in scores.items()}


def meilleur_modele(scores):
    return min(scores, key=scores.get)


def prevoir(df, cible, horizon=5, nom=None):
    """Prévision avec le modèle choisi, ou avec le meilleur modèle de la validation par défaut."""
    scores = evaluer(df, cible)
    if nom is None:
        nom = meilleur_modele(scores) if scores else "Tendance linéaire, 10 dernières années"
    derniere = int(df["annee"].max())
    futur = pd.DataFrame({"annee": range(derniere + 1, derniere + horizon + 1)})
    futur[cible] = MODELES[nom](df, cible, futur["annee"].to_numpy())
    return futur, nom, scores


def production_scenario(rendement_kg_ha, superficie_ha):
    """Calcule la production en tonnes en multipliant le rendement par la superficie puis en divisant par 1000."""
    return rendement_kg_ha * superficie_ha / 1000.0
