# app/pages/Saisie.py

import subprocess
import sys
import time

import pandas as pd
import streamlit as st
from sqlalchemy import text

from app.components.database import get_engine
from core import config
from core.constants import MovementType

# ── 1. CONFIGURATION PAGE ───────────────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Saisie", page_icon="✍️", layout="wide")


# ── 2. SQL ──────────────────────────────────────────────────────────────────────────────────────────────

# Connection à la DB
engine = get_engine()

# Chargement des données (mise en cache pour la rapidité)
@st.cache_data
def load_data():
    """Charge les portefeuilles et les lignes de détention actives."""
    query_portfolios = """
        SELECT portfolio_id, institution_name, wrapper_type
        FROM portfolio
        WHERE is_active
        ORDER BY portfolio_id
    """
    portfolios_df = pd.read_sql(query_portfolios, engine)

    query_holdings = """
        SELECT h.holding_id, h.portfolio_id, a.asset_name, a.is_cash
        FROM holding h
        INNER JOIN asset a ON a.asset_id = h.asset_id
        WHERE h.is_active
        ORDER BY h.holding_id
    """
    holdings_df = pd.read_sql(query_holdings, engine)

    return portfolios_df, holdings_df

portfolio_list_df, holding_list_df = load_data()


# ── 3. CREATION DES LISTE DEROULANTES ──────────────────────────────────────────────────────────────────────

# Poches cash : une par portefeuille qui en possède une
cash_holdings_df = holding_list_df[holding_list_df['is_cash']]
# L'établissement est sur portfolio : jointure pour construire le libellé
cash_holdings_df = cash_holdings_df.merge(portfolio_list_df[['portfolio_id', 'institution_name']], on='portfolio_id')
cash_holdings_df['cash_label'] = cash_holdings_df['institution_name'] + " - " + cash_holdings_df['asset_name']

# Enveloppes d'investissement : les livrets n'ont pas de titres à saisir
securities_portfolios_df = portfolio_list_df[portfolio_list_df['wrapper_type'] != 'LIVRET'].copy()
securities_portfolios_df['securities_label'] = securities_portfolios_df['institution_name'] + " - " + securities_portfolios_df['wrapper_type']

# Options des menus déroulants
cash_account_options       = cash_holdings_df['cash_label'].tolist()
securities_account_options = securities_portfolios_df['securities_label'].tolist()

# Types de mouvement proposés (libellés affichés, convertis en codes BDD à l'enregistrement)
cash_types       = ["Dépôt", "Retrait", "Ajustement", "Intérêts"]
securities_types = ["Achat", "Vente", "Ajustement", "Abondement", "Dividende"]

# Libellé affiché -> code enregistré en base
MOVEMENT_CODES = {
    "Dépôt": MovementType.APPORT, "Retrait": MovementType.RETRAIT, "Intérêts": MovementType.INTERET,
    "Achat": MovementType.ACHAT, "Vente": MovementType.VENTE, "Ajustement": MovementType.AJUSTEMENT,
    "Abondement": MovementType.ABONDEMENT, "Dividende": MovementType.DIVIDENDE,
}


# ── 4. BLOC TITRE ───────────────────────────────────────────────────────────────────────────────────────────

#st.markdown("<h1 style='text-align: center; margin-bottom: 40px;'>🏛️ Personnal Finance Tracker 🏛️</h1>", unsafe_allow_html=True)
st.markdown("<h1 style='text-align: center;'>✍️ Saisie</h2>", unsafe_allow_html=True)

st.divider()


