import sqlite3

# cars (carID (PK), carModel, carName, batteryCap, nominalVolt)
# journey (journeyID (PK), carID (FK), startLocation, endLocation, startTime, endTime, distance, startRecordID (FK), endRecordID (FK))
# records (recordID (PK), carID (FK), time, location, stateOfCharge, range, power, temperature)

class Database:
    def __init__(self, db_file):
        self.conn = sqlite3.connect(db_file)
        self.cursor = self.conn.cursor()
 
    # Create tables

    def create_tables(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS cars (
                carID INTEGER PRIMARY KEY,
                carModel TEXT NOT NULL,
                carName TEXT NOT NULL,
                batteryCap REAL NOT NULL,
                nominalVolt REAL NOT NULL
            )
        ''')

        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS journey (
                journeyID INTEGER PRIMARY KEY,
                carID INTEGER,
                startLocation TEXT NOT NULL,
                endLocation TEXT NOT NULL,
                startTime TEXT NOT NULL,
                endTime TEXT NOT NULL,
                distance REAL NOT NULL,
                startRecordID INTEGER NOT NULL,
                endRecordID INTEGER NOT NULL,
                FOREIGN KEY (carID) REFERENCES cars(carID),
                FOREIGN KEY (startRecordID) REFERENCES records(recordID),
                FOREIGN KEY (endRecordID) REFERENCES records(recordID)
            )
        ''')

        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS records (
                recordID INTEGER PRIMARY KEY,
                carID INTEGER,
                time DATETIME NOT NULL,
                location TEXT NOT NULL,
                stateOfCharge REAL NOT NULL,
                range REAL NOT NULL,
                power REAL NOT NULL,
                temperature REAL NOT NULL,
                FOREIGN KEY (carID) REFERENCES cars(carID)
            )
        ''')

        self.conn.commit()

    # Drop tables

    def drop_tables(self):
        self.cursor.execute(''' 
            DROP TABLE IF EXISTS cars
        ''')

        self.cursor.execute(''' 
            DROP TABLE IF EXISTS journey
        ''')

        self.cursor.execute('''
            DROP TABLE IF EXISTS records
        ''')

        self.conn.commit()

    def close(self):
        self.conn.close()

    # Insert functions

    def insert_car(self, carModel, carName, batteryCap, nominalVolt):
        self.cursor.execute('''
            INSERT INTO cars (carModel, carName, batteryCap, nominalVolt)
            VALUES (?, ?, ?, ?)
        ''', (carModel, carName, batteryCap, nominalVolt))
        self.conn.commit()

    def insert_journey(self, carID, startLocation, endLocation, startTime, endTime, distance, startRecordID, endRecordID):
        self.cursor.execute('''
            INSERT INTO journey (carID, startLocation, endLocation, startTime, endTime, distance, startRecordID, endRecordID)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (carID, startLocation, endLocation, startTime, endTime, distance, startRecordID, endRecordID))
        self.conn.commit()

    def insert_record(self, carID, time, location, stateOfCharge, range, power, temperature):
        self.cursor.execute('''
            INSERT INTO records (carID, time, location, stateOfCharge, range, power, temperature)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (carID, time, location, stateOfCharge, range, power, temperature))
        self.conn.commit()

    # Get functions

    def get_car(self):
        self.cursor.execute('SELECT * FROM cars')
        return self.cursor.fetchall()

    def get_car_by_car_name(self, car_name):
        self.cursor.execute('SELECT * FROM cars WHERE carName = ?', (car_name,))
        return self.cursor.fetchall()

    def get_journey(self):
        self.cursor.execute('SELECT * FROM journey')
        return self.cursor.fetchall()

    def get_journey_by_car(self):
        self.cursor.execute('SELECT * FROM journey JOIN cars ON journey.carID = cars.carID')
        return self.cursor.fetchall()

    def get_journey_by_record(self):
        self.cursor.execute('SELECT * FROM journey JOIN records ON journey.startRecordID = records.recordID OR journey.endRecordID = records.recordID')
        return self.cursor.fetchall()

    def get_records(self):
        self.cursor.execute('SELECT * FROM records')
        return self.cursor.fetchall()

    def get_record_by_car(self):
        self.cursor.execute('SELECT * FROM records JOIN cars ON records.carID = cars.carID')
        return self.cursor.fetchall()
    
    def get_record_by_journey(self):
        self.cursor.execute('SELECT * FROM records JOIN journey ON records.recordID = journey.startRecordID OR records.recordID = journey.endRecordID')
        return self.cursor.fetchall()
    
    # Update functions

    def update_car_model(self, car_id, new_car_model):
        self.cursor.execute('UPDATE cars SET carModel = ? WHERE carID = ?', (new_car_model, car_id))
        self.conn.commit()

    def update_car_name(self, car_id, new_car_name):
        self.cursor.execute('UPDATE cars SET carName = ? WHERE carID = ?', (new_car_name, car_id))
        self.conn.commit()

    def update_car_battery_cap(self, car_id, new_battery_cap):
        self.cursor.execute('UPDATE cars SET batteryCap = ? WHERE carID = ?', (new_battery_cap, car_id))
        self.conn.commit()

    def update_car_nominal_volt(self, car_id, new_nominal_volt):
        self.cursor.execute('UPDATE cars SET nominalVolt = ? WHERE carID = ?', (new_nominal_volt, car_id))
        self.conn.commit()
