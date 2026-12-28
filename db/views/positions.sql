-- Positions actuelles : une ligne par ligne de détention ayant au moins un mouvement
CREATE OR REPLACE VIEW view_current_positions AS
SELECT
    h.holding_id,
    h.portfolio_id,
    h.asset_id,
    a.asset_name,
    p.wrapper_type,
    a.is_cash,
    h.is_active,
    -- Somme signée : les sorties sont stockées en négatif
    SUM(m.quantity) AS quantity_held
FROM movement m
INNER JOIN holding h   ON h.holding_id = m.holding_id
INNER JOIN asset a     ON a.asset_id = h.asset_id
INNER JOIN portfolio p ON p.portfolio_id = h.portfolio_id
GROUP BY h.holding_id, a.asset_id, p.portfolio_id;

-- PRU (prix de revient unitaire) par ligne de détention, frais inclus
CREATE OR REPLACE VIEW view_average_cost AS
SELECT
    holding_id,
    COALESCE(
        SUM(quantity * unit_price + fees) FILTER (WHERE quantity > 0)
        / SUM(quantity) FILTER (WHERE quantity > 0),
        0
    ) AS average_cost
FROM movement
GROUP BY holding_id;