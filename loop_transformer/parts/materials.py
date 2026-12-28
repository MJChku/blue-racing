"""Material data and the few shape formulas the catalogue needs. SI units.

Densities, moduli and strengths are handbook values for typical alloys; `mass` of a casting uses a `fill` share, which is an estimate.
"""
import math
# density kg/m3, Young's modulus Pa, shear modulus Pa, yield Pa, heat capacity J/kg K
MATERIALS={
 'steel':(7850,205e9,80e9,420e6,475),'spring steel':(7850,206e9,79.3e9,1500e6,475),'chromoly':(7850,205e9,80e9,700e6,475),
 'alloy':(2700,70e9,26e9,275e6,900),'alloy 7075':(2810,71e9,26.9e9,500e6,870),'cast alloy':(2680,72e9,27e9,230e6,880),'magnesium':(1800,45e9,17e9,160e6,1020),
 'iron':(7200,120e9,48e9,250e6,460),'titanium':(4430,114e9,43e9,860e6,526),'copper':(8900,120e9,45e9,70e6,385),'brass':(8500,100e9,37e9,200e6,380),'inconel':(8190,200e9,77e9,1030e6,435),
 'carbon':(1580,70e9,5e9,600e6,900),'carbon ceramic':(2350,30e9,12e9,40e6,1100),'plastic':(1140,2.5e9,.9e9,60e6,1500),'rubber':(1150,5e6,1.7e6,15e6,1900),
 'glass fibre':(1850,20e9,4e9,200e6,1100),'friction iron':(4500,10e9,4e9,30e6,800),'glass':(2500,70e9,29e9,45e6,840),'foam':(60,5e6,2e6,1e5,1400),'leather':(900,1e8,4e7,1e7,1500)}
CONDUCTIVITY={'iron':48.,'carbon ceramic':35.}          # W/(m K); iron as measured by Zedi (2018), table 1; the other an estimate for C/SiC
ULTIMATE={'chromoly':850e6,'titanium':930e6}            # tensile strength, Pa
def tube_area(r,inner):return math.pi*(r*r-inner*inner)
def tube_second(r,inner):return math.pi/4*(r**4-inner**4)
def density(m):return MATERIALS[m][0]
def shear(m):return MATERIALS[m][2]
def rod_volume(r,l,inner=0.):return math.pi*(r*r-inner*inner)*l
def rod_mass(m,r,l,inner=0.):return density(m)*rod_volume(r,l,inner)
def plate_mass(m,x,y,z,fill=1.):return density(m)*x*y*z*fill
# Coil spring: k = G d^4 / (8 D^3 n) for close-coiled round wire (Shigley, Mechanical Engineering Design, ch. 10).
def coil_rate(wire,coil,active,m='spring steel'):return shear(m)*wire**4/(8*coil**3*active)
def coil_mass(wire,coil,turns,m='spring steel'):return density(m)*math.pi*wire**2/4*math.pi*coil*turns
def coil_solid(wire,turns):return wire*turns
# Torsion bar: k = G J / L; with an arm of length a the rate at its end is k / a^2.
def tube_polar(r,inner):return math.pi/2*(r**4-inner**4)
def torsion_rate(r,inner,length,m='chromoly'):return shear(m)*tube_polar(r,inner)/length
# Blade in bending: k = 3 E I / a^3. A blade turned by an angle has an inertia between its flat and upright values.
def blade_rate(thick,wide,arm,angle,m='spring steel'):
    flat,up=wide*thick**3/12,thick*wide**3/12
    return 3*MATERIALS[m][1]*(flat*math.cos(angle)**2+up*math.sin(angle)**2)/arm**3
