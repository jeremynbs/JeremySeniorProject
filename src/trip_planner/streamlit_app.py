import folium
import requests
import streamlit as st
from folium.plugins import MarkerCluster
from geopy.geocoders import Nominatim
from streamlit_folium import st_folium

from energy import load_trips, temperature_factor

OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
HEADERS = {"User-Agent": "ev_trip_planner"}
MAX_SEARCH_POINTS = 100  # keeps the station query small on long routes

geolocator = Nominatim(user_agent=HEADERS["User-Agent"])


def get_route(origin, destination):
    """Return the route as (lat, lon) points and its distance in km, or None."""
    response = requests.get(
        f"{OSRM_URL}/{origin.longitude},{origin.latitude};{destination.longitude},{destination.latitude}",
        params={'overview': 'full', 'geometries': 'geojson'},
        headers=HEADERS,
        timeout=30,
    )
    if response.status_code != 200:
        return None
    route = response.json()['routes'][0]
    return [(lat, lon) for lon, lat in route['geometry']['coordinates']], route['legs'][0]['distance'] / 1000


def find_charging_stations(route, radius_km):
    """Return (lat, lon) of OpenStreetMap charging stations within a distance of the route."""
    step = -(-len(route) // MAX_SEARCH_POINTS)
    line = ",".join(f"{lat},{lon}" for lat, lon in route[::step] + route[-1:])
    query = f"""
    [out:json];
    node["amenity"="charging_station"]
    (around:{int(radius_km * 1000)},{line});
    out body;
    """
    response = requests.post(OVERPASS_URL, data={'data': query}, headers=HEADERS, timeout=60)
    response.raise_for_status()
    return [(element['lat'], element['lon']) for element in response.json()['elements']]


def build_map(origin, destination, route, stations):
    center = ((origin.latitude + destination.latitude) / 2, (origin.longitude + destination.longitude) / 2)
    route_map = folium.Map(location=center, zoom_start=12)
    folium.Marker([origin.latitude, origin.longitude], popup="Origin", icon=folium.Icon(color="green")).add_to(route_map)
    folium.Marker([destination.latitude, destination.longitude], popup="Destination", icon=folium.Icon(color="red")).add_to(route_map)
    folium.PolyLine(route, color="blue", weight=5).add_to(route_map)
    marker_cluster = MarkerCluster().add_to(route_map)
    for station in stations:
        folium.Marker(station, popup="Charging Station", icon=folium.Icon(color="blue")).add_to(marker_cluster)
    return route_map


def show_trip(origin_name, destination_name, effective_range, search_radius):
    origin = geolocator.geocode(origin_name, timeout=10)
    destination = geolocator.geocode(destination_name, timeout=10)
    if not origin or not destination:
        st.error("Could not geocode one or both locations. Please check your input.")
        return

    result = get_route(origin, destination)
    if result is None:
        st.warning("Could not retrieve route from OSRM.")
        return
    route, distance = result

    stations = find_charging_stations(route, search_radius)
    # No returned objects, so moving the map does not rerun the app and query the servers again
    st_folium(build_map(origin, destination, route, stations), width=700, height=500, returned_objects=[])

    st.write(f"**Effective Range with Battery Health and Temperature:** {effective_range:.2f} km")
    st.write(f"**Total Distance:** {distance} km")
    st.write(f"**Battery Power Needed:** {distance / effective_range * 100:.0f} %")
    st.write(f"Route calculated! {len(stations)} charging stations within {search_radius} km of the route are shown on the map.")


def main():
    st.title("EV Trip Planner with Charging Stations")
    st.sidebar.header("Input Your Trip Details")
    origin = st.sidebar.text_input("Origin:")
    destination = st.sidebar.text_input("Destination:")
    full_battery_range = st.sidebar.number_input("Full Battery Max Distance (km):", min_value=1, step=1, value=350)
    battery_health = st.sidebar.slider("Battery Health (%):", min_value=1, max_value=100, value=100)
    temperature = st.sidebar.slider("Outside Temperature (°C):", min_value=-10, max_value=40, value=20)
    search_radius = st.sidebar.slider("Charging Station Search Radius (km):", min_value=1.0, max_value=10.0, value=3.0)

    if st.sidebar.button("Calculate Route"):
        st.session_state.calculate_clicked = True
    if st.sidebar.button("Reset Inputs"):
        st.session_state.calculate_clicked = False

    if st.session_state.get("calculate_clicked") and origin and destination:
        try:
            effective_range = battery_health / 100 * full_battery_range / temperature_factor(load_trips(), temperature)
            show_trip(origin, destination, effective_range, search_radius)
        except Exception as e:
            st.error(f"An error occurred: {e}")


if __name__ == '__main__':
    main()
