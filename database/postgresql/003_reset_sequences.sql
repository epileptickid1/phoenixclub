-- Run AFTER importing rows with explicit IDs, BEFORE accepting writes/seeding.
-- SERIAL sequences do not advance when explicit IDs are inserted.
BEGIN;
DO $$
DECLARE
    table_name text;
    max_id bigint;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'categories', 'platforms', 'customers', 'products', 'product_images',
        'orders', 'order_items', 'repair_requests', 'repair_notes'
    ] LOOP
        EXECUTE format('SELECT max(id) FROM public.%I', table_name) INTO max_id;
        PERFORM setval(
            pg_get_serial_sequence(format('public.%I', table_name), 'id'),
            greatest(coalesce(max_id, 1), 1),
            max_id IS NOT NULL AND max_id >= 1
        );
    END LOOP;
END;
$$;
COMMIT;
