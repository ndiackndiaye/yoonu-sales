# Yoonu Sales : ventes et rentabilité d'une entreprise de distribution

Projet de portfolio Yoonu Data. Données fictives incluses (`data/ventes_distribution_FICTIF.csv`).

## Lancer en local
```bash
python -m venv .venv
# Windows : .venv\Scripts\activate    |    Mac/Linux : source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Format du fichier importé
Obligatoires : `Date, Facture, Client, Region, Produit, Categorie, Quantite, Prix_unitaire_FCFA, Cout_unitaire_FCFA`.
Facultatives : `Type_client, Commercial, Remise_pct`.

## Mettre en ligne (gratuit)
1. Nouveau dépôt GitHub public `yoonu-sales` (données fictives uniquement).
2. share.streamlit.io > Create app > dépôt `yoonu-sales`, branche `main`, fichier `app.py`.
