"""What the garage keeps of a drive by a person. The person at the wheel is in game/room/person.cpp."""
import math
import again
from circuit import LENGTH
from drivelog import Log,clock
import learn
def report(self,a,room,fuel):
    """What the garage keeps of this drive, or None for one that was hardly begun. One that ends in a crash counts from where it began, even before the line."""
    log=self.log
    if not log or (a.s-log.notes.start<100 if a.wrecked else a.s-log.start<1000) or log.held<min(1200,.5*log.n):return None      # half a minute at the wheel, or half of the drive
    laps=[round(x,2) for x in a.laps_done];n=max(1,log.n);best=min(laps) if laps else None;t=room.t
    out=dict(by='owner',kind='test drive' if room.alone else 'race' if not room.solo else 'practice race',finished=bool(laps),laps=laps,
             **log.result(a,t,log.fuel-fuel,weather=room.weather.kind if room.weather else 'Dry'),by_hand=round(log.held/n,2),
             systems_on=[k for k,on in (('traction control',self.tc),('ABS',self.abs)) if on],places=log.table(),story=log.notes.story(a))
    bad=len(log.off)
    out['summary']=(f'Lap {clock(best)}' if laps else f'{out["distance_km"]:.1f} km, no whole lap')+f', {out["weather"].lower()}, '+(f'{bad} incident{"s" if bad>1 else ""}' if bad else 'clean')+('' if out['by_hand']>.98 else f', {out["by_hand"]:.0%} of it by you')
    return out

class Hand(Log):
    """The log of a drive by a person: also each place on its own."""
    def __init__(self,a,pilot,room):
        self.notes=learn.Recorder(a,room);super().__init__(a,LENGTH*round(a.s/LENGTH),self.notes.ratio,self.notes.long,max((h['id'] for h in a.hits),default=0));self.notes._d=self._d
    held=property(lambda self:self.data().held);n=property(lambda self:self.data().n)
    def note(self,text):
        if len(self.off)<200:self.off.append(text)
    def result(self,a,t,used,**about):return super().result(a,t,used,splits=self.data().parts,s0=0.,**about)
    def table(self):
        """Every place, in the order in which it was reached. pace: speed as a share of what the built-in driver plans there with this car."""
        s=self.room_tick;deg=math.degrees
        return [dict(place=p['place'],slowest_kmh=round(p['low']*3.6),fastest_kmh=round(p['high']*3.6),pace=round(p['use']/p['n'],2),balance=round(deg((p['front']-p['rear'])/p['bend']),1) if p['bend']>12 else None,
                     largest_slide=round(p['angle'],1),wheels_locked_s=round(p['lock']*s,1),coasting_s=round(p['lift']*s,1),off_the_road_s=round(p['wide']*s,1)) for p in self.data().places]
    room_tick=.025
