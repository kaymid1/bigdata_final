SET lake.base = s3a://lakehouse;
SET lake.bronze = ${lake.base}/bronze;
SET lake.silver = ${lake.base}/silver;
SET lake.gold   = ${lake.base}/gold;
SET lake.chk    = ${lake.base}/checkpoints;

CREATE DATABASE IF NOT EXISTS lakehouse_bronze LOCATION '${lake.bronze}/_db';
CREATE DATABASE IF NOT EXISTS lakehouse_silver LOCATION '${lake.silver}/_db';
CREATE DATABASE IF NOT EXISTS lakehouse_gold   LOCATION '${lake.gold}/_db';


-- CREATE TABLE IF NOT EXISTS lakehouse_bronze._folders
-- USING DELTA
-- LOCATION '${lake.bronze}/_folders'
-- AS SELECT current_timestamp() as created_at, 'bronze' as layer;

-- CREATE TABLE IF NOT EXISTS lakehouse_silver._folders
-- USING DELTA
-- LOCATION '${lake.silver}/_folders'
-- AS SELECT current_timestamp() as created_at, 'silver' as layer;

-- CREATE TABLE IF NOT EXISTS lakehouse_gold._folders
-- USING DELTA
-- LOCATION '${lake.gold}/_folders'
-- AS SELECT current_timestamp() as created_at, 'gold' as layer;