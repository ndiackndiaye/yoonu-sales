"""Logique métier du projet « Ventes et rentabilité » (sans interface)."""
import numpy as np
import pandas as pd

REQUISES = ["Date", "Facture", "Client", "Region", "Produit", "Categorie",
            "Quantite", "Prix_unitaire_FCFA", "Cout_unitaire_FCFA"]


def fcfa(n):
    return f"{int(round(n)):,}".replace(",", " ") + " FCFA"


def preparer(df):
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    manquantes = [c for c in REQUISES if c not in df.columns]
    if manquantes:
        raise ValueError("Colonnes manquantes : " + ", ".join(manquantes))
    for c, defaut in [("Type_client", "Non renseigné"), ("Commercial", "Non renseigné")]:
        if c not in df.columns:
            df[c] = defaut
        df[c] = df[c].astype("string").str.strip().fillna(defaut).astype(str)
    if "Remise_pct" not in df.columns:
        df["Remise_pct"] = 0.0
    for c in ["Client", "Region", "Produit", "Categorie", "Facture"]:
        df[c] = df[c].astype("string").str.strip().astype(str)
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    for c in ["Quantite", "Prix_unitaire_FCFA", "Cout_unitaire_FCFA", "Remise_pct"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["Remise_pct"] = df["Remise_pct"].fillna(0)
    avant = len(df)
    df = df.drop_duplicates()
    infos = {"doublons": avant - len(df)}
    df = df.dropna(subset=["Date", "Quantite", "Prix_unitaire_FCFA", "Cout_unitaire_FCFA"]).reset_index(drop=True)
    infos["lignes"] = len(df)
    df["CA"] = df["Quantite"] * df["Prix_unitaire_FCFA"] * (1 - df["Remise_pct"] / 100)
    df["Cout"] = df["Quantite"] * df["Cout_unitaire_FCFA"]
    df["Marge"] = df["CA"] - df["Cout"]
    df["Mois"] = df["Date"].dt.to_period("M").dt.to_timestamp()
    return df, infos


def kpis(df):
    ca, marge = df["CA"].sum(), df["Marge"].sum()
    factures = df["Facture"].nunique()
    return {"ca": ca, "marge": marge, "taux": marge / ca * 100 if ca else 0.0,
            "factures": factures, "panier": ca / factures if factures else 0.0}


def delta_pct(actuel, precedent):
    return (actuel / precedent - 1) * 100 if precedent else None


def par_produit(df):
    g = df.groupby(["Produit", "Categorie"]).agg(CA=("CA", "sum"), Marge=("Marge", "sum"),
                                                 Quantite=("Quantite", "sum"), Remise_moy=("Remise_pct", "mean")).reset_index()
    g["Taux_marge"] = np.where(g["CA"] > 0, g["Marge"] / g["CA"] * 100, 0.0)
    return g.sort_values("CA", ascending=False).reset_index(drop=True)


def par_client(df):
    g = df.groupby(["Client", "Type_client", "Region"]).agg(CA=("CA", "sum"), Marge=("Marge", "sum"),
                                                            Factures=("Facture", "nunique")).reset_index()
    g["Taux_marge"] = np.where(g["CA"] > 0, g["Marge"] / g["CA"] * 100, 0.0)
    g = g.sort_values("CA", ascending=False).reset_index(drop=True)
    g["Part_cumulee"] = g["CA"].cumsum() / g["CA"].sum() * 100 if g["CA"].sum() else 0.0
    return g


def concentration(g, part_clients=0.2):
    """Part du CA réalisée par les 20 % meilleurs clients."""
    n = max(1, int(round(len(g) * part_clients)))
    total = g["CA"].sum()
    return n, (g["CA"].head(n).sum() / total * 100 if total else 0.0)


def clients_a_risque(df, date_ref, jours_inactif=60, baisse_pct=50):
    d90, d180 = date_ref - pd.Timedelta(days=90), date_ref - pd.Timedelta(days=180)
    g = df.groupby(["Client", "Type_client", "Region"]).agg(Dernier_achat=("Date", "max"), CA_total=("CA", "sum")).reset_index()
    rec = df[df["Date"] > d90].groupby("Client")["CA"].sum()
    prec = df[(df["Date"] <= d90) & (df["Date"] > d180)].groupby("Client")["CA"].sum()
    g["CA_90j"] = g["Client"].map(rec).fillna(0)
    g["CA_90j_precedents"] = g["Client"].map(prec).fillna(0)
    g["Jours_sans_achat"] = (date_ref - g["Dernier_achat"]).dt.days
    g["Variation_pct"] = np.where(g["CA_90j_precedents"] > 0, (g["CA_90j"] / g["CA_90j_precedents"] - 1) * 100, np.nan)
    inactif = g["Jours_sans_achat"] > jours_inactif
    baisse = g["Variation_pct"] < -baisse_pct
    g["Signal"] = np.where(inactif, "Inactif", np.where(baisse, "En baisse", ""))
    r = g[(g["Signal"] != "") & (g["CA_90j_precedents"] > 0)]
    return r.sort_values("CA_90j_precedents", ascending=False).reset_index(drop=True)


def recommandations(df, produits, clients, risque):
    recs = []
    k = kpis(df)
    n20, part20 = concentration(clients)
    recs.append(f"**Protéger les clients les plus importants.** Les {n20} meilleurs clients (20 %) réalisent {part20:.0f} % du chiffre d'affaires. Une visite ou un appel régulier de leur commercial est prioritaire.")
    if len(risque):
        perdu = risque["CA_90j_precedents"].sum()
        recs.append(f"**Relancer {len(risque)} client(s) inactifs ou en forte baisse.** Ils représentaient {fcfa(perdu)} sur les 90 jours précédents. Commencer par les plus gros : {', '.join(risque['Client'].head(3))}.")
    faibles = produits[(produits["Taux_marge"] < 8) & (produits["CA"] > 0)]
    if len(faibles):
        liste = ", ".join(f"{r.Produit} ({r.Taux_marge:.1f} %)" for r in faibles.head(3).itertuples())
        recs.append(f"**Revoir les prix ou les remises** des produits à faible marge : {liste}. Chaque point de remise supplémentaire y réduit directement le bénéfice.")
    w = df.assign(_p=df["Remise_pct"] * df["CA"]).groupby("Commercial")[["_p", "CA"]].sum()
    rem = (w["_p"] / w["CA"]).dropna()
    rem = rem[rem.index != "Non renseigné"]
    if len(rem) >= 3 and rem.max() - rem.median() >= 3:
        recs.append(f"**Encadrer les remises :** celles de {rem.idxmax()} (moyenne {rem.max():.1f} %) dépassent nettement celles de ses collègues (médiane {rem.median():.1f} %). Mettre en place des plafonds et une validation au-delà.")
    recs.append(f"**Suivre chaque mois** le taux de marge (actuellement {k['taux']:.1f} %), les clients inactifs et les remises, avec un rapport automatique envoyé à la direction.")
    return recs
