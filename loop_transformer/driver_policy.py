"""The pace beside other cars, for the camera model. The forecast is C++ and runs in a copy of the world, never in the race."""
from native import lib

def traffic(room,a):
    """Pace factor for the next moments: 1, or the fastest slower pace that avoids trouble. Call without the room lock."""
    with room.lock:p=lib.room_pace(room._r,a._c)                       # copies what it needs
    return lib.room_pace_find(p)
