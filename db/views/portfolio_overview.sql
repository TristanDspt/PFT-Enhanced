-- Instantané par ligne de détention : investi, valeur actuelle, performance
-- Dépend de positions.sql (à exécuter avant)
CREATE OR REPLACE VIEW view_portfolio_overview AS
WITH flows AS (
    SELECT
        holding_id,
        -- Argent sorti de ta poche (hors abondement et transferts)
        COALESCE(SUM(quantity * unit_price + fees) FILTER (
            WHERE quantity > 0 AND movement_type NOT IN ('ABONDEMENT', 'TRANSFERT')
        ), 0) AS personal_contribution,
        COALESCE(SUM(quantity * unit_price) FILTER (
            WHERE movement_type = 'ABONDEMENT'
        ), 0) AS employer_match,
        -- Total des entrées et sorties, pour le profit
        COALESCE(SUM(quantity * unit_price + fees) FILTER (WHERE quantity > 0), 0) AS total_in,
        COALESCE(SUM(ABS(quantity * unit_price)) FILTER (WHERE quantity < 0), 0) AS total_out
    FROM movement
    GROUP BY holding_id
),
latest_quote AS (
    -- Dernière cotation de chaque actif
    SELECT DISTINCT ON (asset_id) asset_id, quote_date, price
    FROM quote
    ORDER BY asset_id, quote_date DESC
),
valued AS (
    SELECT
        cp.*,
        lq.quote_date AS last_quote_date,
        -- Pas de cotation (cash, livrets) : 1 unité = 1 €
        cp.quantity_held * COALESCE(lq.price, 1) AS current_value
    FROM view_current_positions cp
    LEFT JOIN latest_quote lq ON lq.asset_id = cp.asset_id
)
SELECT
    v.holding_id,
    v.portfolio_id,
    v.asset_id,
    v.asset_name,
    v.wrapper_type,
    v.is_cash,
    v.is_active,
    v.quantity_held,
    CASE WHEN v.is_cash THEN v.quantity_held ELSE f.personal_contribution END AS invested_capital,
    v.current_value,
    f.employer_match,
    ac.average_cost,
    CASE
        WHEN v.is_cash THEN 0
        ELSE v.current_value + f.total_out - f.total_in
    END AS profit_eur,
    CASE
        WHEN v.is_cash THEN 0
        WHEN f.personal_contribution + f.employer_match > 0
        THEN ((v.current_value + f.total_out)
              / (f.personal_contribution + f.employer_match) - 1) * 100
        ELSE 0
    END AS profit_pct,
    v.last_quote_date,
    pf.portfolio_name
FROM valued v
INNER JOIN flows f              ON f.holding_id = v.holding_id
INNER JOIN view_average_cost ac ON ac.holding_id = v.holding_id
INNER JOIN portfolio pf 		ON pf.portfolio_id = v.portfolio_id
ORDER BY v.holding_id;