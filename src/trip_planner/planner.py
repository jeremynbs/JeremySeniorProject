"""Plan a trip with OpenStreetMap services: route, charging stations, and where to charge."""
import html
from dataclasses import dataclass
from functools import lru_cache

import folium
import numpy as np
import requests
from folium.plugins import MarkerCluster
from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import Nominatim

from energy import load_trips, temperature_factor

OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
HEADERS = {"User-Agent": "ev_trip_planner"}
MAX_SEARCH_POINTS = 100  # keeps the station query small on long routes
RESERVE = 0.1  # charge kept for safety
CHARGE_TO = 0.8  # fast charging slows down above this
# Scooter battery swapping and phone charging, which OpenStreetMap often tags like car chargers
NOT_FOR_CARS = ('gogoro', 'gostation', 'ionex', '電池交換', '換電', '光陽', '台灣城市動力', '手機')

# Nominatim allows one request per second
geocode = lru_cache(RateLimiter(Nominatim(user_agent=HEADERS["User-Agent"], timeout=10).geocode, min_delay_seconds=1, swallow_exceptions=False))


class TripError(Exception):
    """A problem the user can fix, with a message to show them and the form field that is wrong, if one is."""

    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


@dataclass
class Trip:
    distance: float  # km
    hours: float
    full_range: float  # km on a full battery, after battery health and temperature
    needed: float  # share of a full battery
    left: float  # charge at arrival without charging; negative if out of reach
    stations: list
    stops: list  # None if no plan was found
    map_html: str

    def itinerary(self):
        """Return each stop and the destination with the charge on arrival and, for stops, on departure."""
        places, position, charge = [], 0, self.left + self.needed
        for stop in self.stops:
            arrive = charge - (stop['km'] - position) / self.full_range
            position, charge = stop['km'], max(arrive, CHARGE_TO)
            places.append({'name': stop['name'], 'km': position, 'arrive': arrive, 'leave': charge})
        places.append({'name': 'Destination', 'km': self.distance, 'arrive': charge - (self.distance - position) / self.full_range, 'leave': None})
        return places


def get_route(origin, destination):
    """Return the route as (lat, lon) points, its distance in km and its duration in hours, or None."""
    response = requests.get(
        f"{OSRM_URL}/{origin.longitude},{origin.latitude};{destination.longitude},{destination.latitude}",
        params={'overview': 'full', 'geometries': 'geojson'},
        headers=HEADERS,
        timeout=30,
    )
    if response.status_code != 200:
        return None
    route = response.json()['routes'][0]
    return [(lat, lon) for lon, lat in route['geometry']['coordinates']], route['distance'] / 1000, route['duration'] / 3600


def fits_cars(tags):
    """Tell if a station may charge cars. Stations without any details are kept."""
    if tags.get('motorcar') in ('yes', 'designated'):
        return True
    text = ' '.join(tags.get(key, '') for key in ('name', 'brand', 'operator')).lower()
    only_others = any(tags.get(key) in ('yes', 'designated') for key in ('scooter', 'motorcycle', 'bicycle'))
    return tags.get('motorcar') != 'no' and not only_others and not any(word in text for word in NOT_FOR_CARS)


