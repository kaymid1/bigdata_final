#!/bin/bash
set -euo pipefail

curl -L -o ./hive/jdbc/mysql-connector-j-8.4.0.jar   https://repo1.maven.org/maven2/com/mysql/mysql-connector-j/8.4.0/mysql-connector-j-8.4.0.jar
curl -L -o ./spark/jars/delta-storage-4.0.1.jar   https://repo1.maven.org/maven2/io/delta/delta-storage/4.0.1/delta-storage-4.0.1.jar
curl -L -o ./spark/jars/delta-spark_2.13-4.0.1.jar   https://repo1.maven.org/maven2/io/delta/delta-spark_2.13/4.0.1/delta-spark_2.13-4.0.1.jar
curl -L -o ./spark/jars/hadoop-aws-3.4.1.jar   https://repo1.maven.org/maven2/org/apache/hadoop/hadoop-aws/3.4.1/hadoop-aws-3.4.1.jar
curl -L -o ./spark/jars/aws-java-sdk-v2-bundle-2.33.4.jar   https://repo1.maven.org/maven2/software/amazon/awssdk/bundle/2.33.4/bundle-2.33.4.jar
curl -L -o ./spark/jars/spark-sql-kafka-0-10_2.13-4.0.2.jar https://repo1.maven.org/maven2/org/apache/spark/spark-sql-kafka-0-10_2.13/4.0.2/spark-sql-kafka-0-10_2.13-4.0.2.jar
curl -L -o ./spark/jars/kafka-clients-3.7.1.jar https://repo1.maven.org/maven2/org/apache/kafka/kafka-clients/3.7.1/kafka-clients-3.7.1.jar
curl -L -o ./spark/jars/commons-pool2-2.12.0.jar https://repo1.maven.org/maven2/org/apache/commons/commons-pool2/2.12.0/commons-pool2-2.12.0.jar

curl -L -o ./hive/jars/hadoop-aws-3.1.0.jar https://repo1.maven.org/maven2/org/apache/hadoop/hadoop-aws/3.1.0/hadoop-aws-3.1.0.jar
curl -L -o ./hive/jars/aws-java-sdk-bundle-1.11.271.jar https://repo1.maven.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.11.271/aws-java-sdk-bundle-1.11.271.jar