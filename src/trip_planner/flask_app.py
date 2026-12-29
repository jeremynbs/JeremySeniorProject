from flask import Flask, render_template, request, session
import os
from dotenv import load_dotenv, dotenv_values
import datetime
import googlemaps
import polyline as poly
import folium

load_dotenv()

app = Flask(__name__)

# Replace with your Google Maps API key
api_key = os.getenv("GOOGLE_API_KEY")
gmaps = googlemaps.Client(key=api_key)

@app.route('/', methods=['GET', 'POST'])
def index():
    
    if request.method == 'POST':
        origin = str(request.form['origin'])
        destination = str(request.form['destination'])
        time = datetime.datetime.now()

        car_power = float(request.form['car_power'])
        car_max_distance = float(request.form['car_max_distance'])

        # Geocode the origin and destination addresses
        origin_addr = gmaps.geocode(origin)[0]['formatted_address']
        destination_addr = gmaps.geocode(destination)[0]['formatted_address']

        origin_geometry = (gmaps.geocode(origin)[0]['geometry']['location']['lat'], gmaps.geocode(origin)[0]['geometry']['location']['lng'])
        destination_geometry = (gmaps.geocode(destination)[0]['geometry']['location']['lat'], gmaps.geocode(destination)[0]['geometry']['location']['lng'])

        # print("#"*100, origin_geometry, destination_geometry, time, "#"*100, sep="\n")

        # Use Google Maps API to calculate the route
        directions_result = gmaps.directions(origin_addr, destination_addr, mode="driving", departure_time=time, units="metric")

        # Extract route distance and charging stations along the route
        route_distance = directions_result[0]['legs'][0]['distance']['value']/1000  # Distance in kilometers

        # extract polyline
        polyline = poly.decode(directions_result[0]['overview_polyline']['points'])
        print("#"*100, polyline, "#"*100, sep="\n")

        # Divide polyline into segments
        segment_size = 1  # Adjust segment size as needed
        segments = []
        for i in range(0, int(len(polyline)), segment_size):
            segment = polyline[i:i+segment_size]
            segments.append(segment)
            # print("#"*100, segment, "#"*100, sep="\n")

        print("#"*100, segments, "#"*100, sep="\n")
        print("#"*100, segments[0], "#"*100, sep="\n")

        # Make Places API requests for each segment
        charging_stations = {}

        folium_polyline = []

        for each in segments:
            lat, lng = each[0]
            segment = (lat, lng)
            folium_polyline.append(segment)

        center_lat = (origin_geometry[0]+destination_geometry[0])/2
        center_lng = (origin_geometry[1]+destination_geometry[1])/2

        map = folium.Map(location=(center_lat, center_lng), zoom_start=11.5)

        folium.PolyLine(folium_polyline, color="blue", weight=2.5, opacity=1).add_to(map)

        map.save('./src/trip_planner/templates/map.html')

        charging_stations_geometry = []

        for i in range(0, len(segments), 10):
            segment = segments[i]
            # print("#"*100, segment, "#"*100, sep="\n")
            lat, lng = segment[0]
            location = {'lat': lat, 'lng': lng}
            # print("#"*100, location, "#"*100, sep="\n")
            places_result = gmaps.places_nearby(location=location, radius=500, keyword='charging station')
            # print("#"*100, places_result, "#"*100, sep="\n")
            
            for place in places_result['results']:
                charging_stations[(place['name'] + ", " + place['vicinity'])] = place['geometry']['location']
                folium.Marker([place['geometry']['location']['lat'], place['geometry']['location']['lng']], popup=place['name']).add_to(map)
                charging_stations_geometry.append([
                    place['geometry']['location']['lat'],
                    place['geometry']['location']['lng']
                ])
            
        print("#"*100, charging_stations_geometry, "#"*100, sep="\n")

        # print("#"*100, places_result, "#"*100, sep="\n")

        map.save('./src/trip_planner/templates/map.html')

        # Estimate battery power based on route distance and vehicle efficiency (adjust as needed)
        battery_power_needed_estimate = route_distance * (car_power / car_max_distance)
        battery_power_estimate = round(battery_power_needed_estimate/car_power * 100, 2)

        return render_template('planATrip.html', api_key=api_key, 
                               origin=origin, 
                               destination=destination, 
                               route_distance=route_distance, 
                               charging_stations=charging_stations, 
                               battery_power_estimate=battery_power_estimate, 
                               map=map,
                               center_lat=center_lat,
                               center_lng=center_lng,
                               charging_stations_geometry=charging_stations_geometry,
                               origin_geometry=origin_geometry,
                               destination_geometry=destination_geometry)

    return render_template('planATrip.html', api_key=api_key, origin='', destination='', route_distance=0, charging_stations=[], battery_power_estimate=0)

if __name__ == '__main__':
    app.run(debug=True)