# API Documentation

## Table of Contents
- [Insert Car](#insert-car)
- [Insert Journey](#insert-journey)
- [Insert Record](#insert-record)
- [Get Cars](#get-cars)
- [Get Cars by Car Name](#get-cars-by-car-name)
- [Update Car Model](#update-car-model)
- [Update Car Name](#update-car-name)
- [Update Car Battery Capacity](#update-car-battery-cap)
- [Update Car Nominal Voltage](#update-car-nominal-volt)
- [Get Journeys](#get-journeys)
- [Get Journeys by Car](#get-journeys-by-car)
- [Get Journeys by Record](#get-journeys-by-record)
- [Get Records](#get-records)
- [Get Records by Car](#get-records-by-car)
- [Get Records by Journey](#get-records-by-journey)

## Insert Car
- **Endpoint:** `/insert_car`
- **Method:** POST
- **Description:** Inserts a new car into the database.
- **Request Body:**
    ```json
    {
        "carModel": "Tesla Model S",
        "carName": "My Car",
        "batteryCap": 75,
        "nominalVolt": 400
    }
    ```
- **Response:** `{'message': 'Car inserted successfully'}`

## Insert Journey
- **Endpoint:** `/insert_journey`
- **Method:** POST
- **Description:** Inserts a new journey into the database.
- **Request Body:**
    ```json
    {
        "carID": 1,
        "startLocation": "New York",
        "endLocation": "Los Angeles",
        "startTime": "2022-01-01 12:00:00",
        "endTime": "2022-01-01 18:00:00",
        "distance": 300,
        "startRecordID": 1,
        "endRecordID": 10
    }
    ```
- **Response:** `{'message': 'Journey inserted successfully'}`

## Insert Record
- **Endpoint:** `/insert_record`
- **Method:** POST
- **Description:** Inserts a new record into the database.
- **Request Body:**
    ```json
    {
        "carID": 1,
        "time": "2022-01-01 12:00:00",
        "location": "New York",
        "stateOfCharge": 80,
        "range": 200,
        "power": 100,
        "temperature": 25
    }
    ```
- **Response:** `{'message': 'Record inserted successfully'}`

## Get Cars
- **Endpoint:** `/get_cars`
- **Method:** GET
- **Description:** Retrieves all cars from the database.
- **Response:** Array of car objects.

## Get Cars by Car Name
- **Endpoint:** `/get_cars_by_car_name/{car_name}`
- **Method:** GET
- **Description:** Retrieves cars by car name from the database.
- **Response:** Array of car objects.

## Update Car Model
- **Endpoint:** `/update_car_model`
- **Method:** PUT
- **Description:** Updates a car's model in the database.
- **Request Body:**
    ```json
    {
        "car_id": 1,
        "new_car_model": "Tesla Model 3"
    }
    ```
- **Response:** `{'message': 'Car model updated successfully'}`

## Update Car Name
- **Endpoint:** `/update_car_name`
- **Method:** PUT
- **Description:** Updates a car's name in the database.
- **Request Body:**
    ```json
    {
        "car_id": 1,
        "new_car_name": "My New Car"
    }
    ```
- **Response:** `{'message': 'Car name updated successfully'}`

## Update Car Battery Capacity
- **Endpoint:** `/update_car_battery_cap`
- **Method:** PUT
- **Description:** Updates a car's battery capacity in the database.
- **Request Body:**
    ```json
    {
        "car_id": 1,
        "new_battery_cap": 100
    }
    ```
- **Response:** `{'message': 'Car battery capacity updated successfully'}`

## Update Car Nominal Voltage
- **Endpoint:** `/update_car_nominal_volt`
- **Method:** PUT
- **Description:** Updates a car's nominal voltage in the database.
- **Request Body:**
    ```json
    {
        "car_id": 1,
        "new_nominal_volt": 500
    }
    ```
- **Response:** `{'message': 'Car nominal voltage updated successfully'}`

## Get Journeys
- **Endpoint:** `/get_journeys`
- **Method:** GET
- **Description:** Retrieves all journeys from the database.
- **Response:** Array of journey objects.

## Get Journeys by Car
- **Endpoint:** `/get_journeys_by_car`
- **Method:** GET
- **Description:** Retrieves journeys by car from the database.
- **Response:** Array of journey objects.

## Get Journeys by Record
- **Endpoint:** `/get_journeys_by_record`
- **Method:** GET
- **Description:** Retrieves journeys by record from the database.
- **Response:** Array of journey objects.

## Get Records
- **Endpoint:** `/get_records`
- **Method:** GET
- **Description:** Retrieves all records from the database.
- **Response:** Array of record objects.

## Get Records by Car
- **Endpoint:** `/get_records_by_car`
- **Method:** GET
- **Description:** Retrieves records by car from the database.
- **Response:** Array of record objects.

## Get Records by Journey
- **Endpoint:** `/get_records_by_journey`
- **Method:** GET
- **Description:** Retrieves records by journey from the database.
- **Response:** Array of record objects.
