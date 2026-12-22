SELECT * EXCEPT (place)
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY run_id ORDER BY completed_at) AS place FROM `${dataset}.runs`)
WHERE place = 1
