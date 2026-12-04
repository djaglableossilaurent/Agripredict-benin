"""Modeles de prevision : tendance temporelle validee sur les annees recentes."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression


def _ajuster(df, cible, debut=None):
    X = df[["annee"]].to_numpy(dtype=float)
    return LinearRegression().fit(X, df[cible].to_numpy(dtype=float))


def backtest(df, cible, n_test=5):
    """Entraine sur le passe, teste sur les n_test dernieres annees.
    Compare au modele naif 'derniere valeur connue'. Retourne MAPE (%) des deux."""
    if len(df) < n_test + 8:
        return None
    train, test = df.iloc[:-n_test], df.iloc[-n_test:]
    pred = _ajuster(train, cible).predict(test[["annee"]].to_numpy(dtype=float))
    reel = test[cible].to_numpy(dtype=float)
    naif = np.full_like(reel, train[cible].iloc[-1])
    mape = lambda p: float(np.mean(np.abs((reel - p) / reel)) * 100)
    return {"mape_tendance": mape(pred), "mape_naif": mape(naif), "n_test": n_test}


def prevoir(df, cible, horizon=5):
    """Tendance lineaire sur toute la serie, prolongee de `horizon` annees."""
    modele = _ajuster(df, cible)
    dernieres = int(df["annee"].max())
    futur = pd.DataFrame({"annee": range(dernieres + 1, dernieres + horizon + 1)})
    futur[cible] = modele.predict(futur[["annee"]].to_numpy(dtype=float))
    return futur


def production_scenario(rendement_kg_ha, superficie_ha):
    """Identite agronomique : production (t) = rendement (kg/ha) x superficie (ha) / 1000."""
    return rendement_kg_ha * superficie_ha / 1000.0
