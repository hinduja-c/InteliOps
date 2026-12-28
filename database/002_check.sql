-- Disposable test for a fresh schema. All fixture rows roll back. Identity counters can advance.
BEGIN;
DO $$
DECLARE cat bigint; b bigint; c bigint; result record;
BEGIN
 INSERT INTO silver.categories(category_name) VALUES ('Fixture') RETURNING category_id INTO cat;
 INSERT INTO silver.products VALUES ('P01','Mouse',cat),('P02','Cable',cat);
 INSERT INTO silver.catalogues(version_id) VALUES ('test-v1');
 INSERT INTO silver.catalogue_products VALUES ('test-v1','P01'),('test-v1','P02');
 INSERT INTO bronze.batches(filename,source_bytes,rule_version,version_id)
 VALUES ('B101.csv',convert_to(E'order_id,line_id,sale_date,product_id,quantity,unit_price_inr\n001,A,2026-12-01,P01,2,450\n001,A,2026-12-01,P01,2,450\n002,A,2026-12-01,X99,1,200','UTF8'),'v1','test-v1') RETURNING batch_id INTO b;
 INSERT INTO bronze.row_results VALUES (b,2,'accepted','[]'),(b,3,'duplicate','[]'),(b,4,'rejected','[{"field":"product_id","reason":"unknown"}]');
 INSERT INTO silver.sales_orders(order_id,sale_date) VALUES ('001','2026-12-01'),('002','2026-12-01');
 INSERT INTO silver.sales_lines VALUES ('001','A','P01',2,450,b,2,DEFAULT,'test-v1');
 IF EXISTS(SELECT FROM gold.batch_sales WHERE batch_id=b) THEN RAISE EXCEPTION 'processing batch visible'; END IF;
 BEGIN
 INSERT INTO silver.sales_lines VALUES ('001','B','P01',2,450,b,3,DEFAULT,'test-v1');
 RAISE EXCEPTION 'duplicate row linked';
 EXCEPTION WHEN foreign_key_violation THEN NULL; END;
 UPDATE bronze.batches SET status='completed' WHERE batch_id=b;
 SELECT * INTO STRICT result FROM gold.batch_sales WHERE batch_id=b;
 IF (result.total_rows,result.accepted,result.duplicates,result.rejected,result.gross_sales_inr) IS DISTINCT FROM (3::bigint,1::bigint,1::bigint,1::bigint,900::numeric) THEN RAISE EXCEPTION 'summary mismatch'; END IF;
 INSERT INTO bronze.batches(filename,source_bytes,rule_version,version_id)
 VALUES ('B102.csv',convert_to(E'order_id,line_id,sale_date,product_id,quantity,unit_price_inr\n002,A,2026-12-01,P02,1,200','UTF8'),'v1','test-v1') RETURNING batch_id INTO c;
 INSERT INTO bronze.row_results VALUES(c,2,'accepted','[]');
 BEGIN
 INSERT INTO silver.sales_lines VALUES ('001','A','P01',2,999,c,2,DEFAULT,'test-v1');
 RAISE EXCEPTION 'conflicting price accepted';
 EXCEPTION WHEN unique_violation THEN NULL; END;
 INSERT INTO silver.sales_lines VALUES ('002','A','P02',1,200,c,2,DEFAULT,'test-v1');
 UPDATE bronze.batches SET status='completed' WHERE batch_id=c;
 IF (SELECT sum(gross_sales_inr) FROM gold.batch_sales WHERE batch_id IN(b,c)) IS DISTINCT FROM 1100::numeric THEN RAISE EXCEPTION 'combined mismatch'; END IF;
 RAISE NOTICE 'PASS: INR 900 + INR 200 = INR 1100. Rolling back fixtures.';
END $$;
ROLLBACK;
