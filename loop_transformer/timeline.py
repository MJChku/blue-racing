"""Time-ordered instructions over the same actor. Positions integrate velocity."""
from dataclasses import dataclass
from math import floor


@dataclass(frozen=True)
class Pose:
    source: str
    target: str
    blend: float
    distance: float


def at_time(sequence, seconds, t, speed):
    """Equal-duration beats with smooth transitions centered on each boundary."""
    beat = seconds/len(sequence)
    transition = min(beat*.4, .36)
    index = max(0,min(len(sequence)-1, floor((t+transition/2)/beat)))
    distance = sum(speed(a)*beat for a in sequence[:index])
    elapsed = t-index*beat
    current = sequence[index]
    if index == 0 or elapsed >= transition/2:
        return Pose(current, current, 0., distance+elapsed*speed(current))
    previous = sequence[index-1]
    u = (elapsed+transition/2)/transition
    # Integrate the cubic smoothstep, so the stance position does not jump.
    distance += (elapsed*speed(previous) +
                 (speed(current)-speed(previous))*transition*(u**3-.5*u**4))
    return Pose(previous, current, u*u*(3-2*u), distance)


def actions(words, actor, positions, verbs, fallback):
    """Assign finite verbs to the preceding actor until a new subject appears."""
    end = min((j for j in positions if j>actor), default=len(words))
    local = [(i, v) for i,v in verbs if actor<i<end]
    if not local:
        return [fallback]
    result=[local[0][1]]
    for j in range(1,len(local)):
        if 'then' in words[local[j-1][0]+1:local[j][0]]:
            result.append(local[j][1])
    return result
