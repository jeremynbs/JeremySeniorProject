import sqlite3
import pandas as pd

# Connect to the database
conn = sqlite3.connect('data/dataset_clean3.db')

# Create a cursor object to execute SQL queries
cursor = conn.cursor()

cursor.execute('''
                ALTER TABLE capacity_raw
                ADD COLUMN Sort INTEGER;
                ''')
