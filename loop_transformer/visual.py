"""Decoder from transformer slots to a procedural 3D radiance field on Metal."""
from pathlib import Path
import mlx.core as mx
import numpy as np

from loop import GROUPS

# Zenith, horizon, luminary, shadow, water, all in display RGB.
PALETTES = {
    "dusk": ("302458", "ffa46e", "fff4a9", "433360", "271e45"),
    "dawn": ("5151a0", "ffb9a7", "ffe6cb", "634683", "473777"),
    "noon": ("08539a", "c6ecff", "fff4d9", "375075", "006a86"),
    "night": ("030820", "495f9c", "c4eeff", "15183c", "070e27"),
    "violet": ("21084c", "f177b7", "ffb591", "331957", "200b40"),
}
ROCK = {"stone": "686064", "snow": "606578", "gold": "eb964c", "moss": "7f9855"}


def rgb(code):
    return [x / 255 for x in bytes.fromhex(code)]


SOURCE = """
uint2 id=thread_position_in_grid.xy;
uint width=uint(ctrl[0]), height=uint(ctrl[1]);
float2 uv=(float2(id)+.5-.5*float2(width,height))/float(height);
uv.y=-uv.y;
Scene s;
s.seed=float2(ctrl[2],ctrl[3]);
s.time=ctrl[4]; s.land=int(ctrl[5]); s.liquid=int(ctrl[6]); s.orb=int(ctrl[7]);
s.sky=int(ctrl[8]); s.cover=int(ctrl[9]); s.weather=int(ctrl[10]);
s.strength=ctrl[11]; s.haze=ctrl[12];
s.zenith=float3(ctrl[13],ctrl[14],ctrl[15]);
s.horizon=float3(ctrl[16],ctrl[17],ctrl[18]);
s.glow=float3(ctrl[19],ctrl[20],ctrl[21]);
s.shadow=float3(ctrl[22],ctrl[23],ctrl[24]);
s.water=float3(ctrl[25],ctrl[26],ctrl[27]);
s.stone=float3(ctrl[28],ctrl[29],ctrl[30]);
s.light=normalize(float3(ctrl[31],ctrl[32],1.));
float3 ro=float3(ctrl[33],ctrl[34],ctrl[35]);
float3 rd=normalize(float3(uv.x,uv.y-.064,ctrl[36]));
float3 color=ctrl[37]>0.?cartoonScene(uv,s,float(width)/height,ctrl[38],ctrl[36],ctrl[39]>0.):traceScene(ro,rd,s);
if(s.weather>0){
    for(int j=0;j<3;++j){
        float2 rain=uv*float2(34.,s.weather==1?34.:5.)*(1.+j*.52);
        rain+=float2(.38,1.)*s.time*(1.8+j);
        float2 q=fract(rain)-.16-.68*float2(rnd(rain),rnd(rain+2.));
        color+=.6*smoothstep(.79,.98,rnd(rain-12.))*exp(-dot(q,q)*130.);
    }
}
color*=1.035-.14*dot(uv,uv);
color+=.021*(rnd(float2(id))-.5);
uint i=(id.y*width+id.x)*3;
pixels[i]=uchar(saturate(color.r)*255.+.5);
pixels[i+1]=uchar(saturate(color.g)*255.+.5);
pixels[i+2]=uchar(saturate(color.b)*255.+.5);
"""


class Renderer:
    def __init__(self, plan, seed):
        self.plan = plan
        self.seed = np.random.default_rng(seed).uniform(0, 90, 2).tolist()
        self.kernel = mx.fast.metal_kernel(
            name="landscape", input_names=["ctrl"], output_names=["pixels"],
            header="\n".join(Path(__file__).with_name(f).read_text() for f in ("field.metal", "cartoon.metal")), source=SOURCE)

    def frame(self, width, height, seconds):
        p = self.plan
        ids = [list(GROUPS[k]).index(p[k]) for k in
               ["land", "water", "orb", "sky", "cover", "weather"]]
        strength = 1.65 if p["speed"] == "fast" else 1.
        time = seconds * strength
        x, y, z = {"left": (-.24, 0, 0), "right": (.24, 0, 0),
                   "forward": (0, 0, .33), "rise": (0, .18, 0), "fixed": (0, 0, 0)}[p["motion"]]
        colors = [v for code in PALETTES[p["hour"]] for v in rgb(code)]
        sun_x = {"west": -.29, "east": .29, "middle": 0.}[p["position"]]
        sun_y = .215 if p["orb"] == "planet" else .22 if p["orb"] == "moon" else .16
        lens = {"normal": 1., "wide": .76, "close": 1.28}[p["lens"]]
        haze = {"mist": .052, "fog": .122, "crisp": .025}[p["haze"]]
        travel = 4 * np.sin(time / 4)
        controls = [width, height, *self.seed, time, *ids, strength, haze, *colors,
                    *rgb(ROCK[p["cover"]]), sun_x/lens, sun_y/lens, travel*x, 1.18+travel*y, travel*z, lens,
                    int(p["style"]=="toon"), 0 if p["motion"]=="fixed" else -1 if x<0 else 1,
                    int(p["subject"]=="balloon")]
        frame, = self.kernel(inputs=[mx.array(controls, dtype=mx.float32)],
                             grid=(width, height, 1), threadgroup=(16, 16, 1),
                             output_shapes=[(height, width, 3)], output_dtypes=[mx.uint8])
        return np.array(frame)
