// Evaluate the coordinate networks at pixel centers, front to back in storage order.
uint2 ij = thread_position_in_grid.xy;
float scale=720.f/control[1];
float2 p=(float2(ij)+.5f)*scale;
float x=p.x, y=p.y;
float t=control[3], horizon=control[4], wet=control[5], light=control[6];
float3 top=float3(control[7],control[8],control[9]);
float3 low=float3(control[10],control[11],control[12]);
float3 ground=float3(control[13],control[14],control[15]);
float3 nearCol=float3(control[16],control[17],control[18]);
float3 gleam=float3(control[19],control[20],control[21]);
float2 sun=float2(control[22],control[23]);
float shore=control[24], seed=control[25];
float d=distance(p,sun);
float3 rgb=mix(top,low,smoothstep(-50.,horizon,y));
rgb+=gleam*(.35*exp(-.0038*d)+.25*exp(-.014*d))*light;
rgb=mix(rgb,gleam,light*(1.-smoothstep(67.-scale,67.+scale,d)));
float waterDepth = y-horizon;
float wave=.029*x+sin(x*.019+t*.49)+t*.65;
float edge=shore+.087*(x-640.)+12.*sin(.011*x+t*.5)+6.*sin(wave)+14.*sin(t*1.3);
if (waterDepth>0.) {
    float v=waterDepth/(720.-horizon);
    float3 base=mix(ground,nearCol,pow(v,.67));
    if (wet>.5){
        float band=waterDepth*(.39-.165*v);
        float n=sin(2.3*band+sin(.024*x+t*1.4)+2.7*t+1.1*sin(.084*x+t*.9));
        float m=sin(1.1*band+sin(.041*x-t*.6)+t*1.28);
        float k=sin(.08*x+.38*band+cos(1.31*band+t*1.6)-t*.78);
        base+=float3(.031,.052,.056)*(n+.48*m);
        float glitter=exp(-abs(sun.x-x+27.*k+24.*m)/(34.+v*86.));
        base=mix(base,gleam,light*glitter*min(1.,.17+.98*smoothstep(.1,1.2,n+m+.65*k)));
        base+=.21*gleam*smoothstep(1.8,2.32,k+n+.45*m);
        float b=y-edge;
        if(shore<720.) {
            float3 sand=mix(nearCol,low,.23);
            float lane=x+control[26];
            float fleck=sin(.14*lane+.8*y)+.55*cos(.077*lane-1.07*y)+.75*sin(.045*lane+.11*y);
            sand+=.09*smoothstep(1.97,2.29,fleck);
            sand-=.077*smoothstep(1.98,2.29,-fleck);
            float3 foam=mix(gleam,float3(1.),.55);
            float f=b+3.1*k+1.25*n;
            base=mix(base,foam,.72*smoothstep(-18.,-1.,f+4.*n));
            base=mix(base,sand*(.80+.2*smoothstep(5.,60.,b)),smoothstep(.0,3.,f));
            base=mix(base,foam,.81*(1.-smoothstep(1.,3.,abs(f+21.+m*3.))));
            base=mix(base,foam,.35*(1.-smoothstep(.8,2.3,abs(f+54.+k*6.+m*4.))));
        }
    }
    rgb=base;
}
// The 2-bit transformer provides a low-frequency light and tint residual.
float2 g=clamp(float2(x/1280.,y/720.),0.,.99999)*float2(9.,5.);
int j=(int(g.y)*10+int(g.x))*3;
float3 z=float3(0.);
for (int k=0;k<3;k++) {
    z[k]=mix(mix(latent[j+k],latent[j+k+3],fract(g.x)),
             mix(latent[j+k+30],latent[j+k+33],fract(g.x)),fract(g.y));
}
rgb+=.048*tanh(z);
for(int i=0;i<int(control[2]);++i) {
    int b=i*24;
    if(x<nodes[b]||x>nodes[b+2]||y<nodes[b+1]||y>nodes[b+3]) continue;
    float u=nodes[b+4]*x+nodes[b+5]*y+nodes[b+6];
    float v=-nodes[b+5]*x+nodes[b+4]*y+nodes[b+7];
    float2 bounds=float2(nodes[b+10],nodes[b+11]);
    float2 slope=0.;
    for(int r=int(nodes[b+12]);r<int(nodes[b+13]);r++){
        float a=u-weights[3*r];
        float2 w=float2(weights[3*r+1],weights[3*r+2]);
        bounds+=w*max(a,0.f);
        slope+=a>0.?w:float2(0.);
    }
    float2 ydist=float2(v-bounds.x,bounds.y-v)*rsqrt(1.+slope*slope);
    float dist=min(min(ydist.x,ydist.y),min(u-nodes[b+8],nodes[b+9]-u));
    float alpha=nodes[b+14]*saturate(.5+dist/scale);
    float3 a=float3(nodes[b+16],nodes[b+17],nodes[b+18]);
    float3 e=float3(nodes[b+20],nodes[b+21],nodes[b+22]);
    rgb=mix(rgb,mix(a,e,saturate((u-nodes[b+8])/(nodes[b+9]-nodes[b+8]))),alpha);
}
float2 uv=p/float2(1280.,720.)-.5;
rgb*=1.-.24*dot(uv,uv);
uint h=ij.x*1597334677u+ij.y*3812015801u+uint(seed);
h=(h^(h>>16))*2246822519u;
rgb+=.031*(float(h)/4294967296.-.5);
uint n=(ij.y*uint(control[0])+ij.x)*3;
for(int k=0;k<3;k++)out[n+k]=uchar(.5+255.*saturate(rgb[k]));
