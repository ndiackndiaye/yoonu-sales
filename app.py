"""Yoonu Data - Projet portfolio : Ventes et rentabilité d'une entreprise de distribution.

Lancer en local :  streamlit run app.py
Les données fournies sont FICTIVES. Tu peux importer ton propre fichier (mêmes colonnes).
"""
import base64
import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

import sales

VERT, GRIS, ROUGE = "#0F4C3A", "#8A8F94", "#B3261E"
RACINE = Path(__file__).parent
DONNEES = RACINE / "data" / "ventes_distribution_FICTIF.csv"

st.set_page_config(page_title="Yoonu Sales - Ventes et rentabilité", page_icon="📈", layout="wide")
components.html(
    "<script>const d=window.parent.document.documentElement;"
    "d.lang='fr';d.setAttribute('translate','no');</script>",
    height=0,
)


def logo_html():
    chemin = RACINE / "assets" / "logo.svg"
    if not chemin.exists():
        return ""
    b64 = base64.b64encode(chemin.read_bytes()).decode()
    return f'<img src="data:image/svg+xml;base64,{b64}" style="width:100%;border-radius:8px" alt="Yoonu Data">'


@st.cache_data
def charger_demo():
    return pd.read_csv(DONNEES, sep=";", encoding="utf-8-sig")


def lire_import(fichier):
    if fichier.name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(fichier)
    contenu = fichier.getvalue()
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(contenu), sep=None, engine="python", encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("encodage illisible")


def formater(df, colonnes_fcfa=(), colonnes_pct=()):
    d = df.copy()
    for c in colonnes_fcfa:
        d[c] = d[c].round(0)
    for c in colonnes_pct:
        d[c] = d[c].round(1)
    return d


# ---------- Barre latérale ----------
if logo_html():
    st.sidebar.markdown(logo_html(), unsafe_allow_html=True)
st.sidebar.markdown("**Ventes et rentabilité**")
import_ = st.sidebar.file_uploader("Importer mon fichier (optionnel)", type=["csv", "xlsx", "xls"])
try:
    brut = lire_import(import_) if import_ else charger_demo()
    df_tout, infos = sales.preparer(brut)
except Exception as e:
    st.error(f"Fichier non utilisable : {e}")
    st.stop()
if df_tout.empty:
    st.error("Aucune ligne exploitable dans ce fichier.")
    st.stop()
demo = import_ is None

st.sidebar.divider()
dmin, dmax = df_tout["Date"].min().date(), df_tout["Date"].max().date()
periode = st.sidebar.date_input("Période", value=(dmin, dmax), min_value=dmin, max_value=dmax)
regions = st.sidebar.multiselect("Régions", sorted(df_tout["Region"].unique()))
categories = st.sidebar.multiselect("Catégories de produits", sorted(df_tout["Categorie"].unique()))
types = st.sidebar.multiselect("Types de client", sorted(df_tout["Type_client"].unique()))

base = df_tout
if regions:
    base = base[base["Region"].isin(regions)]
if categories:
    base = base[base["Categorie"].isin(categories)]
if types:
    base = base[base["Type_client"].isin(types)]
if isinstance(periode, tuple) and len(periode) == 2:
    debut, fin = pd.Timestamp(periode[0]), pd.Timestamp(periode[1])
else:
    debut, fin = pd.Timestamp(dmin), pd.Timestamp(dmax)
df = base[(base["Date"] >= debut) & (base["Date"] <= fin + pd.Timedelta(days=1) - pd.Timedelta(seconds=1))]
if df.empty:
    st.warning("Aucune vente pour ces filtres. Élargis la période ou retire un filtre.")
    st.stop()
prec = base[(base["Date"] >= debut - pd.DateOffset(years=1)) & (base["Date"] <= fin + pd.Timedelta(days=1) - pd.Timedelta(seconds=1) - pd.DateOffset(years=1))]

# ---------- En-tête ----------
st.title("Ventes et rentabilité")
if demo:
    st.info("Projet de démonstration Yoonu Data : toutes les données (clients, produits, prix) sont **fictives**.")
st.caption(f"{len(df):,} lignes de vente analysées du {debut:%d/%m/%Y} au {fin:%d/%m/%Y}. Comparaison avec la même période un an plus tôt quand elle existe.".replace(",", " "))

k, kp = sales.kpis(df), sales.kpis(prec) if len(prec) else None
d_ca = sales.delta_pct(k["ca"], kp["ca"]) if kp else None
d_marge = sales.delta_pct(k["marge"], kp["marge"]) if kp else None
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Chiffre d'affaires", sales.fcfa(k["ca"]), None if d_ca is None else f"{d_ca:+.1f} % sur 1 an")
c2.metric("Marge brute", sales.fcfa(k["marge"]), None if d_marge is None else f"{d_marge:+.1f} % sur 1 an")
c3.metric("Taux de marge", f"{k['taux']:.1f} %", None if not kp else f"{k['taux'] - kp['taux']:+.1f} point(s)")
c4.metric("Factures", f"{k['factures']:,}".replace(",", " "))
c5.metric("Panier moyen", sales.fcfa(k["panier"]))

produits = sales.par_produit(df)
clients = sales.par_client(df)
risque = sales.clients_a_risque(base, df_tout["Date"].max())

t1, t2, t3, t4, t5 = st.tabs(["Vue d'ensemble", "Produits et marges", "Clients", "Recommandations", "Fiche projet"])

