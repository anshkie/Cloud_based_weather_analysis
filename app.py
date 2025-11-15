
# app.py
import os
import sqlite3
from datetime import datetime
import requests
import pandas as pd
import streamlit as st
from matplotlib import pyplot as plt
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

API_KEY = os.getenv("OPENWEATHER_API_KEY")
DB_PATH = "weather.db"

# --- Database helpers ---
def init_db(path=DB_PATH):
    conn = sqlite3.connect(path, check_same_thread=False)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS weather (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT,
            country TEXT,
            timestamp INTEGER,
            temp_c REAL,
            feels_like_c REAL,
            humidity INTEGER,
            weather_main TEXT,
            weather_desc TEXT
        )
        """
    )
    conn.commit()
    return conn


def save_record(conn, record):
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO weather (city, country, timestamp, temp_c, feels_like_c, humidity, weather_main, weather_desc)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record['city'],
            record['country'],
            int(record['timestamp']),
            record['temp_c'],
            record['feels_like_c'],
            record['humidity'],
            record['weather_main'],
            record['weather_desc'],
        ),
    )
    conn.commit()


def fetch_current_weather(city, api_key=API_KEY):
    if not api_key:
        raise ValueError("OPENWEATHER_API_KEY is not set. Get one from https://openweathermap.org/api")

    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city, "appid": api_key, "units": "metric"}
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    data = r.json()

    record = {
        'city': data['name'],
        'country': data['sys'].get('country', ''),
        'timestamp': data['dt'],
        'temp_c': data['main']['temp'],
        'feels_like_c': data['main']['feels_like'],
        'humidity': data['main']['humidity'],
        'weather_main': data['weather'][0]['main'],
        'weather_desc': data['weather'][0]['description'],
    }
    return record


def load_history(conn, city=None):
    cur = conn.cursor()
    if city:
        cur.execute("SELECT * FROM weather WHERE city = ? ORDER BY timestamp", (city,))
    else:
        cur.execute("SELECT * FROM weather ORDER BY timestamp")
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    df = pd.DataFrame(rows, columns=cols)
    if not df.empty:
        df['dt'] = pd.to_datetime(df['timestamp'], unit='s')
    return df


# --- Streamlit UI ---
st.set_page_config(page_title="Cloud Weather Analysis", layout="centered")
st.title("Cloud-based Weather Data Analysis — Mini Assignment")

st.markdown(
    """
    **What this app does**: fetches current weather for a city, stores the record in a small local database (SQLite), and shows a simple time-series analysis.

    *Use the button to fetch and save a snapshot — over time you will build a dataset to analyze.*
    """
)

conn = init_db()

col1, col2 = st.columns([3, 1])
with col1:
    city = st.text_input("City name", value="Mumbai")
with col2:
    if st.button("Fetch & Save"):
        try:
            record = fetch_current_weather(city)
            save_record(conn, record)
            st.success(f"Saved weather for {record['city']} at {datetime.utcfromtimestamp(record['timestamp']).isoformat()} UTC")
            st.json(record)
        except Exception as e:
            st.error(f"Error fetching weather: {e}")

st.markdown("---")

# Show historical data and simple analysis
st.header("Historical records")

df = load_history(conn, city=city)
if df.empty:
    st.info("No records yet. Click **Fetch & Save** to add the current weather to the database.")
else:
    st.write(df[['dt', 'city', 'temp_c', 'feels_like_c', 'humidity', 'weather_main', 'weather_desc']].tail(20))

    # Simple stats
    st.subheader("Basic stats (for selected city)")
    st.write(df[['temp_c', 'feels_like_c', 'humidity']].describe())

    # Plot temperature over time
    st.subheader("Temperature over time")
    plt.figure(figsize=(9, 4))
    plt.plot(df['dt'], df['temp_c'], marker='o')
    plt.xlabel('Time')
    plt.ylabel('Temperature (°C)')
    plt.tight_layout()
    st.pyplot(plt)

    # Rolling average
    if len(df) >= 3:
        st.subheader("3-point rolling average")
        df = df.set_index('dt')
        df['temp_roll3'] = df['temp_c'].rolling(3).mean()
        st.line_chart(df['temp_roll3'])

# Allow export
st.markdown("---")
st.download_button("Download CSV of records (all cities)", data=load_history(conn).to_csv(index=False), file_name="weather_history.csv")

st.caption("This app uses OpenWeatherMap free API; saved records build over time. Deploy to Streamlit Cloud for a simple cloud-hosted version — remember to set your OPENWEATHER_API_KEY as a secret.")


