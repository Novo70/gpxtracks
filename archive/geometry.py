import math

R = 6371.0088


def arc(a,b):
    x,y = map(math.radians,(a[0],b[0]))
    h = math.sin((y-x)/2)**2 + math.cos(x)*math.cos(y)*math.sin(math.radians(b[1]-a[1])/2)**2
    return 2*math.asin(math.sqrt(min(1,max(0,h))))


def gap(segments):
    return 1000 * R * arc(segments[0][0], segments[-1][-1])


def bounds(segments):
    """Spherical cap around the first point, including all shorter great-circle arcs."""
    center = segments[0][0]
    angle = max(arc(center, p) for part in segments for p in part)
    # Caps smaller than a hemisphere are geodesically convex. Otherwise skip pruning.
    radius = math.pi if angle >= math.pi/2 - 1e-10 else angle
    return (*center, R*radius)


def restrict(conn, point, radius):
    def nearby(lat, lon, extent):
        return (None in (lat, lon, extent) or
                R*arc(point, (lat, lon)) <= extent + radius + 1e-6)

    conn.create_function('nearby', 3, nearby, deterministic=True)
    return ' WHERE nearby(center_lat,center_lon,radius_km)'
