import pandas as pd
import streamlit as st
from supabase import create_client

from etl import charger_vers_supabase
from modele import prevoir, production_scenario

st.set_page_config(page_title="AgriPredict Bénin", layout="wide")
st.title("AgriPredict Bénin")
st.markdown(
    "Analyse et prévision de la production céréalière du Bénin à partir des données officielles de la FAO. "
    "Les séries sont collectées automatiquement par l'interface de la Banque mondiale, "
    "stockées dans une base PostgreSQL sur Supabase, puis utilisées pour comparer plusieurs modèles "
    "de prévision et simuler des scénarios."
)

CLES = ["SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_KEY"]


def secret(nom):
    try:
        return st.secrets[nom]
    except Exception:
        return None


manquantes = [k for k in CLES if not secret(k)]
if manquantes:
    st.error("Secrets manquants dans Streamlit Cloud, " + ", ".join(manquantes))
    st.stop()


@st.cache_resource
def client_lecture():
    return create_client(secret("SUPABASE_URL"), secret("SUPABASE_ANON_KEY"))


@st.cache_data(ttl=600)
def lire():
    res = client_lecture().table("agri_benin_fao").select("*").order("annee").execute()
    return pd.DataFrame(res.data)


st.sidebar.header("Pipeline ETL")
if st.sidebar.button("Synchroniser les données officielles"):
    try:
        with st.spinner("Extraction et chargement en cours..."):
            ecriture = create_client(secret("SUPABASE_URL"), secret("SUPABASE_SERVICE_KEY"))
            n = charger_vers_supabase(ecriture)
            st.cache_data.clear()
        st.sidebar.success(f"{n} années synchronisées.")
    except Exception as e:
        st.sidebar.error(f"Échec de la synchronisation. Détail technique, {e}")

try:
    df = lire()
except Exception as e:
    st.error(f"Lecture de la base impossible. Détail technique, {e}")
    st.stop()

if df.empty:
    st.warning("La base est vide. Cliquez sur le bouton de synchronisation dans le menu de gauche.")
    st.stop()

NUM = ["rendement_cereales_kg_ha", "production_cereales_tonnes", "superficie_cereales_ha"]
df[NUM] = df[NUM].astype(float)
df["annee"] = df["annee"].astype(int)
df = df.sort_values("annee").reset_index(drop=True)

st.sidebar.caption(f"Données de {df['annee'].min()} à {df['annee'].max()}, soit {len(df)} années")

onglet1, onglet2, onglet3 = st.tabs(["Données historiques", "Prévision de tendance", "Simulateur de scénario"])

with onglet1:
    c1, c2 = st.columns(2)
    c1.subheader("Production céréalière en tonnes")
    c1.line_chart(df.assign(annee=df["annee"].astype(str)).set_index("annee")["production_cereales_tonnes"])
    c2.subheader("Rendement céréalier en kilos par hectare")
    c2.line_chart(df.assign(annee=df["annee"].astype(str)).set_index("annee")["rendement_cereales_kg_ha"])
    st.subheader("Superficie céréalière en hectares")
    st.line_chart(df.assign(annee=df["annee"].astype(str)).set_index("annee")["superficie_cereales_ha"])
    st.dataframe(df[["annee"] + NUM].sort_values("annee", ascending=False), hide_index=True)

with onglet2:
    cible_nom = {
        "Production en tonnes": "production_cereales_tonnes",
        "Rendement en kilos par hectare": "rendement_cereales_kg_ha",
        "Superficie en hectares": "superficie_cereales_ha",
    }
    choix = st.selectbox("Variable à prévoir", list(cible_nom))
    horizon = st.slider("Horizon en années", 1, 10, 5)
    cible = cible_nom[choix]

    futur, nom_modele, scores = prevoir(df, cible, horizon)
    hist = df.assign(annee=df["annee"].astype(str)).set_index("annee")[[cible]].rename(columns={cible: "Observé"})
    proj = futur.assign(annee=futur["annee"].astype(str)).set_index("annee")[[cible]].rename(columns={cible: "Projection"})
    st.line_chart(pd.concat([hist.tail(40), proj], axis=0))
    affichage = futur.copy()
    affichage[cible] = affichage[cible].round(0).astype("int64")
    affichage["annee"] = affichage["annee"].astype(str)
    st.dataframe(affichage.rename(columns={"annee": "Année", cible: choix}), hide_index=True)

    st.subheader("Choix du modèle")
    if scores is None:
        st.info("Série trop courte pour comparer les modèles.")
    else:
        st.markdown(f"Modèle retenu automatiquement, **{nom_modele}**")
        tableau = pd.DataFrame(
            {"Modèle": list(scores), "Erreur moyenne (MAPE, %)": [round(v, 1) for v in scores.values()]}
        ).sort_values("Erreur moyenne (MAPE, %)")
        st.dataframe(tableau, hide_index=True)
        if nom_modele.startswith("Référence naïve"):
            st.caption("Aucun modèle de tendance ne fait mieux que la dernière valeur connue sur cette variable. "
                       "La projection reste plate et doit être interprétée avec prudence.")
    st.caption("Chaque modèle est testé sur le passé. Il est entraîné sur les données anciennes puis il prévoit les 3 années "
               "suivantes. Ce test est répété sur 8 dates récentes. Les chocs climatiques et économiques ne sont pas modélisés.")

with onglet3:
    st.markdown("La production en tonnes est égale au rendement en kilos par hectare multiplié par la superficie en hectares, divisé par 1000. "
                "Ajustez les deux leviers pour comparer à la dernière année observée.")
    dern = df.iloc[-1]
    r_lo, r_hi = float(df[NUM[0]].min()) * 0.8, float(df[NUM[0]].max()) * 1.3
    s_lo, s_hi = float(df[NUM[2]].min()) * 0.8, float(df[NUM[2]].max()) * 1.3
    rend = st.slider("Rendement en kilos par hectare", r_lo, r_hi, float(dern[NUM[0]]), step=10.0, format="%.0f")
    sup = st.slider("Superficie céréalière en hectares", s_lo, s_hi, float(dern[NUM[2]]), step=5000.0, format="%.0f")
    prod = production_scenario(rend, sup)
    ref = float(dern[NUM[1]])
    st.metric("Production du scénario", f"{prod:,.0f} tonnes".replace(",", " "),
              delta=f"{(prod - ref):+,.0f} t vs {int(dern['annee'])}".replace(",", " "))
