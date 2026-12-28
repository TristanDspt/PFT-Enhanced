-- Historique quotidien par ligne de détention.
-- Deux mises : sans les TRANSFERT (portefeuilles) et avec (lignes une par une)
CREATE OR REPLACE VIEW view_holding_history AS
WITH date_range AS (
    -- Calendrier sans trou, du premier mouvement à aujourd'hui
    SELECT generate_series(MIN(movement_date), CURRENT_DATE, '1 day')::date AS snapshot_date
    FROM movement
),
empty_grid AS (
    -- Une case par jour et par ligne de détention
    SELECT d.snapshot_date, h.holding_id, h.portfolio_id, h.asset_id, h.is_active, a.is_cash, p.wrapper_type
    FROM date_range d
    CROSS JOIN holding h
    INNER JOIN asset a     ON a.asset_id = h.asset_id
    INNER JOIN portfolio p ON p.portfolio_id = h.portfolio_id
),
daily_flows AS (
    SELECT
        g.snapshot_date, g.holding_id, g.portfolio_id, g.asset_id, g.is_active, g.is_cash, g.wrapper_type,
        COALESCE(SUM(m.quantity), 0) AS day_quantity,
        -- Mise "portefeuille" : un TRANSFERT n'est pas de l'argent neuf
        COALESCE(SUM(CASE
            WHEN g.is_cash THEN m.quantity
            WHEN m.quantity > 0 AND m.movement_type NOT IN ('ABONDEMENT', 'TRANSFERT')
                THEN m.quantity * m.unit_price + m.fees
            ELSE 0
        END), 0) AS day_contribution,
        -- Mise "ligne" : un TRANSFERT reçu compte
        COALESCE(SUM(CASE
            WHEN g.is_cash THEN m.quantity
            WHEN m.quantity > 0 AND m.movement_type <> 'ABONDEMENT'
                THEN m.quantity * m.unit_price + m.fees
            ELSE 0
        END), 0) AS day_contribution_with_transfers,
        COALESCE(SUM(m.quantity * m.unit_price) FILTER (WHERE m.movement_type = 'ABONDEMENT'), 0) AS day_match,
        -- Profit : les TRANSFERT comptent, l'entrée compense la sortie
        COALESCE(SUM(m.quantity * m.unit_price + m.fees) FILTER (WHERE m.quantity > 0), 0) AS day_in,
        COALESCE(SUM(ABS(m.quantity * m.unit_price)) FILTER (WHERE m.quantity < 0), 0) AS day_out
    FROM empty_grid g
    LEFT JOIN movement m ON m.holding_id = g.holding_id AND m.movement_date = g.snapshot_date
    GROUP BY g.snapshot_date, g.holding_id, g.portfolio_id, g.asset_id, g.is_active, g.is_cash, g.wrapper_type
),
running_totals AS (
    SELECT
        snapshot_date, holding_id, portfolio_id, asset_id, is_active, is_cash, wrapper_type,
        SUM(day_quantity)     				 OVER w AS quantity_held,
        SUM(day_contribution)                OVER w AS invested_capital,
        SUM(day_contribution_with_transfers) OVER w AS invested_capital_with_transfers,
        SUM(day_match)       				 OVER w AS employer_match,
        SUM(day_in)          				 OVER w AS total_in,
        SUM(day_out)          				 OVER w AS total_out
    FROM daily_flows
    WINDOW w AS (PARTITION BY holding_id ORDER BY snapshot_date)
),
price_groups AS (
    SELECT rt.*, q.price,
        COUNT(q.price) OVER (PARTITION BY rt.holding_id ORDER BY rt.snapshot_date) AS price_group
    FROM running_totals rt
    LEFT JOIN quote q ON q.asset_id = rt.asset_id AND q.quote_date = rt.snapshot_date
),
filled AS (
    -- Report du dernier cours connu (week-ends, jours fériés)
    SELECT *,
        FIRST_VALUE(price) OVER (PARTITION BY holding_id, price_group ORDER BY snapshot_date) AS last_price
    FROM price_groups
)
SELECT
    snapshot_date, holding_id, portfolio_id, asset_id, wrapper_type, is_cash, is_active,
    quantity_held, invested_capital, invested_capital_with_transfers, employer_match,
    CASE WHEN is_cash THEN quantity_held
         ELSE quantity_held * COALESCE(last_price, 0)
    END AS current_value,
    CASE WHEN is_cash THEN 0
         ELSE quantity_held * COALESCE(last_price, 0) + total_out - total_in
    END AS profit_eur
FROM filled
-- Garde les lignes soldées qui ont une mise enregistrée
WHERE quantity_held <> 0 OR invested_capital_with_transfers <> 0
ORDER BY snapshot_date DESC, holding_id;