def find_charging_stations(route, radius_km):
    """Return the OpenStreetMap charging stations for cars within a distance of the route."""
    step = -(-len(route) // MAX_SEARCH_POINTS)
    line = ",".join(f"{lat},{lon}" for lat, lon in route[::step] + route[-1:])
    query = f"""
    [out:json];
    nwr["amenity"="charging_station"]
    (around:{int(radius_km * 1000)},{line});
    out center;
    """
    response = requests.post(OVERPASS_URL, data={'data': query}, headers=HEADERS, timeout=60)
    response.raise_for_status()
    stations = []
    for element in response.json()['elements']:
        tags = element.get('tags', {})
        if fits_cars(tags):
            place = element.get('center', element)  # areas have a center, points do not
            name = tags.get('name') or tags.get('brand') or tags.get('operator') or 'Unnamed charging station'
            stations.append({'lat': place['lat'], 'lon': place['lon'], 'name': name})
    return stations


def add_positions(stations, route, distance):
    """Add each station's position along the route in km, and sort by it."""
    points = np.radians(route)
    # Flat map around the route's middle, good enough to find the nearest route point
    scale = np.array([1, np.cos(points[:, 0].mean())])
    points = points * scale
    along = np.append(0, np.cumsum(np.hypot(*np.diff(points, axis=0).T)))
    along = along / max(along[-1], 1e-12) * distance
    for station in stations:
        offsets = points - np.radians([station['lat'], station['lon']]) * scale
        station['km'] = float(along[np.argmin(np.hypot(*offsets.T))])
    return sorted(stations, key=lambda station: station['km'])


def plan_stops(stations, distance, first_leg, next_leg):
    """Drive to the farthest reachable station each time. Return the stops, or None if a gap is too long."""
    # shortcut: ignores the detour to a station and whether its plug fits, check these before relying on a stop
    stops, position, reach = [], 0, first_leg
    while position + reach < distance:
        reachable = [station for station in stations if position < station['km'] <= position + reach]
        if not reachable:
            return None
        stops.append(reachable[-1])
        position, reach = reachable[-1]['km'], next_leg
    return stops


def popup(text):
    """Escape text from OpenStreetMap, which folium puts into HTML inside a JavaScript template string."""
    text = html.escape(text)
    for character in '\\`$':
        text = text.replace(character, f'&#{ord(character)};')
    return folium.Popup(text, max_width=250)


def new_map():
    """Return a map of Taiwan, shown before a trip is planned."""
    return folium.Map(location=[23.7, 121], zoom_start=8, zoom_control='bottomleft')


def build_map(route, stations, stops):
    route_map = new_map()
    # On wide screens the website puts panels over both sides of the map, so the route goes between them
    bounds = [np.min(route, axis=0).tolist(), np.max(route, axis=0).tolist()]
    route_map.get_root().script.add_child(folium.Element(
        f"addEventListener('load', () => {{ const side = innerWidth > 896 ? innerWidth * 0.34 : 30;"
        f" {route_map.get_name()}.fitBounds({bounds}, {{paddingTopLeft: [side, 60], paddingBottomRight: [side, 60]}}); }});"))
    folium.PolyLine(route, color="#257de0", weight=5).add_to(route_map)
    folium.Marker(route[0], popup="Start", icon=folium.Icon(color="green", icon="play")).add_to(route_map)
    folium.Marker(route[-1], popup="Destination", icon=folium.Icon(color="red", icon="flag")).add_to(route_map)
    cluster = MarkerCluster().add_to(route_map)
    for station in stations:
        if station not in stops:
            folium.CircleMarker((station['lat'], station['lon']), radius=6, color="#257de0", fill=True, popup=popup(station['name'])).add_to(cluster)
    for number, station in enumerate(stops, 1):
        folium.Marker((station['lat'], station['lon']), popup=popup(f"Stop {number}: {station['name']}"),
                      icon=folium.Icon(color="orange", icon="flash")).add_to(route_map)
    return route_map.get_root().render()


def plan_trip(origin_name, destination_name, rated_range, health, temperature, start_charge, search_radius):
    """Plan a trip. Health and start_charge are shares from 0 to 1."""
    places = []
    for field, name in (('origin', origin_name), ('destination', destination_name)):
        place = geocode(name)
        if place is None:
            raise TripError(f'Could not find "{name}". Try adding the city or country.', field)
        places.append(place)
    result = get_route(*places)
    if result is None:
        raise TripError('No driving route was found between these places.')
    route, distance, hours = result

    full_range = rated_range * health / temperature_factor(load_trips(), temperature)
    stations = add_positions(find_charging_stations(route, search_radius), route, distance)
    stops = plan_stops(stations, distance, max(start_charge - RESERVE, 0) * full_range, (CHARGE_TO - RESERVE) * full_range)
    return Trip(distance, hours, full_range, distance / full_range, start_charge - distance / full_range,
                stations, stops, build_map(route, stations, stops or []))