with t1:
    mensuel = df.groupby("Mois")[["CA", "Marge"]].sum().reset_index()
    fm = px.bar(mensuel, x="Mois", y="CA", color_discrete_sequence=[GRIS], title="Chiffre d'affaires et marge par mois (FCFA)")
    fm.add_scatter(x=mensuel["Mois"], y=mensuel["Marge"], mode="lines+markers", name="Marge", line=dict(color=VERT, width=3))
    st.plotly_chart(fm)
    a, b = st.columns(2)
    reg = df.groupby("Region")["CA"].sum().sort_values(ascending=False).reset_index()
    a.plotly_chart(px.bar(reg, x="Region", y="CA", color_discrete_sequence=[VERT], title="Chiffre d'affaires par région (FCFA)"))
    cat = df.groupby("Categorie").agg(CA=("CA", "sum"), Marge=("Marge", "sum")).reset_index()
    cat["Taux de marge (%)"] = (cat["Marge"] / cat["CA"] * 100).round(1)
    b.plotly_chart(px.bar(cat, x="Categorie", y="Taux de marge (%)", color_discrete_sequence=[GRIS], title="Taux de marge par catégorie (%)"))
    com = df.assign(_p=df["Remise_pct"] * df["CA"]).groupby("Commercial").agg(CA=("CA", "sum"), _p=("_p", "sum")).reset_index()
    com["Remise moyenne (%)"] = (com["_p"] / com["CA"]).round(1)
    st.plotly_chart(px.bar(com.sort_values("Remise moyenne (%)"), x="Remise moyenne (%)", y="Commercial", orientation="h",
                           color_discrete_sequence=[VERT], title="Remise moyenne accordée par commercial (%)"))

with t2:
    faible = produits.sort_values("Taux_marge")
    f = px.bar(faible, x="Taux_marge", y="Produit", orientation="h", color_discrete_sequence=[VERT],
               title="Taux de marge par produit (%)")
    f.update_layout(height=450)
    st.plotly_chart(f)
    aff = formater(produits, ["CA", "Marge", "Quantite"], ["Remise_moy", "Taux_marge"])
    aff.columns = ["Produit", "Catégorie", "CA (FCFA)", "Marge (FCFA)", "Quantité", "Remise moyenne %", "Taux de marge %"]
    st.dataframe(aff, hide_index=True)

with t3:
    n20, part20 = sales.concentration(clients)
    st.markdown(f"**{n20} clients sur {len(clients)}** (les 20 % les plus importants) réalisent **{part20:.0f} %** du chiffre d'affaires.")
    top = clients.head(15).sort_values("CA")
    st.plotly_chart(px.bar(top, x="CA", y="Client", orientation="h", color_discrete_sequence=[VERT],
                           title="Les 15 meilleurs clients (FCFA)"))
    st.subheader("Clients à relancer")
    st.caption("Inactifs depuis plus de 60 jours, ou dont les achats ont baissé de plus de 50 % sur les 90 derniers jours par rapport aux 90 jours précédents. Calculé sur tout l'historique, hors filtre de période.")
    if risque.empty:
        st.success("Aucun client à relancer avec ces critères.")
    else:
        r = risque[["Client", "Type_client", "Region", "Dernier_achat", "Jours_sans_achat", "CA_90j_precedents", "CA_90j", "Signal"]].copy()
        r["Dernier_achat"] = r["Dernier_achat"].dt.strftime("%d/%m/%Y")
        r[["CA_90j_precedents", "CA_90j"]] = r[["CA_90j_precedents", "CA_90j"]].round(0)
        r.columns = ["Client", "Type", "Région", "Dernier achat", "Jours sans achat", "CA 90 j précédents", "CA 90 derniers j", "Signal"]
        st.dataframe(r, hide_index=True)
        st.download_button("Télécharger la liste (CSV)", r.to_csv(index=False, sep=";").encode("utf-8-sig"),
                           file_name="clients_a_relancer.csv", mime="text/csv")

with t4:
    st.subheader("Ce que nous recommandons à la direction")
    for i, rec in enumerate(sales.recommandations(df, produits, clients, risque), start=1):
        st.markdown(f"{i}. {rec}")
    st.caption("Les recommandations sont calculées à partir des résultats affichés et changent avec les filtres.")

with t5:
    st.markdown(f"""
**Problème métier.** Une entreprise de distribution vend à des boutiques, supermarchés, grossistes et restaurants dans 5 régions. Elle connaît son chiffre d'affaires, mais pas où elle gagne ou perd de l'argent, ni quels clients sont en train de partir.

**Problématique analytique.** Comment mesurer la rentabilité réelle par produit, client, région et commercial, et repérer à temps les clients à risque et les remises excessives ?

**Données.** Journal de ventes **fictif** : date, facture, client, type de client, région, commercial, produit, catégorie, quantité, prix, coût, remise.

**Méthodologie.**
1. Nettoyage : doublons, dates, nombres.
2. Calcul du chiffre d'affaires après remise, du coût et de la marge pour chaque ligne.
3. Comparaison avec la même période un an plus tôt.
4. Concentration des ventes : part du chiffre d'affaires des 20 % meilleurs clients.
5. Détection des clients à relancer : inactifs ou en forte baisse sur 90 jours.
6. Analyse des remises par commercial.

**Outils.** Python, pandas, Plotly, Streamlit, GitHub.

**Résultats (filtres actuels).** Chiffre d'affaires de {sales.fcfa(k['ca'])}, taux de marge de {k['taux']:.1f} %, {len(risque)} client(s) à relancer.

**Limites.** La marge calculée est une marge brute (prix de vente moins coût d'achat). Elle n'inclut pas le transport, les salaires ni les autres charges. Les clients à relancer sont des signaux à confirmer par un appel, pas des certitudes.
""")
