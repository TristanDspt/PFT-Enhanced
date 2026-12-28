-- Apports nets par mois et par ligne de détention.
-- Deux colonnes : sans les TRANSFERT (portefeuilles) et avec (lignes une par une)
CREATE OR REPLACE VIEW view_monthly_contributions AS
SELECT
    -- Dernier jour du mois, pour s'aligner avec Pandas
    (DATE_TRUNC('month', m.movement_date) + INTERVAL '1 month - 1 day')::date AS month_end,
    h.holding_id,
    h.portfolio_id,
    p.wrapper_type,
    -- Cash : la quantité est déjà en euros ; titres : quantité × prix
    COALESCE(SUM(CASE WHEN a.is_cash THEN m.quantity ELSE m.quantity * m.unit_price END)
        FILTER (WHERE m.movement_type <> 'TRANSFERT'), 0) AS net_contribution,
    SUM(CASE WHEN a.is_cash THEN m.quantity ELSE m.quantity * m.unit_price END)
        AS net_contribution_with_transfers
FROM movement m
INNER JOIN holding h   ON h.holding_id = m.holding_id
INNER JOIN asset a     ON a.asset_id = h.asset_id
INNER JOIN portfolio p ON p.portfolio_id = h.portfolio_id
-- RETRAIT_MIROIR exclu : c'est un jeu d'écriture interne, pas un flux réel
WHERE (a.is_cash AND m.movement_type IN ('APPORT', 'RETRAIT'))
   OR (NOT a.is_cash AND m.movement_type IN ('APPORT', 'ABONDEMENT', 'TRANSFERT', 'VENTE'))
GROUP BY month_end, h.holding_id, p.portfolio_id
ORDER BY month_end, h.holding_id;