# ── 5. MENU ─────────────────────────────────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("⚙️ Menu")

    selected_view = st.sidebar.radio("Choix", ["💸 Flux Cash", "📈 Titres"], label_visibility="collapsed")

    st.divider()

    # Bouton de mise à jour manuelle des fonds PEE (lance import_bank_files.py en subprocess)
    if st.button("🔄 MAJ PEE"):
        result = subprocess.run(
            [sys.executable, "-m", "pipelines.etl.import_bank_files"],
            capture_output=True, text=True,
            cwd=config.PROJECT_ROOT,
        )
        st.cache_data.clear()
        summary = "  \n".join(result.stdout.splitlines())  # retour à la ligne en markdown
        if result.returncode != 0:
            st.error("⚠️ Erreur pendant l'import")
            st.text(result.stdout + result.stderr)
        elif "non trouvé" in result.stdout:
            st.warning("⚠️ Fichiers absents")
            st.caption(summary)
        elif "lignes ajoutées" in result.stdout:
            st.success("🚀 Données importées")
            st.caption(summary)
        else:
            st.info("Rien de nouveau à importer")
            st.caption(summary)
        time.sleep(8)
        st.rerun()
    st.caption("⚠️ Télécharger CSV avant MAJ")


# ── 6. CASH ───────────────────────────────────────────────────────────────────────────────

if selected_view == "💸 Flux Cash":

    # Ligne 1
    col1, col2, col3 = st.columns([0.5, 2, 0.5])
    with col2:
        selected_cash_account = st.selectbox("Compte", cash_account_options)
        # On récupère tout d'un coup 
        selection    = cash_holdings_df[cash_holdings_df['cash_label'] == selected_cash_account].iloc[0]
        holding_id   = selection['holding_id']
        portfolio_id = selection['portfolio_id'] # Utile pour les frais/banque plus tard
        product_name = selection['asset_name'] # Pour l'affichage popup

    # Ligne 2
    col4, col5, col6 = st.columns(3)
    with col4:
        movement_date = st.date_input("Date de l'opération")
    with col5:
        shares_input = st.text_input("Montant", value="0", help="Saisir un montant positif, le signe est géré automatiquement")
        try:
            shares = float(shares_input.replace(',', '.'))
        except ValueError:
            st.error("⚠️ Montant invalide")
            shares = None
    with col6:
        movement_type = st.selectbox("Type", cash_types)

    # Valeurs fixes pour le cash
    price = 1
    fees = 0


# ── 7. ACTIONS ───────────────────────────────────────────────────────────────────────────────       

elif selected_view == "📈 Titres":

    # Ligne 1
    col1, col2, col3 = st.columns(3)
    with col1:
        selected_account = st.selectbox("Enveloppe", securities_account_options)
        portfolio_id = securities_portfolios_df[securities_portfolios_df['securities_label'] == selected_account]['portfolio_id'].values[0]
        
    with col2:
        portfolio_holdings_df = holding_list_df[(holding_list_df['portfolio_id'] == portfolio_id) & (~holding_list_df['is_cash'])]
        product_name = st.selectbox("Placement", portfolio_holdings_df['asset_name'].tolist())
        holding_id   = portfolio_holdings_df[portfolio_holdings_df['asset_name'] == product_name]['holding_id'].values[0]
        
    with col3:
        movement_type = st.selectbox("Type", securities_types)

    # Ligne 2
    col4, col5, col6 , col7 = st.columns(4)
    with col4:
        movement_date = st.date_input("Date de l'opération")
    with col5:
        shares_input = st.text_input("Nombre de parts", value="0", help="Saisir une valeur positive — le signe est appliqué automatiquement")
        try:
            shares = float(shares_input.replace(',', '.'))
        except ValueError:
            st.error("⚠️ Nombre de parts invalide")
            shares = None
    with col6:
        price_input = st.text_input("Prix de la part", value="0")
        try:
            price = float(price_input.replace(',', '.'))
        except ValueError:
            st.error("⚠️ Prix invalide")
            price = None
    with col7:
        fees_input = st.text_input("Frais", value="0")
        try:
            fees = float(fees_input.replace(',', '.'))
        except ValueError:
            st.error("⚠️ Frais invalide")
            fees = None


# ── 8. AJOUT EN BASE ───────────────────────────────────────────────────────────────────────────────

