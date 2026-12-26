// A balloon with curved fabric panels, a swinging basket and a small fox pilot.
float band(float a, float b, float x) {return smoothstep(a-.003,a+.003,x)*(1.-smoothstep(b-.003,b+.003,x));}
float line2(float2 p,float2 a,float2 b){
    float2 pa=p-a, ba=b-a;
    return length(pa-ba*saturate(dot(pa,ba)/dot(ba,ba)));
}
float3 balloon(float2 uv,float t,float3 c,float aspect) {
    float z=1.09+.29*sin(.225*t-.4);
    float2 center=float2(aspect*(.135+.155*sin(.152*t+.45)),.119+.058*sin(t*.65));
    float2 p=(uv-center)/(.151*z);
    if(abs(p.x)>1.2 || abs(p.y) > 2.25) return c;
    float swing=.055*sin(1.41*t)+.024*sin(.38*t);
    p=float2(p.x+swing*p.y,p.y-swing*p.x);
    float3 ink=float3(.16,.105,.19), lemon=float3(1.,.82,.31), cream=float3(1.,.95,.77);
    float3 red=float3(.91,.21,.137);
    float x=p.x, y=p.y;
    // Four tapered rigging lines from the envelope to the basket.
    for(int k=0;k<4;++k) {
        float a=float(k)/3.*2.-1.;
        float d=line2(p,float2(.355*a,-1.05),float2(.245*a,-1.79));
        c=mix(c,ink,1.-smoothstep(.006,.014,d));
    }
    float radius=y>-.36?sqrt(saturate(1.-y*y)):.933+.48*(y+.36)-.32*(y+.36)*(y+.36);
    float u=asin(clamp(x/max(radius,.001),-1.,1.));
    float lobe=cos(10.*u+.28*sin(t*.48));
    float edge=radius*(.99+.012*lobe);
    if(y<=1. && y>=-1.225 && abs(x)<edge+.011) {
        float panel=cos(5.*u+.14*sin(t*.48));
        float v=y+.083*x*x;
        float3 col=mix(red,cream,smoothstep(-.04,.04,panel));
        if(abs(v+.53)<.046||abs(v-.60)<.031||v< -1.035) col=lemon;
        if(abs(v+.53)<.009 || abs(v-.60)<.006) col=red;
        float shade=1.-.32*smoothstep(-.05,.95,x)-.158*smoothstep(.33,1.1,-y);
        col*=shade*(.965+.035*lobe);
        col+=.16*exp(-10.*((x+.455)*(x+.455)+(y-.37)*(y-.37)));
        col=mix(col,ink,.38*(1.-smoothstep(.015,.043,abs(panel))));
        c=mix(col,ink,smoothstep(edge-.012,edge+.011,abs(x)));
    }
    if(abs(x)<.214 && y< -1.19 && y> -1.27)c=ink;
    if(abs(x)<.17 && y< -1.20 && y> -1.24)c=lemon;
    // Scarf flutters in the wind.
    if(x>.06 && x<.59 && abs(y+1.70-.04*sin(x*16.-t*6.))<.039)c=red;
    float2 f=(p-float2(-.018,-1.61+.012*sin(t*1.7)))/.19;
    float fx=abs(f.x);
    if((fx<.93 && f.y>.17 && f.y<1.21-abs(fx-.68)*2.4) || length(f*float2(1.,1.21))<1.) {
        c=float3(1.,.49,.10);
        if(f.y>.81 || (f.y>.3 && f.y<.88-abs(fx-.68)*2.7))c=ink;
        if(f.y<-.17+.38*fx)c=cream;
        float blink=fract(t*.27)<.04?.066:.14;
        if(length((float2(fx,f.y)-float2(.39,.077))/float2(.09,blink))<1. ||
            length((f-float2(0,-.22))*float2(1.,1.42))<.14)c=ink;
    }
    if(y< -1.715 && y> -2.07 && abs(x)<.278+.11*(y+1.72)) {
        c=mix(float3(.83,.376,.13),ink,.45*smoothstep(.0,.16,x));
        if(abs(x)>.207 || abs(y+1.875)<.012 || y< -2.03)c=ink;
        if(y> -1.795)c=lemon;
        if(y> -1.733 || abs(y+1.795)<.016)c=ink;
    }
    return c;
}
float3 cartoonScene(float2 uv,thread const Scene &s,float aspect,float motion,float lens,bool pilot) {
    float t=s.time;
    float2 p=uv/lens;
    float3 c=mix(s.horizon,s.zenith,smoothstep(-.21,.59,p.y));
    float2 sun=s.light.xy/s.light.z;
    float d=length(p-sun);
    c+=s.glow*(.24*exp(-d*4.)+.06*(1.-smoothstep(.132,.134,d)));
    if(s.orb!=3) c=mix(c,s.glow,1.-smoothstep(.090,.093,d));
    if(s.sky==1 || s.sky==2 || s.orb==2)c=skyColor(normalize(float3(p,1.)),s);
    float drift=motion*t*.041;
    if(s.sky==0) {
        for(int k=0;k<4;++k){
            float2 q=p+float2(drift*.45+t*.014+float(k)*.693+s.seed.x*.02,-.335+.077*k);
            q.x=fract(q.x*.51)*1.96-.98;
            float a=min(length(q*float2(.76,1.))-.063,length((q-float2(.089,-.034))*float2(.75,1.))-.066);
            a=min(a,length((q+float2(.083,.044))*float2(.8,1.))-.047);
            c=mix(c,mix(s.horizon,float3(1.,.96,.82),.78),.74*smoothstep(-.071,-.069,q.y)*(1.-smoothstep(-.001,.001,a)));
        }
    }
    float2 ground=p;
    bool water=s.liquid!=2 && p.y<-.176;
    if(water){
        ground.y=-.352-p.y;
        ground.x+=.047*(noise2(p*float2(15.,211.)+t)-.5);
    }
    // Perspective scale and parallax vary by ridge depth.
    for(int j=0;j<5;++j) {
        float layer=float(j);
        float x=ground.x+drift*(.24+.18*layer*layer)+s.seed.y*.18+layer*3.;
        float h=.084-layer*.079+.19*(noise2(float2(x*2.5,layer))-.5);
        if(s.land==1 || s.land==3)h+=.065*sin(x*5.);
        else {
            float v=1.-abs(fract(x*1.9)*2.-1.);
            h+=.122*v+.058*(noise2(float2(x*18.,layer))-.5);
            if(s.land==5)h+=.093*smoothstep(.48,.51,v);
        }
        if(s.land==2)h-=.145;
        if(s.land==4)break;
        float3 shade=mix(s.horizon,s.shadow,.32+.166*layer);
        if(s.cover==3 || s.cover==2)shade=mix(shade,s.stone,.45);
        float3 face=mix(shade,s.glow,.17);
        float3 col=fract(x*1.9)>.5?shade:face;
        if(s.land==1||s.land==3)col=shade;
        if(s.cover==1 && ground.y>h-.042-.016*sin(x*88.) && j<3)
            col=mix(s.horizon,float3(1.),.64);
        c=mix(c,col,1.-smoothstep(h-.001,h+.001,ground.y));
        if(j>=2 && s.land!=1 && s.land!=5) {
            float u=x*(51.-layer*9.);
            float z=(ground.y-h)/(.023*(1.+rnd(float2(u,layer)))*(layer-1.));
            if(z>0. && z<1. && abs(fract(u)-.5)<(.48-.47*z)*(.95-.45*fract(3.*z)))
                c=shade*.77;
        }
    }
    if(water) {
        c=mix(c,s.water,.49);
        float q=noise2(p*float2(18.,184.)+float2(t*.44,t*.86));
        c+=s.glow*(.17+.65*exp(-9.*abs(p.x-sun.x)))*smoothstep(.61,.86,q);
    }
    for(int j=0;j<6;++j) {
        float a=float(j);
        float2 q=p-float2(fract(.81-t*.036+a*.024)*2.8-1.4,.248+.035*sin(t*.29+a)+a*.012);
        q*=1.+a*.16;
        float x=abs(q.x);
        float wing=x*(.95*sin(t*5.+a)-.2)+.007*sin(87.*x);
        if(x<.033 && abs(q.y-wing)<.0029-.069*x)c=s.shadow*.54;
    }
    return pilot?balloon(uv,t,c,aspect):c;
}
