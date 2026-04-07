from pyhive import hive

conn = hive.Connection(
    host="localhost",
    port=9110,
    username="spark",     # có thể để bất kỳ, vì auth=NONE
    database="default",
    auth="NONE",
)
cur = conn.cursor()
cur.execute("SHOW DATABASES")
print(cur.fetchall())
cur.close()
conn.close()