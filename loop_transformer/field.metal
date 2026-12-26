// Hand-authored continuous landscape decoder. All positions are in world space.
float rnd(float2 p) {
    uint2 v = as_type<uint2>(int2(floor(p)));
    uint x = (v.x * 1597334677u) ^ (v.y * 3812015801u) ^ 3550771u;
    x ^= x >> 16; x *= 2246822519u; x ^= x >> 13; x *= 3266489917u; x ^= x >> 16;
    return float(x) * 2.32830644e-10f;
}
float noise2(float2 p) {
    float2 f = fract(p); f = f*f*(3.-2.*f);
    return mix(mix(rnd(p),rnd(p+float2(1,0)),f.x),
               mix(rnd(p+float2(0,1)),rnd(p+1.),f.x), f.y);
}
float2 turn(float2 p){ return float2(.8*p.x-.6*p.y,.6*p.x+.8*p.y); }
float fractal(float2 p) {
    float n=0., a=.52;
    for(int i=0;i<6;++i){n+=a*noise2(p);p=turn(p)*2.08+5.1;a*=.5;}
    return n;
}
struct Scene {
    float2 seed;
    float3 zenith, horizon, glow, stone, shadow, water, light;
    float haze, time, strength;
    int land, liquid, orb, sky, cover, weather;
};
float surface(float2 p, thread const Scene &s) {
    if(s.land==4) return -1.;
    float2 q = p*.235+s.seed;
    float basin = smoothstep(1.5,8.,abs(p.x+.95*sin(.7*p.y))+p.y*.28);
    if(s.land==1) {
        float v = noise2(q*.57)*1.8;
        float d = fract(p.y*.15+.073*p.x+v);
        return (.94-abs(d-.61)*(d<.61?1.52:2.48))*.91 + .55*noise2(q*1.31)
            + .05*noise2(q*5.1) - .49;
    }
    if(s.land==3) return (fractal(q*.74)*2.7-.63)*(.16+basin*1.65)-.22;
    float ridges=0., amp=.565;
    for(int i=0;i<6;++i) {
        float n=1.-abs(2.*noise2(q)-1.);
        ridges+=amp*n*n;
        q=turn(q)*2.13+3.14;
        amp*=.49;
    }
    float h=(ridges*2.45+noise2(s.seed+p*.112)*2.4-1.01);
    if(s.land==2) return h*basin*1.13-.84;
    if(s.land==5) return (smoothstep(.82,1.6,h)*3.3+.47*h)*basin-.42;
    return h*(.12+basin*1.85)-.44;
}
float terrainHit(float3 ro,float3 rd,thread const Scene &s) {
    if(s.land==4) return 100.;
    float t=.06;
    for(int i=0;i<196;++i) {
        float3 p=ro+t*rd;
        if((rd.y>=0. && p.y>6.9) || t>48.) break;
        float h=p.y-surface(p.xz,s);
        if(h<.002) {
            float a=max(.0,t-.055-.038*t), b=t;
            for(int j=0;j<6;++j) {
                float mid=.5*(a+b); float3 test=ro+mid*rd;
                if(test.y>surface(test.xz,s)) a=mid; else b=mid;
            }
            return b;
        }
        t+=clamp(h*.44,.018+.003*t,.055+.038*t);
    }
    return 100.;
}
float3 skyColor(float3 rd,thread const Scene &s) {
    float h=max(rd.y,.0001);
    float3 c=mix(s.horizon,s.zenith,1.-exp(-h*3.85));
    float d=length(rd-s.light);
    float2 p=rd.xy/max(rd.z,.01);
    if(s.sky==1 || s.sky==2) {
        float2 u=p*3.4+s.seed;
        float neb=fractal(u+fractal(u)*1.8);
        c+=float3(.25,.16,.31)*pow(neb,2.5);
        for(int j=0;j<3;++j) {
            float2 g=p*(j==0?112.:j==1?225.:365.)+s.seed;
            float r=rnd(g);
            float2 f=fract(g)-.2-.6*float2(rnd(g+4.),rnd(g-9.));
            c+=smoothstep(.975,1.,r)*exp(-dot(f,f)*(j==0?20.:12.))*(1.-exp(-7.*h));
        }
        if(s.sky==2) {
            float x=p.x+.17*sin(4.*p.x+s.time*.27);
            float y=p.y-(.30+.14*sin(3.*x+.42*s.time)+.04*noise2(float2(x*9.,s.time*.15)));
            float ray=.24+.76*fractal(float2(x*23.-s.time*.52,1.));
            c+=mix(float3(.05,1.,.69),float3(.64,.24,1.),saturate(y*4.))
                *ray*smoothstep(-.035,.03,y)*exp(-max(y,0.)*6.8);
        }
    }
    if(s.orb!=3) {
        float radius=s.orb==2?.138:(s.orb==1?.048:.046);
        c+=s.glow*(.42*exp(-d*4.)+.45*exp(-d*17.));
        float2 a=(p-s.light.xy/s.light.z)/radius;
        float3 disc=s.glow*1.45;
        if(s.orb==1) disc*=.63+.42*fractal(a*3.6);
        if(s.orb==2) {
            float z=sqrt(saturate(1.-dot(a,a)));
            float v=fractal(float2(a.x*.93,a.y*6.2+sin(a.x*4.)*.21)+s.seed);
            disc=mix(s.horizon,s.glow*1.6,v)*(.25+.83*saturate(.75*z-.5*a.x+.45*a.y));
            float ring=length(float2(a.x,(a.y-.31*a.x)*4.1));
            if(ring>1.18 && ring<1.87 && (length(a)>1. || a.y<.31*a.x))
                c=mix(c,s.glow,.35+.31*sin(ring*76.));
        }
        float r=(s.orb==2)?length(a):d/radius;
        c=mix(c,disc,1.-smoothstep(.975,1.012,r));
    }
    if(s.sky==0) {
        float2 u=rd.xz/(.09+h)*float2(1.15,1.98)+s.seed;
        u.x+=s.time*.032;
        float a=fractal(u);
        float amount=smoothstep(.425,.72,a)*smoothstep(.01,.22,h);
        float edge=saturate((a-fractal(u+float2(.052,.06)))*7.+.25);
        c=mix(c,mix(s.zenith*.66,s.horizon,edge)+s.glow*exp(-d*4.)*.6,amount*.83);
    }
    return c;
}
float3 rockColor(float3 p,float t,thread const Scene &s) {
    float e=.0024+.00083*t;
    float2 u=float2(e,0);
    float3 n=normalize(float3(surface(p.xz-u,s)-surface(p.xz+u,s),2.*e,
                              surface(p.xz-u.yx,s)-surface(p.xz+u.yx,s)));
    float g=fractal(p.xz*8.+p.y*6.7+s.seed);
    float light=saturate(dot(n,normalize(s.light+float3(0,.26,0))));
    float vis=1.;
    for(int i=1;i<9;++i) {
        float ds=.036*float(i*i);
        float3 test=p+s.light*ds;
        vis=min(vis,saturate((test.y+.03-surface(test.xz,s))*5./ds));
    }
    float snow=smoothstep(.0,.38,p.y+g*.8+n.y*.84-(s.cover==1?1.36:3.32));
    if(s.cover==2 || s.cover==3 || s.land==1) snow=0.;
    float3 albedo=mix(s.stone*(.52+.81*g),float3(.98,.98,1.),snow);
    float3 c=albedo*(s.glow*light*(.23+.97*vis)+s.zenith*.47+.07)+s.shadow*(.33+.46*n.y);
    if(s.land==1) c+=.024*sin(112.*p.z+g*6.);
    float fog=1.-exp(-s.haze*t*(.48+.74*exp(-max(0.,p.y))));
    return mix(c,s.horizon,fog);
}
float3 traceScene(float3 ro,float3 rd,thread const Scene &s) {
    float waterT=rd.y<-.001 && s.liquid!=2 ? -ro.y/rd.y : 200.;
    float t=terrainHit(ro,rd,s);
    if(t<waterT) {
        if(t>49.) return skyColor(rd,s);
        return rockColor(ro+t*rd,t,s);
    }
    float3 p=ro+waterT*rd;
    float2 g=p.xz*float2(3.,15.)+s.seed;
    float ripple=(fractal(g+float2(s.time*.62,s.time*1.42))-.5);
    float ripple2=noise2(g*2.5-s.time)-.5;
    float rough=(s.liquid==1?.37:.082)*s.strength;
    float3 up=normalize(float3(rough*.42*ripple2,1.,rough*(ripple+.27*ripple2)));
    float3 refl=reflect(rd,up);
    refl.y=abs(refl.y);
    float t2=terrainHit(p+float3(0,.012,0),refl,s);
    float3 c=t2>49.?skyColor(refl,s):rockColor(p+t2*refl,t2+waterT,s);
    float shine=pow(saturate(dot(s.light,refl)),340.);
    float f=.22+.68*pow(1.-saturate(-rd.y),2.7);
    return mix(s.water*(.8+ripple*.37),c,f)+shine*s.glow*.69;
}
