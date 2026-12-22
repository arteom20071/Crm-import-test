WITH first_payments AS (
    SELECT booking_id, MIN(occurred_at) AS paid_at
    FROM payments
    GROUP BY booking_id
),
daily_sales AS (
    SELECT b.house_nights
    FROM first_payments p
    JOIN bookings b ON b.booking_id = p.booking_id
    LEFT JOIN cancellations c ON c.booking_id = b.booking_id
    WHERE p.paid_at >= :day
      AND p.paid_at < date(:day, '+1 day')
      AND (c.occurred_at IS NULL OR c.occurred_at > p.paid_at)
)
SELECT
    (
        SELECT COUNT(*)
        FROM leads
        WHERE occurred_at >= :day
          AND occurred_at < date(:day, '+1 day')
    ) AS unique_leads,
    COUNT(*) AS first_prepayments,
    COALESCE(SUM(house_nights), 0) AS sold_house_nights
FROM daily_sales;
