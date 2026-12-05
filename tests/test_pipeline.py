import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import numpy as np, pandas as pd, pytest
import etl, modele

def fake_series(vals, pages=1):
    """vals: dict annee->valeur. Format identique a l'API Banque Mondiale (plus recent d'abord)."""
    items = [{"indicator": {}, "country": {}, "date": str(a), "value": v}
             for a, v in sorted(vals.items(), reverse=True)]
    chunks = [items[i::pages] for i in range(pages)] if pages > 1 else [items]
    return [[{"page": i + 1, "pages": pages, "per_page": 100, "total": len(items)}, c]
            for i, c in enumerate(chunks)]

class FakeResp:
    def __init__(self, p): self.p = p
    def raise_for_status(self): pass
    def json(self): return self.p

class FakeSession:
    def __init__(self, data, pages=1):
        self.data, self.pages, self.calls = data, pages, []
    def get(self, url, params=None, timeout=None):
        code = url.rsplit("/", 1)[1]
        self.calls.append((url, params))
        return FakeResp(fake_series(self.data[code], self.pages)[params["page"] - 1])

def donnees(n=30, fin=2022):
    ans = range(fin - n + 1, fin + 1)
    rng = np.random.default_rng(0)
    y = {a: 1000 + 25 * (a - ans[0]) + rng.normal(0, 30) for a in ans}
    s = {a: 700000 + 15000 * (a - ans[0]) + rng.normal(0, 8000) for a in ans}
    p = {a: y[a] * s[a] / 1000 for a in ans}
    return {"AG.YLD.CREL.KG": y, "AG.PRD.CREL.MT": p, "AG.LND.CREL.HA": s}

def test_collecte_ok_et_types_json():
    lignes = etl.collecter_donnees(FakeSession(donnees()))
    assert len(lignes) == 30
    json.dumps(lignes)  # doit etre serialisable
    assert set(lignes[0]) == {"annee", *etl.COLONNES}
    assert isinstance(lignes[0]["annee"], int)
    assert [l["annee"] for l in lignes] == sorted(l["annee"] for l in lignes)

def test_pagination():
    s = FakeSession(donnees(), pages=3)
    assert len(etl.collecter_donnees(s)) == 30
    assert len(s.calls) == 9 and s.calls[0][0].startswith("https://api.worldbank.org/v2/country/BEN/indicator/")

def test_annees_incompletes_exclues():
    d = donnees(); d["AG.LND.CREL.HA"][2022] = None; d["AG.YLD.CREL.KG"][2000] = None
    lignes = etl.collecter_donnees(FakeSession(d))
    ans = {l["annee"] for l in lignes}
    assert 2022 not in ans and 2000 not in ans and len(lignes) == 28

def test_reponse_erreur_api():
    class Bad(FakeSession):
        def get(self, url, params=None, timeout=None):
            return FakeResp([{"message": [{"id": "120", "value": "Invalid value"}]}])
    with pytest.raises(ValueError):
        etl.collecter_donnees(Bad(donnees()))

def test_indicateur_vide():
    d = donnees(); d["AG.LND.CREL.HA"] = {a: None for a in d["AG.LND.CREL.HA"]}
    with pytest.raises(ValueError):
        etl.collecter_donnees(FakeSession(d))

def test_upsert_appel():
    class T:
        def upsert(self, rows, on_conflict=None): self.rows, self.oc = rows, on_conflict; return self
        def execute(self): return self
    class C:
        def __init__(self): self.t = T()
        def table(self, n): assert n == "agri_benin_fao"; return self.t
    c = C()
    assert etl.charger_vers_supabase(c, FakeSession(donnees())) == 30
    assert c.t.oc == "annee"

def df_test():
    l = etl.collecter_donnees(FakeSession(donnees()))
    return pd.DataFrame(l)

def test_modele():
    df = df_test()
    f = modele.prevoir(df, "rendement_cereales_kg_ha", 5)
    assert list(f["annee"]) == list(range(2023, 2028))
    assert f["rendement_cereales_kg_ha"].iloc[-1] > df["rendement_cereales_kg_ha"].iloc[-1]
    bt = modele.backtest(df, "rendement_cereales_kg_ha")
    assert bt["mape_tendance"] < bt["mape_naif"]
    assert modele.backtest(df.head(10), "rendement_cereales_kg_ha") is None
    assert modele.production_scenario(1000, 500000) == 500000
