import pandas as pd
import streamlit as st
from supabase import create_client

from etl import charger_vers_supabase
from modele import backtest, prevoir, production_scenario

st.set_page_config(page_title="AgriPredict Bénin", layout="wide")
st.title("AgriPredict Bénin")
st.markdown(
    "Pipeline de données agricoles : collecte automatisée des séries officielles du Bénin "
    "(FAOSTAT via l'API de la Banque Mondiale), stockage PostgreSQL (Supabase), "
    "prévision de tendance et simulateur de scénario."
)

CLES = ["SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_KEY"]


def secret(nom):
    try:
        return st.secrets[nom]
    except Exception:
        return None


manquantes = [k for k in CLES if not secret(k)]
if manquantes:
    st.error("Secrets manquants dans Streamlit Cloud : " + ", ".join(manquantes))
    st.stop()


@st.cache_resource
def client_lecture():
    return create_client(secret("SUPABASE_URL"), secret("SUPABASE_ANON_KEY"))


@st.cache_data(ttl=600)
def lire():
    res = client_lecture().table("agri_benin_fao").select("*").order("annee").execute()
    return pd.DataFrame(res.data)


st.sidebar.header("Pipeline ETL")
if st.sidebar.button("Synchroniser avec l'API FAO / Banque Mondiale"):
    try:
        with st.spinner("Extraction et chargement en cours..."):
            ecriture = create_client(secret("SUPABASE_URL"), secret("SUPABASE_SERVICE_KEY"))
            n = charger_vers_supabase(ecriture)
            st.cache_data.clear()
        st.sidebar.success(f"{n} années synchronisées.")
    except Exception as e:
        st.sidebar.error(f"Échec de la synchronisation : {e}")

try:
    df = lire()
except Exception as e:
    st.error(f"Lecture de la base impossible : {e}")
    st.stop()

if df.empty:
    st.warning("La base est vide. Cliquez sur le bouton de synchronisation dans le menu de gauche.")
    st.stop()

NUM = ["rendement_cereales_kg_ha", "production_cereales_tonnes", "superficie_cereales_ha"]
df[NUM] = df[NUM].astype(float)
df["annee"] = df["annee"].astype(int)
df = df.sort_values("annee").reset_index(drop=True)

st.sidebar.caption(f"Données : {df['annee'].min()} à {df['annee'].max()} ({len(df)} années)")

onglet1, onglet2, onglet3 = st.tabs(["Données historiques", "Prévision de tendance", "Simulateur de scénario"])

with onglet1:
    c1, c2 = st.columns(2)
    c1.subheader("Production céréalière (tonnes)")
    c1.line_chart(df.set_index("annee")["production_cereales_tonnes"])
    c2.subheader("Rendement céréalier (kg/ha)")
    c2.line_chart(df.set_index("annee")["rendement_cereales_kg_ha"])
    st.subheader("Superficie céréalière (ha)")
    st.line_chart(df.set_index("annee")["superficie_cereales_ha"])
    st.dataframe(df[["annee"] + NUM].sort_values("annee", ascending=False), hide_index=True)

with onglet2:
    cible_nom = {
        "Production (tonnes)": "production_cereales_tonnes",
        "Rendement (kg/ha)": "rendement_cereales_kg_ha",
        "Superficie (ha)": "superficie_cereales_ha",
    }
    choix = st.selectbox("Variable à prévoir", list(cible_nom))
    horizon = st.slider("Horizon (années)", 1, 10, 5)
    cible = cible_nom[choix]

    futur = prevoir(df, cible, horizon)
    hist = df.set_index("annee")[[cible]].rename(columns={cible: "Observé"})
    proj = futur.set_index("annee")[[cible]].rename(columns={cible: "Projection"})
    st.line_chart(pd.concat([hist, proj], axis=1))
    st.dataframe(futur.rename(columns={cible: choix}), hide_index=True)

    bt = backtest(df, cible)
    st.subheader("Fiabilité du modèle")
    if bt is None:
        st.info("Série trop courte pour un test de validation.")
    else:
        m1, m2 = st.columns(2)
        m1.metric(f"Erreur du modèle de tendance (MAPE, {bt['n_test']} dernières années)", f"{bt['mape_tendance']:.1f} %")
        m2.metric("Erreur du modèle naïf (dernière valeur connue)", f"{bt['mape_naif']:.1f} %")
        if bt["mape_tendance"] < bt["mape_naif"]:
            st.caption("Le modèle de tendance fait mieux que la référence naïve sur la période de test.")
        else:
            st.caption("Le modèle de tendance ne fait pas mieux que la référence naïve sur la période de test : "
                       "la projection est à interpréter avec prudence.")
    st.caption("Régression linéaire sur l'année, validée sur les dernières années retenues à l'écart de l'entraînement. "
               "Les chocs climatiques et économiques ne sont pas modélisés.")

with onglet3:
    st.markdown("Production (t) = rendement (kg/ha) × superficie (ha) ÷ 1000. "
                "Ajustez les deux leviers pour comparer à la dernière année observée.")
    dern = df.iloc[-1]
    r_lo, r_hi = float(df[NUM[0]].min()) * 0.8, float(df[NUM[0]].max()) * 1.3
    s_lo, s_hi = float(df[NUM[2]].min()) * 0.8, float(df[NUM[2]].max()) * 1.3
    rend = st.slider("Rendement (kg/ha)", r_lo, r_hi, float(dern[NUM[0]]), step=10.0)
    sup = st.slider("Superficie céréalière (ha)", s_lo, s_hi, float(dern[NUM[2]]), step=5000.0)
    prod = production_scenario(rend, sup)
    ref = float(dern[NUM[1]])
    st.metric("Production du scénario", f"{prod:,.0f} tonnes".replace(",", " "),
              delta=f"{(prod - ref):+,.0f} t vs {int(dern['annee'])}".replace(",", " "))
