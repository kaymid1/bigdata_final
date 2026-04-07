import streamlit as st

from dashboard import main as dashboard_main

dashboard_main()
st.stop()

# app.py
import os
import pandas as pd
import streamlit as st
from impala.dbapi import connect  # impyla

st.set_page_config(page_title="Simple Lakehouse UI", layout="wide")
st.title("Simple Streamlit App (Spark Thrift)")

# Nếu chạy ngoài docker compose (host), bạn expose 9110:10000
HOST = os.getenv("SPARK_THRIFT_HOST", "localhost")
PORT = int(os.getenv("SPARK_THRIFT_PORT", "9110"))

# Spark Thrift Server trong docker demo thường là NOSASL
AUTH = os.getenv("SPARK_THRIFT_AUTH", "NOSASL")

@st.cache_data(ttl=10)
def run_sql(sql: str) -> pd.DataFrame:
    conn = connect(host=HOST, port=PORT, auth_mechanism=AUTH)
    try:
        cur = conn.cursor()
        cur.execute(sql)

        # Với câu lệnh không trả result set (CREATE/INSERT/USE...), description sẽ None
        if cur.description is None:
            return pd.DataFrame()

        cols = [c[0] for c in cur.description]
        rows = cur.fetchall()
        return pd.DataFrame(rows, columns=cols)
    finally:
        try:
            conn.close()
        except Exception:
            pass

st.sidebar.header("Query")
sql = st.sidebar.text_area("SQL", value="SHOW DATABASES", height=160)
run = st.sidebar.button("Run")

if run:
    try:
        df = run_sql(sql)
        st.success(f"Rows: {len(df)}")
        st.dataframe(df, use_container_width=True)

        if not df.empty:
            st.download_button(
                "Download CSV",
                df.to_csv(index=False).encode("utf-8"),
                file_name="result.csv",
                mime="text/csv",
            )
    except Exception as e:
        st.error(str(e))

st.caption(f"Connected to {HOST}:{PORT} (HiveServer2 / Spark Thrift Server), auth={AUTH}")
