#!/bin/bash

curl -L -o ./hive/jdbc/mysql-connector-j-8.4.0.jar   https://repo1.maven.org/maven2/com/mysql/mysql-connector-j/8.4.0/mysql-connector-j-8.4.0.jar
curl -L -o ./spark/jars/delta-storage-4.0.1.jar   https://repo1.maven.org/maven2/io/delta/delta-storage/4.0.1/delta-storage-4.0.1.jar
curl -L -o ./spark/jars/delta-spark_2.13-4.0.1.jar   https://repo1.maven.org/maven2/io/delta/delta-spark_2.13/4.0.1/delta-spark_2.13-4.0.1.jar
curl -L -o ./spark/jars/hadoop-aws-3.4.1.jar   https://repo1.maven.org/maven2/org/apache/hadoop/hadoop-aws/3.4.1/hadoop-aws-3.4.1.jar
curl -L -o ./spark/jars/aws-java-sdk-v2-bundle-2.33.4.jar   https://repo1.maven.org/maven2/software/amazon/awssdk/bundle/2.33.4/bundle-2.33.4.jar

cp -f ./spark/jars/hadoop-aws-3.4.1.jar ./hive/jars/
cp -f ./spark/jars/aws-java-sdk-v2-bundle-2.33.4.jar ./hive/jars/