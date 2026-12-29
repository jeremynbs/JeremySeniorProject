import datetime
import os

import folium
import googlemaps
import polyline
from dotenv import load_dotenv
from flask import Flask, render_template, request

load_dotenv()

app = Flask(__name__)
api_key = os.getenv("GOOGLE_API_KEY")
gmaps = googlemaps.Client(key=api_key)

SEARCH_RADIUS = 500  # meters around each searched point
SEARCH_EVERY = 10  # search at every 10th point of the route


def geocode(address):
    """Return the formatted address and its (lat, lng)."""
    result = gmaps.geocode(address)[0]
    location = result['geometry']['location']
    return result['formatted_address'], (location['lat'], location['lng'])


def find_charging_stations(route):
    """Return {"name, vicinity": (name, lat, lng)} for stations near the route."""
    stations = {}
    for lat, lng in route[::SEARCH_EVERY]:
        places = gmaps.places_nearby(location={'lat': lat, 'lng': lng}, radius=SEARCH_RADIUS, keyword='charging station')
        for place in places['results']:
            location = place['geometry']['location']
            stations[f"{place['name']}, {place['vicinity']}"] = (place['name'], location['lat'], location['lng'])
    return stations


def build_map(origin, destination, route, stations):
    center = ((origin[0] + destination[0]) / 2, (origin[1] + destination[1]) / 2)
    route_map = folium.Map(location=center, zoom_start=11.5)
    folium.PolyLine(route, color="blue", weight=2.5, opacity=1).add_to(route_map)
    for name, lat, lng in stations.values():
        folium.Marker([lat, lng], popup=name).add_to(route_map)
    return route_map.get_root().render()


@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'GET':
        return render_template('planATrip.html', api_key=api_key)

    origin = request.form['origin']
    destination = request.form['destination']
    car_power = float(request.form['car_power'])
    car_max_distance = float(request.form['car_max_distance'])

    origin_address, origin_location = geocode(origin)
    destination_address, destination_location = geocode(destination)
    directions = gmaps.directions(origin_address, destination_address, mode="driving", departure_time=datetime.datetime.now(), units="metric")[0]

    route_distance = directions['legs'][0]['distance']['value'] / 1000  # kilometers
    route = polyline.decode(directions['overview_polyline']['points'])
    stations = find_charging_stations(route)

    # Estimate battery use from route distance and vehicle efficiency
    battery_power_needed = route_distance * (car_power / car_max_distance)

    return render_template('planATrip.html',
                           api_key=api_key,
                           origin=origin,
                           destination=destination,
                           route_distance=route_distance,
                           battery_power_estimate=round(battery_power_needed / car_power * 100, 2),
                           charging_stations=stations,
                           map_html=build_map(origin_location, destination_location, route, stations))


if __name__ == '__main__':
    app.run(debug=True)
