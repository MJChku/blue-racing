"""Laminates and sizes of the body panels, worked out from their geometry. SI units.

Areas and lengths are measured on the drawn shapes with tools/measure_shells.mjs. Laws are named where they are used; what is an
estimate says so. Drag, downforce and side areas are force over dynamic pressure, m^2.
"""
import math
from .geometry import HALF_BODY
from .materials import MATERIALS,density
# Material: thickness of the outer and of the inner skin, m. Hand-laid glass fibre and sheet that a panel beater can form.
SKINS=dict(carbon=('carbon',.0016,.0012),fibreglass=('glass fibre',.0020,.0015),aluminium=('alloy',.0012,.0010))
def skins(kind,outer,inner):
    """Mass of the two skins of a panel with these areas, m^2."""
    m,a,b=SKINS[kind];return density(m)*(outer*a+inner*b)
PRESSURE,RIB=900.,.35                    # Pa of suction on a panel at 250 km/h (about .3 q), and m between its ribs
def bulge(kind):
    """m that a panel lifts between its ribs at 250 km/h: a simply supported square plate, w = .0443 p a^4 / (E t^3) (Timoshenko)."""
    m,t,_=SKINS[kind];return .0443*PRESSURE*RIB**4/(MATERIALS[m][1]*t**3)
def step(kind,length):
    """Area of the steps that a softer panel leaves along its shut lines, m^2."""
    return round(length*max(0.,bulge(kind)-bulge('carbon')),5)
def materials(mass,outer,inner,line,share=.72):
    """The same panel in carbon, glass fibre and aluminium. `mass` in carbon includes frames, latches and hinges, which stay."""
    metal=mass-skins('carbon',outer,inner)+skins('aluminium',outer,inner)
    return [('carbon','Carbon',mass,'',{}),('fibreglass','Glass fibre',mass/share,'Heavier and softer, but cheap to patch',dict(step=step('fibreglass',line))),
            ('aluminium','Aluminium',metal,'Sheet metal: heavier than carbon, dents instead of cracking',dict(step=step('aluminium',line)))]
# ---------- wheel arches ----------
ARCH=dict(front=dict(wide=.045,area=.0066),rear=dict(wide=.050,area=.0127))      # m wider, and m^2 of frontal area each
SHADOW=.48                               # share of a rear arch that stands out beyond a wide front arch when seen from ahead
STANDARD_TYRE=dict(f=.265,r=.305)          # m wide
LIMIT=dict(front=HALF_BODY,rear=HALF_BODY)      # m from the middle of the car to where the tyre begins to touch the standard arch
# ---------- long tail ----------
TAIL=dict(length=.24,taper=math.radians(9),width=1.71,height=.62,side=.154)
# ---------- fin ----------
FIN=dict(short=dict(area=.074,mass=.9),tall=dict(area=.216,mass=1.7))
# ---------- roof scoop ----------
SCOOP=dict(area=.029,capture=.020)
def effectiveness(ntu,ratio):
    """Crossflow heat exchanger, both flows unmixed (Kays and London, Compact Heat Exchangers)."""
    return 1-math.exp((math.exp(-ratio*ntu**.78)-1)*ntu**.22/ratio)
def scoop_cooling(base=.70,ratio=.5,flow=1+SCOOP['capture']/.060):
    """How much better the intercoolers work with a third more cooling air than their side ducts bring."""
    lo,hi=.1,10.
    for _ in range(60):
        n=(lo+hi)/2
        if effectiveness(n,ratio)<base:lo=n
        else:hi=n
    return round(effectiveness(n,ratio/flow)/base,4)
