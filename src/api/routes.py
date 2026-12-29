from flask import Flask, g, jsonify, request
from werkzeug.local import LocalProxy

from database import Database

app = Flask(__name__)
app.config['DATABASE'] = './data/api.db'

# SQLite connections cannot cross threads, so each request opens its own
def get_db():
    if 'db' not in g:
        g.db = Database(app.config['DATABASE'])
        g.db.create_tables()
    return g.db

@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()

tables = LocalProxy(get_db)

# API route for dropping tables
@app.route('/drop_tables', methods=['POST'])
def drop_tables():
    tables.drop_tables()
    return jsonify({'message': 'Tables dropped successfully'})

# API route for closing the connection
@app.route('/close', methods=['POST'])
def close():
    tables.close()
    return jsonify({'message': 'Connection closed successfully'})

##################################
# API routes for inserting data
##################################

# API route for inserting a car
@app.route('/insert_car', methods=['POST'])
def insert_car():
    # Get the request data
    data = request.get_json()
    carModel = data['carModel']
    carName = data['carName']
    batteryCap = data['batteryCap']
    nominalVolt = data['nominalVolt']
    
    # Insert the car into the database
    tables.insert_car(carModel, carName, batteryCap, nominalVolt)
    
    return jsonify({'message': 'Car inserted successfully'})

# API route for inserting a journey
@app.route('/insert_journey', methods=['POST'])
def insert_journey():
    # Get the request data
    data = request.get_json()
    carID = data['carID']
    startLocation = data['startLocation']
    endLocation = data['endLocation']
    startTime = data['startTime']
    endTime = data['endTime']
    distance = data['distance']
    startRecordID = data['startRecordID']
    endRecordID = data['endRecordID']
    
    # Insert the journey into the database
    tables.insert_journey(carID, startLocation, endLocation, startTime, endTime, distance, startRecordID, endRecordID)
    
    return jsonify({'message': 'Journey inserted successfully'})

# API route for inserting a record
@app.route('/insert_record', methods=['POST'])
def insert_record():
    # Get the request data
    data = request.get_json()
    carID = data['carID']
    time = data['time']
    location = data['location']
    stateOfCharge = data['stateOfCharge']
    range = data['range']
    power = data['power']
    temperature = data['temperature']
    
    # Insert the record into the database
    tables.insert_record(carID, time, location, stateOfCharge, range, power, temperature)
    
    return jsonify({'message': 'Record inserted successfully'})

##################################
# API routes for car table operations
##################################

# GET routes
# API route for getting all cars
@app.route('/get_cars', methods=['GET'])
def get_cars():
    cars = tables.get_car()
    return jsonify(cars)

# API route for getting cars by car name
@app.route('/get_cars_by_car_name/<string:car_name>', methods=['GET'])
def get_cars_by_car_name(car_name):
    cars = tables.get_car_by_car_name(car_name)
    return jsonify(cars)

# API route for updating a car's model
@app.route('/update_car_model', methods=['PUT'])
def update_car_model():
    # Get the request data
    data = request.get_json()
    car_id = data['car_id']
    new_car_model = data['new_car_model']
    
    # Update the car's model in the database
    tables.update_car_model(car_id, new_car_model)
    
    return jsonify({'message': 'Car model updated successfully'})

# PUT routes
# API route for updating a car's name
@app.route('/update_car_name', methods=['PUT'])
def update_car_name():
    # Get the request data
    data = request.get_json()
    car_id = data['car_id']
    new_car_name = data['new_car_name']
    
    # Update the car's name in the database
    tables.update_car_name(car_id, new_car_name)
    
    return jsonify({'message': 'Car name updated successfully'})

# API route for updating a car's battery capacity
@app.route('/update_car_battery_cap', methods=['PUT'])
def update_car_battery_cap():
    # Get the request data
    data = request.get_json()
    car_id = data['car_id']
    new_battery_cap = data['new_battery_cap']
    
    # Update the car's battery capacity in the database
    tables.update_car_battery_cap(car_id, new_battery_cap)
    
    return jsonify({'message': 'Car battery capacity updated successfully'})

# API route for updating a car's nominal voltage
@app.route('/update_car_nominal_volt', methods=['PUT'])
def update_car_nominal_volt():
    # Get the request data
    data = request.get_json()
    car_id = data['car_id']
    new_nominal_volt = data['new_nominal_volt']
    
    # Update the car's nominal voltage in the database
    tables.update_car_nominal_volt(car_id, new_nominal_volt)
    
    return jsonify({'message': 'Car nominal voltage updated successfully'})

##################################
# API routes for journey table operations
##################################

# GET routes
# API route for getting all journeys
@app.route('/get_journeys', methods=['GET'])
def get_journeys():
    journeys = tables.get_journey()
    return jsonify(journeys)

# API route for getting journeys by car
@app.route('/get_journeys_by_car', methods=['GET'])
def get_journeys_by_car():
    journeys = tables.get_journey_by_car()
    return jsonify(journeys)

# API route for getting journeys by record
@app.route('/get_journeys_by_record', methods=['GET'])
def get_journeys_by_record():
    journeys = tables.get_journey_by_record()
    return jsonify(journeys)

##################################
#  API routes for record table operations
##################################

# GET routes
# API route for getting all records
@app.route('/get_records', methods=['GET'])
def get_records():
    records = tables.get_records()
    return jsonify(records)

# API route for getting records by car
@app.route('/get_records_by_car', methods=['GET'])
def get_records_by_car():
    records = tables.get_record_by_car()
    return jsonify(records)

# API route for getting records by journey
@app.route('/get_records_by_journey', methods=['GET'])
def get_records_by_journey():
    records = tables.get_record_by_journey()
    return jsonify(records)


if __name__ == '__main__':
    app.run(debug=True)
