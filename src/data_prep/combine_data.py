import sqlite3
import pandas as pd

########## AC ##########

# Connect to the database
conn = sqlite3.connect('data/dataset_clean3.db')

# Create a cursor object to execute SQL queries
cursor = conn.cursor()

cursor.execute('''SELECT * 
               FROM Overview
               INNER JOIN qOCV ON Overview.Filename_qOCV_Data = qOCV.file_name
               WHERE Overview.Cell_ID LIKE "AC%%";
               ''')

# Fetch all the rows from the result set
rows = cursor.fetchall()

# Convert the result set into a pandas DataFrame
df = pd.DataFrame(rows)

# Print the DataFrame
print(df)

# Close the connection
conn.close()

df.rename(columns={0:"Cell_ID", 1:"CheckUp_ID", 2:"CheckUp_Date", 3:"Max_Capacity(Ah)", 6:"Current_Direction", 7: "SOC(%)", 8:"Removed_Amp(Ah)", 11:"Sort"}, inplace=True)

mask = df['Sort'] >= 63667
df = df[~mask]

mask = df['Sort'].between(33822, 35318)
df = df[~mask]

mask = df['Sort'].between(35525, 36807)
df = df[~mask]

mask = df['Sort'].between(37014, 38286)
df = df[~mask]

df.drop(columns=[4, 5, 9, 10], inplace=True)

df['Real_Capacity(Ah)'] = df['Removed_Amp(Ah)'] / (100 - df['SOC(%)']) * -100
df["Real_Capacity(Ah)"].fillna(method='ffill', inplace=True)

df.set_index('Sort', inplace=True)
df.sort_index(inplace=True)

column_names = df.columns.tolist()
print(column_names)

# Save the DataFrame to a CSV file
# Connect to the database
conn = sqlite3.connect('data/dataset_simple_3.db')

# Save the DataFrame to a table in the database
df.to_sql('AC_SOC', conn, if_exists='replace')

# Close the connection

conn.close()

########## AC_VOLT ##########

# Connect to the database
conn = sqlite3.connect('data/dataset_clean3.db')

# Create a cursor object to execute SQL queries
cursor = conn.cursor()

cursor.execute('''SELECT * 
               FROM Overview
               INNER JOIN capacity_raw ON Overview.Filename_Raw_Data_Capacity_Measurement = capacity_raw.file_name
               WHERE Overview.Cell_ID LIKE "AC%%";
               ''')

# Fetch all the rows from the result set
rows = cursor.fetchall()

# Convert the result set into a pandas DataFrame
df = pd.DataFrame(rows)

# Print the DataFrame
print(df)

# Close the connection
conn.close()

df.rename(columns={0:"Cell_ID", 1:"CheckUp_ID", 2:"CheckUp_Date", 3:"Max_Capacity(Ah)", 6:"Time(s)", 7: "Current(Amp)", 8:"Cell Voltage", 9:"Cell Temperature(C)", 12:"Sort"}, inplace=True)

mask = df['Sort'] >= 2097098
df = df[~mask]

df.drop(columns=[4, 5, 10, 11], inplace=True)

df.set_index('Sort', inplace=True)
df.sort_index(inplace=True)

column_names = df.columns.tolist()
print(column_names)

# Save the DataFrame to a CSV file
# Connect to the database
conn = sqlite3.connect('data/dataset_simple_3.db')

# Save the DataFrame to a table in the database
df.to_sql('AC_VOLT', conn, if_exists='replace')


########## DC ##########

# Connect to the database
conn = sqlite3.connect('data/dataset_clean3.db')

# Create a cursor object to execute SQL queries
cursor = conn.cursor()

cursor.execute('''SELECT * 
               FROM Overview
               INNER JOIN qOCV ON Overview.Filename_qOCV_Data = qOCV.file_name
               WHERE Overview.Cell_ID LIKE "DC%%";
               ''')

# Fetch all the rows from the result set
rows = cursor.fetchall()

# Convert the result set into a pandas DataFrame
df = pd.DataFrame(rows)

# Print the DataFrame
print(df)

# Close the connection
conn.close()

df.rename(columns={0:"Cell_ID", 1:"CheckUp_ID", 2:"CheckUp_Date", 3:"Max_Capacity(Ah)", 6:"Current_Direction", 7: "SOC(%)", 8:"Removed_Amp(Ah)", 11:"Sort"}, inplace=True)

mask = df['Sort'] >= 63667
df = df[~mask]

mask = df['Sort'].between(33822, 35318)
df = df[~mask]

mask = df['Sort'].between(35525, 36807)
df = df[~mask]

mask = df['Sort'].between(37014, 38286)
df = df[~mask]

df.drop(columns=[4, 5, 9, 10], inplace=True)

df['Real_Capacity(Ah)'] = df['Removed_Amp(Ah)'] / (100 - df['SOC(%)']) * -100
df["Real_Capacity(Ah)"].fillna(method='ffill', inplace=True)

df.set_index('Sort', inplace=True)
df.sort_index(inplace=True)

column_names = df.columns.tolist()
print(column_names)

# Save the DataFrame to a CSV file
# Connect to the database
conn = sqlite3.connect('data/dataset_simple_3.db')

# Save the DataFrame to a table in the database
df.to_sql('DC_SOC', conn, if_exists='replace')

# Close the connection

conn.close()

########## DC_VOLT ##########

# Connect to the database
conn = sqlite3.connect('data/dataset_clean3.db')

# Create a cursor object to execute SQL queries
cursor = conn.cursor()

cursor.execute('''SELECT * 
               FROM Overview
               INNER JOIN capacity_raw ON Overview.Filename_Raw_Data_Capacity_Measurement = capacity_raw.file_name
               WHERE Overview.Cell_ID LIKE "DC%%";
               ''')

# Fetch all the rows from the result set
rows = cursor.fetchall()

# Convert the result set into a pandas DataFrame
df = pd.DataFrame(rows)

# Print the DataFrame
print(df)

# Close the connection
conn.close()

df.rename(columns={0:"Cell_ID", 1:"CheckUp_ID", 2:"CheckUp_Date", 3:"Max_Capacity(Ah)", 6:"Time(s)", 7: "Current(Amp)", 8:"Cell Voltage", 9:"Cell Temperature(C)", 12:"Sort"}, inplace=True)

mask = df['Sort'] >= 2097098
df = df[~mask]

df.drop(columns=[4, 5, 10, 11], inplace=True)

df.set_index('Sort', inplace=True)
df.sort_index(inplace=True)

column_names = df.columns.tolist()
print(column_names)

# Save the DataFrame to a CSV file
# Connect to the database
conn = sqlite3.connect('data/dataset_simple_3.db')

# Save the DataFrame to a table in the database
df.to_sql('DC_VOLT', conn, if_exists='replace')
