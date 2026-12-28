-- Flux utiles au calcul des TRI. Le tri fin par type se fait dans st_logic.py
CREATE OR REPLACE VIEW view_tri_flows AS
SELECT
    h.portfolio_id,
    m.holding_id,
    p.wrapper_type,
    m.movement_type,
    m.movement_date,
    -- Signe inversé : convention TRI (mise = négatif)
    -(m.quantity * m.unit_price + m.fees) AS amount
FROM movement m
INNER JOIN holding h   ON h.holding_id = m.holding_id
INNER JOIN portfolio p ON p.portfolio_id = h.portfolio_id
WHERE m.movement_type IN ('APPORT', 'ABONDEMENT', 'TRANSFERT');