# POP UP DE CONFIRMATION
@st.dialog("Confirmer l'opération") # crée la popup
def confirm_operation(target_holding_id, op_date, quantity, op_fees, op_type, op_price, category, op_product_name, cash_holding_id=None):
    # Gestion de la syntaxe "réelle vs DB"
    db_type = MOVEMENT_CODES[op_type]

    # Gestion des ventes / retrait à passer en négatif
    if op_type in ["Vente", "Retrait"]:
        # On force le négatif quoi qu'il arrive
        signed_quantity = -abs(quantity)
    elif op_type in ["Ajustement"]:
        # On garde le signe saisi par l'utilisateur (permet de corriger + ou -)
        signed_quantity = quantity
    else:
        # Pour les achats/dépôts, on force le positif
        signed_quantity = abs(quantity)

    # On adapte l'affichage selon si c'est du Cash ou des Actions
    if category == "💸 Flux Cash":
        # Affichage pour le CASH
        st.write(f"## 💸 Enregistrer un **{op_type}**")
        st.info(f"Montant : **{quantity}€**")
        st.write(f"### 🏛️ {op_product_name}")
    else:
        # Affichage pour les ACTIONS
        st.write(f"## 📈 Enregistrer un **{op_type}**")
        col1, col2 = st.columns(2)
        col1.metric("Parts", f"{quantity:.6f}")
        col2.metric("Prix", f"{op_price:.4f}€")
        col3, col4 = st.columns(2)
        col3.metric("Montant Total", f"{quantity * op_price:.2f}€")
        col4.metric("Frais de courtage", f"{op_fees:.2f}€")
        st.write(f"### 🏛️ {op_product_name}")

    st.write(f"📅 *Date : {op_date}*")
    st.divider()

    if st.button("Valider ✅", width='stretch', type='primary'):
        insert_query = text("""
            INSERT INTO movement
                (holding_id, movement_date, movement_type, quantity, unit_price, fees)
            VALUES
                (:holding_id, :movement_date, :movement_type, :quantity, :unit_price, :fees)
        """)

        # Une seule transaction : le mouvement et son miroir passent ensemble ou pas du tout
        with engine.begin() as conn:
            conn.execute(insert_query, {
                "holding_id": int(target_holding_id), "movement_date": op_date, "movement_type": db_type,
                "quantity": signed_quantity, "unit_price": op_price, "fees": op_fees,
            })

            # Titres avec poche cash : mouvement miroir de l'argent
            if cash_holding_id is not None:
                security_amount = quantity * op_price

                if op_type == "Achat":
                    cash_amount = -(security_amount + op_fees)
                    cash_type = MovementType.RETRAIT_MIROIR
                elif op_type == "Vente":
                    cash_amount = security_amount - op_fees
                    cash_type = MovementType.APPORT
                else:
                    cash_amount = security_amount
                    cash_type = MovementType.AJUSTEMENT

                # La base refuse les mouvements à 0 (ex : ajustement de parts sans prix)
                if cash_amount != 0:
                    conn.execute(insert_query, {
                        "holding_id": int(cash_holding_id), "movement_date": op_date, "movement_type": cash_type,
                        "quantity": cash_amount, "unit_price": 1, "fees": 0,
                    })

        st.cache_data.clear()
        st.success("🚀 Données envoyées !")
        time.sleep(1)
        st.rerun()

st.divider()


# BOUTON ET ACTIVATION

_, col_btn, _ = st.columns(3)
with col_btn:
    if st.button("Enregistrer l'opération 💾", width='stretch'):
        # Par défaut pas de miroir (flux cash)
        mirror_cash_id = None

        if selected_view == "📈 Titres":
            # Poche cash du portefeuille, None s'il n'en a pas (PEE)
            cash_ids       = holding_list_df[(holding_list_df['portfolio_id'] == portfolio_id) & (holding_list_df['is_cash'])]['holding_id']
            mirror_cash_id = next(iter(cash_ids), None)

        # Appel de la fonction (fees sera soit 0 (Cash), soit le calcul ci-dessus)
        if None not in (shares, price, fees) and shares != 0:
            confirm_operation(
                holding_id, 
                movement_date, 
                shares, 
                fees, 
                movement_type, 
                price, 
                selected_view, 
                product_name, 
                mirror_cash_id
            )
        else:
            st.error("⚠️ Veuillez corriger les champs invalides avant d'enregistrer.")