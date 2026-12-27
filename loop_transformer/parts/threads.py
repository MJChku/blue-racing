"""Laws of a threaded fastener. Only this module knows them, so the engine's bolt laws can replace it.

The helix is an inclined plane wrapped round a cylinder. With pitch p, pitch radius r2, half flank angle 30 deg and head bearing radius rh:
    tightening torque = F (p/2pi + mu r2/cos30 + mu rh),   loosening torque = F (-p/2pi + mu r2/cos30 + mu rh)
Bolt stiffness is E A / L, reduced because the clamped parts, washers and threads also give (MEMBERS, an estimate).
"""
import math
# Coarse and fine ISO threads: pitch, hexagon across flats, socket key (mm).
THREADS={'M4x0.7':(.7,7,3),'M5x0.8':(.8,8,4),'M6x1':(1.,10,5),'M8x1.25':(1.25,13,6),'M10x1.5':(1.5,16,8),'M10x1':(1.,16,8),'M12x1.75':(1.75,18,10),
         'M12x1.25':(1.25,18,10),'M12x1.5':(1.5,19,10),'M14x1.5':(1.5,21,12),'M14x1.25':(1.25,16,12),'M16x1.5':(1.5,24,14),'M18x1.5':(1.5,27,14),'M20x1.5':(1.5,30,17),
         'M22x1.5':(1.5,32,17),'M30x1.5':(1.5,46,22),'M60x1.5':(1.5,75,0)}
# Minimum yield and tensile strength (MPa) and modulus (GPa). ISO 898-1 steel, ISO 3506 stainless, typical values for the rest.
GRADES={'8.8':(640,800,205),'10.9':(940,1040,205),'12.9':(1100,1220,205),'A4-70':(450,700,193),'Ti':(860,930,114),'brass':(200,340,100),'7075':(430,500,71)}
# Share of the free unwinding rate left with each kind of lock (estimates).
LOCKS={'none':1.,'spring':.6,'patch':.10,'nyloc':.08,'tab':.05,'wire':.02,'pin':0.}
FRICTION=.12       # lightly oiled steel
MEMBERS=.25        # stiffness left after clamped parts, washers and threads (estimate)
UNWIND=.12         # share of the slip that turns an unlocked thread under full transverse slip (estimate, Junker-type tests)

def stress_area(d,p):
    """ISO 898-1 tensile stress area, m^2 from mm."""
    return math.pi/4*(d-.938194*p)**2*1e-6
def torque_constants(d,p,mu=FRICTION):
    """Torque per newton of clamp (m) when tightening and when loosening."""
    helix=p/math.tau;rub=mu*((d-.649519*p)/2/math.cos(math.pi/6)+.65*d)
    return (helix+rub)*1e-3,(rub-helix)*1e-3
def constants(thread,grade,length):
    """Pitch, diameter (mm), yield load, breaking load (N), clamp per turn (N), plastic turns before it breaks."""
    p=THREADS[thread][0];d=float(thread[1:].split('x')[0]);a=stress_area(d,p);low,high,e=GRADES[grade]
    per=MEMBERS*e*1e9*a/((length+.8*d)*1e-3)*p*1e-3
    return p,d,low*1e6*a,high*1e6*a,per,.35+.006*length/p
def flow(low,high,q):
    """Load the shank carries after plastic stretch q (0 to 1 of the break point): hardening, then necking."""
    return low+(high-low)*4*q*(1-q)
def turn(state,turns,seat,per,low,high,room):
    """Turn a screw. state is (turns, clamp, condition). condition is 1 when new, falls with permanent stretch, 0 when broken.
    Returns the new state."""
    at,clamp,good=state;q=1-good
    at=at+turns
    if at<=0:return 0.,0.,good
    stretch=at-seat-q*room
    clamp=max(0.,per*stretch)
    if clamp>flow(low,high,q):
        # Find the plastic stretch that balances the elastic load; it only grows.
        a,b=q,1.
        if per*(at-seat-room)>=flow(low,high,1.):return at,0.,0.
        for _ in range(30):
            m=(a+b)/2
            if per*(at-seat-m*room)>flow(low,high,m):a=m
            else:b=m
        q=b;clamp=flow(low,high,q)
    return at,clamp,1-q
SHARED,NEAR,SETTLED=.10,.12,.06      # estimates: share lost next to the bolt, m over which it fades, and the step, as a share of the full clamp, that no longer moves the gasket
def shared(more,full,distance):
    """Clamp that a tight bolt loses when another one, `distance` m away on the same gasket, gains `more` (elastic interaction, Bickford:
    10 to 40 % goes in one round on a gasketed joint). The gasket gives, so the bolts that went first are slack at the end of a round."""
    return SHARED*more*math.exp(-distance/NEAR) if more>SETTLED*full else 0.
def turns_for(clamp,seat,per,good,room):
    """Position at which an elastic screw carries this clamp."""
    return seat+(1-good)*room+clamp/per
# Bolt fatigue after VDI 2230-1 for threads rolled before heat treatment. The preload does not change that endurance limit; what counts is how far the bolt load swings.
SHARE=.20          # share of an axial load that the bolt feels while the faces are still pressed together; the faces give up the rest (estimate, stiff flanges)
CYCLES=2e6         # load cycles at the endurance limit
NOTCH={'7075':.4,'brass':.4,'Ti':.9,'A4-70':.9}      # endurance of a thread against the steel grades (estimates)
def carried(clamp,axial):
    """Bolt load and face load under an external axial load per bolt, tension positive. Once the faces part the bolt carries everything."""
    faces=clamp-(1-SHARE)*axial
    return (max(0.,clamp+SHARE*axial),faces) if faces>0 else (axial,0.)
def endurance(d,grade):
    """Stress amplitude in Pa on the stress area that a thread of d mm stands for CYCLES cycles."""
    return .85*(150/d+45)*1e6*NOTCH.get(grade,1.)
def used(amplitude,limit,cycles):
    """Miner's share of life used. Above the limit life falls with the cube of the amplitude; below it with the fifth power (Haibach), as smaller swings
    still drive a crack that larger ones have started."""
    x=amplitude/limit;return cycles/CYCLES*x**(3 if x>1 else 5)
def loosen(slip,d,lock):
    """Turns lost when the joint slips by `slip` metres in total. Slip rolls the thread along its own circumference."""
    return UNWIND*LOCKS[lock]*slip/(math.pi*d*1e-3)
