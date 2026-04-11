#!/bin/bash
set -euo pipefail

docker exec spark-master /opt/spark/bin/spark-sql -f /sql/00_lake.sql
docker exec spark-master /opt/spark/bin/spark-sql -f /sql/01_bronze.sql
docker exec spark-master /opt/spark/bin/spark-sql -f /sql/02_silver.sql
docker exec spark-master /opt/spark/bin/spark-sql -f /sql/03_gold.sql
docker exec spark-master /opt/spark/bin/spark-sql -f /sql/04_transform.sql