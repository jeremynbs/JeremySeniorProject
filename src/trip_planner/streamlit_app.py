import streamlit as st
import folium
from folium.plugins import MarkerCluster
import geopy
from geopy.geocoders import Nominatim
import requests
from streamlit_folium import st_folium
import overpy

# Initializing the geocoder
geolocator = Nominatim(user_agent="ev_trip_planner")

overpass = overpy.Overpass()

def get_route_from_osrm(origin_lat, origin_lon, dest_lat, dest_lon, method):
    osrm_url = f"http://router.project-osrm.org/route/v1/driving/{origin_lon},{origin_lat};{dest_lon},{dest_lat}?overview=full&geometries=geojson"
    response = requests.get(osrm_url)
    if response.status_code == 200 and method == "route":
        route_data = response.json()
        return route_data['routes'][0]['geometry']['coordinates']
    elif response.status_code == 200 and method == "distance":
        route_data = response.json()
        return route_data['routes'][0]['legs'][0]["distance"]
    else:
        return None

# Streamlit UI setup
st.title("EV Trip Planner with Charging Stations")
st.sidebar.header("Input Your Trip Details")

# User inputs
origin = st.sidebar.text_input("Origin:")
destination = st.sidebar.text_input("Destination:")
battery_max_charge = st.sidebar.number_input("Battery Max Charge (kWh):", min_value=1, step=1, value=50)
full_battery_range = st.sidebar.number_input("Full Battery Max Distance (km):", min_value=1, step=1, value=350)
battery_health = st.sidebar.slider("Battery Health (%):", min_value=1, max_value=100, value=100)
search_radius = st.sidebar.slider("Charging Station Search Radius (km):", min_value=1.0, max_value=10.0, value=3.0)

if "calculate_clicked" not in st.session_state:
    st.session_state.calculate_clicked = False

if st.sidebar.button("Calculate Route"):
    st.session_state.calculate_clicked = True

if st.sidebar.button("Reset Inputs"):
    st.session_state.calculate_clicked = False
    st.experimental_rerun()

if st.session_state.calculate_clicked and origin and destination:
    # Geocode the origin and destination and proceed as normal
    try:
        origin_location = geolocator.geocode(origin, timeout=10)
        destination_location = geolocator.geocode(destination, timeout=10)

        if not origin_location or not destination_location:
            st.error("Could not geocode one or both locations. Please check your input.")
        else:
            # (rest of your code remains the same)

            # Calculate the effective max range based on battery health
            effective_range = (battery_health / 100) * full_battery_range
            
            # Display map with folium
            m = folium.Map(location=[(origin_location.latitude + destination_location.latitude) / 2,
                                     (origin_location.longitude + destination_location.longitude) / 2],
                           zoom_start=12)

            # Add markers for origin and destination
            folium.Marker([origin_location.latitude, origin_location.longitude], 
                          popup=("Origin:", origin), icon=folium.Icon(color="green")).add_to(m)
            folium.Marker([destination_location.latitude, destination_location.longitude], 
                          popup=("Destination", destination), icon=folium.Icon(color="red")).add_to(m)
            
            ###################
            route = get_route_from_osrm(origin_location.latitude, origin_location.longitude, 
                                        destination_location.latitude, destination_location.longitude, "route")
            distance = get_route_from_osrm(origin_location.latitude, origin_location.longitude,
                                             destination_location.latitude, destination_location.longitude, "distance")
            distance = distance / 1000  # Convert to km
            
            if route:
                folium.PolyLine([(coord[1], coord[0]) for coord in route], color="blue", weight=5).add_to(m)
            else:
                st.warning("Could not retrieve route from OSRM.")
            
            ###################
            
            # Query OpenStreetMap for nearby charging stations using Overpass API
            overpass_url = "http://overpass-api.de/api/interpreter"
            overpass_query = f"""
            [out:json];
            node["amenity"="charging_station"]
            (around:{int(search_radius * 1000)},{(origin_location.latitude + destination_location.latitude) / 2},
             {(origin_location.longitude + destination_location.longitude) / 2});
            out body;
            """
            response = requests.get(overpass_url, params={'data': overpass_query})
            data = response.json()
            
            # Add charging station markers
            marker_cluster = MarkerCluster().add_to(m)
            for element in data['elements']:
                lat, lon = element['lat'], element['lon']
                folium.Marker([lat, lon], popup="Charging Station", icon=folium.Icon(color="blue")).add_to(marker_cluster)

            # Display map
            st_folium(m, width=700, height=500)

            # Display route details
            st.write(f"**Effective Range with Current Battery Health:** {effective_range:.2f} km")
            st.write(f"**Total Distance:** {distance} km")
            st.write(f"**Battery Power Needed:** {distance / effective_range * 100:0f} %")
            st.write("Route calculated! Charging stations within radius are shown on the map.")

    except Exception as e:
        st.error(f"An error occurred: {e}")