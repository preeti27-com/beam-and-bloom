// Beam & Bloom - ray traced food studio.
// Used ONLY by tools/render_assets.py to pre-render the frames in /assets.
// SCENE is injected by the renderer:
//  1 mug  2 brownie  3 dip  4 waffle  5 glass drink  6 bean  7 strawberry  8 chunk  9 cafe room
uniform vec2 R; uniform vec2 C;           // resolution, principal-point shift
uniform float T; uniform int F;           // animation time (seconds), sample index
uniform vec3 camP, camT; uniform float fov;
uniform float P[12];                      // per-scene options
out vec4 o;

#define PI 3.14159265
float seed;
float rnd(){ seed=fract(sin(seed*91.3458+.137)*47453.5453); return seed; }
float h1(float n){ return fract(sin(n*127.1)*43758.5453); }
float h3(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float ns(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f);
  return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z); }
float fbm(vec3 p){ return .5*ns(p)+.25*ns(p*2.03+3.1)+.125*ns(p*4.1+7.7)+.0625*ns(p*8.3+1.3); }
mat2 rot(float a){ float c=cos(a),s=sin(a); return mat2(c,-s,s,c); }
float S(float a,float b,float x){ return smoothstep(a,b,x); }
float smin(float a,float b,float k){ float h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25; }
float smax(float a,float b,float k){ return -smin(-a,-b,k); }
float box(vec3 p,vec3 b,float r){ vec3 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r; }
float ell(vec3 p,vec3 r){ float k0=length(p/r),k1=length(p/(r*r)); return k0*(k0-1.)/max(k1,1e-4); }
float cap(vec3 p,vec3 a,vec3 b,float r){ vec3 pa=p-a,ba=b-a; return length(pa-ba*clamp(dot(pa,ba)/dot(ba,ba),0.,1.))-r; }
float cyl(vec3 p,float r,float h,float e){ vec2 d=vec2(length(p.xz)-r+e,abs(p.y)-h+e); return min(max(d.x,d.y),0.)+length(max(d,0.))-e; }
vec2 U(vec2 a,vec2 b){ return a.x<b.x?a:b; }

// ---------- shared food ----------
float dish(vec3 p,float r){            // plate / saucer with a gently lifted rim
  float q=length(p.xz), h=.07+.17*S(.55*r,r,q);
  return smax(abs(p.y-h)-.035,q-r,.06)*.8; }
float bean(vec3 p){
  float d=ell(p,vec3(.30,.17,.215));
  d=smax(d,p.y-.10,.06);
  float g=length(vec2(p.z-.035*sin(p.x*11.),(p.y-.115)*.8))-.032;
  return smax(d,-g,.03); }
float berry(vec3 p,out float leaf,out float sd){
  vec3 q=p; float w=mix(.52,1.06,S(-.5,.30,q.y)); q.xz/=w;
  float d=ell(q,vec3(.37,.47,.37))*.62;
  float a=atan(p.z,p.x)/(2.*PI)*11., v=(p.y+.5)*9.5; float row=floor(v);
  vec2 c=vec2(fract(a+.5*mod(row,2.))-.5,fract(v)-.5); c.x*=w*1.6;
  sd=S(.24,.12,length(c*vec2(1.,.62)));
  d+=.016*S(.36,.0,length(c*vec2(1.,.62)));
  vec3 l=p-vec3(0,.41,0); float la=atan(l.z,l.x); float k=2.*PI/7.;
  la=mod(la+k*.5,k)-k*.5; float lr=length(l.xz); l.x=lr*cos(la); l.z=lr*sin(la);
  leaf=ell(vec3(l.x-.17,l.y-.05*sin(lr*9.)-.02,l.z),vec3(.2,.022,.072))*.7;
  leaf=min(leaf,cap(p,vec3(0,.4,0),vec3(.05,.62,.02),.028));
  return d; }
float scoop(vec3 p,float r){
  float n=fbm(p*7.); float d=length(p)-r+.075*(n-.45);
  float a=atan(p.z,p.x);
  vec2 t=vec2(length(p.xz)-r*.93-.03*sin(a*9.+n*6.),p.y+r*.52);
  return smin(d,length(t)-.12-.05*ns(p*9.),.1)*.8; }
float whip(vec3 p,float r){            // piped cream rosette
  float y=clamp(p.y/(r*1.55),0.,1.);
  float a=atan(p.z,p.x)+p.y*3.2/r*.6;
  float rr=r*(1.-y*y*.55-y*.42)*(1.+.13*cos(a*7.));
  rr*=1.-.12*abs(sin(p.y*7.5/r*.62));
  float d=length(p.xz)-rr;
  return smax(smax(d,p.y-r*1.55,.1),-p.y,.08)*.55; }

vec2 berries(vec3 p,vec2 r,vec3 c,float s,vec2 ro){
  vec3 q=(p-c)/s; if(length(q)>1.1) return U(r,vec2((length(q)-.85)*s,7.));
  q.yz=rot(ro.x)*q.yz; q.xy=rot(ro.y)*q.xy; float l,sd; float d=berry(q,l,sd);
  r=U(r,vec2(d*s,7.+.4*sd)); return U(r,vec2(l*s,8.)); }

float dripLen(float a,float n,float t,float lo,float hi,float sd){
  float c=a/(2.*PI)*n, i=floor(c), u=fract(c)-.5;
  float hh=h1(mod(i,n)+sd); u-=(h1(mod(i,n)+sd+31.)-.5)*.28;
  return mix(lo,hi,hh*hh*.6+hh*.4)*S(0.,1.,t*(.7+.6*h1(mod(i,n)+sd+9.)))*exp(-u*u*26.); }

// ================= SCENES =================
#if SCENE==1
// P0 cup style(0 mug,1 bowl cup,2 espresso)  P1 surface look(0 bloom art,1 crema,2 cocoa foam)
// P2 topping (1 whipped cream + sauce)       P3 1=still
float lvl(){ return P[3]>.5?1.: S(.55,3.0,T); }
vec2 map(vec3 p){
  float s=P[0]>1.5?.72:1.; vec3 q=p; q.y-=.07; 
  vec2 r=vec2(dish(p,P[0]>1.5?1.45:1.78),1.);
  q/=s; float H=P[0]>.5&&P[0]<1.5?1.22:1.5, Rr=P[0]>.5&&P[0]<1.5?1.12:.93;
  float outer,inner;
  if(P[0]>.5&&P[0]<1.5){
    outer=smax(ell(q-vec3(0,H,0),vec3(Rr,H*1.02,Rr)),q.y-H,.05); outer=smin(outer,cyl(q-vec3(0,.08,0),.52,.08,.03),.12);
    inner=ell(q-vec3(0,H+.02,0),vec3(Rr-.075,H*.93,Rr-.075));
  } else { outer=cyl(q-vec3(0,H*.5,0),Rr,H*.5,.0); outer=smax(outer,length(max(abs(vec2(length(q.xz),min(q.y-.34,0.)))-vec2(Rr-.34,0.),0.))-.34,.06);
    inner=cyl(q-vec3(0,H*.5+.62,0),Rr-.075,H*.5+.5,.26); }
  vec3 k=q-vec3(Rr+(H<1.4?-.02:.10),H*(H<1.4?.62:.52),0); vec2 kt=vec2(length(k.xy*vec2(1.,.82))-(H<1.4?.27:.37),k.z);
  float hd=length(kt*vec2(1.,.75))-.085;
  float cup=smin(outer,hd,.1); cup=smax(cup,-inner,.045);
  r=U(r,vec2(cup*s*.85,1.));
  float L=lvl(), top=mix(.14,H-.17,L);
  float rad=length(q.xz);
  float rip=0.;
  if(P[3]<.5){ float am=S(.5,.8,T)*S(3.7,2.7,T); rip=.022*am*sin(rad*22.-T*26.)*exp(-rad*2.2); }
  if(L>0.001){ float cf=max(q.y-top-rip,inner+.012); r=U(r,vec2(cf*s*.9,2.)); 
  }
  if(P[3]<.5){
    float yb=mix(6.,top,S(.05,.62,T)), yt=mix(6.5,top-.3,S(2.75,3.2,T));
    if(yt>yb+.02){
      float w=.066+.005*sin(q.y*4.+T*22.)+.003*sin(q.y*9.+T*37.);
      vec3 sp=q; sp.x+=.02*sin(q.y*2.5+T*9.); w*=.75+.25*S(top,top+3.,q.y);
      float st=max(length(sp.xz)-w,max(q.y-yt,yb-q.y))*.8;
      st=smin(st,length(vec3(q.x,(q.y-top)*2.2,q.z))-.11*S(.55,.8,T)*S(3.2,2.8,T),.12);
      r=U(r,vec2(st*s,18.)); }
    for(int i=0;i<7;i++){ float fi=float(i),pd=.62+.2*h1(fi),ph=fract(T/pd+h1(fi+4.)),a=h1(fi+floor(T/pd+h1(fi+4.))*7.)*6.283;
      float on=S(.6,.7,T)*S(3.,2.8,T); if(on<.5)continue; float rr=.12+ph*.42;
      vec3 c=vec3(cos(a)*rr,top+.02+ph*(1.-ph)*1.5*(.5+.6*h1(fi+2.)),sin(a)*rr);
      r=U(r,vec2((length(q-c)-.026*(1.-ph*.5))*s,18.)); } }
  if(P[2]>.5){ vec3 w=q-vec3(0,top-.05,0); float d=whip(w,.70); r=U(r,vec2(d*s,13.));
    float a=atan(w.z,w.x); float H2=.62-dripLen(a,9.,1.,.1,.55,3.); r=U(r,vec2(smax(d-.03,(H2-w.y)*.5,.05)*s,4.)); }
  // scattered beans
  for(int i=0;i<3;i++){ float fi=float(i); vec3 c=i==0?vec3(-1.42,.25,.72):i==1?vec3(-1.12,.22,1.05):i==2?vec3(1.05,.22,1.15):vec3(-1.75,.13,1.75);
    if(P[0]>1.5) c*=vec3(.76,1.15,.76); vec3 b=p-c; b.xz=rot(fi*1.9+.4)*b.xz; b.yz=rot(.35*sin(fi*3.))*b.yz; r=U(r,vec2(bean(b/.72)*.72*.8,9.)); }
  return U(r,vec2(p.y,0.)); }
#endif

#if SCENE==2
// P0 1=still  P1 choc coat  P2 walnuts  P3 ice cream  P4 blondie  P5 caramel drizzle  P6 strawberry  P7 salt
vec2 map(vec3 p){
  vec2 r=vec2(dish(p,2.25),P[4]>.5?16.:1.);
  vec3 q=p-vec3(0,.60,0); q.xz=rot(.62)*q.xz;
  vec3 b=vec3(1.0,.43,1.0);
  float n=fbm(q*5.); float side=S(.36,.30,abs(q.y));
  float bd=box(q,b,.09)+.055*(n-.45)*(.4+side)+.018*ns(q*17.)*side;
  float cr=abs(ns(vec3(q.xz*3.2,1.))-.5); bd+=.03*S(.05,.0,cr)*S(.3,.42,q.y);
  if(P[4]>.5) bd=smax(bd,-(ell(q-vec3(1.05,.1,.2),vec3(.13,.1,.12))),.05);
  r=U(r,vec2(bd*.75,3.));
  float t=P[0]>.5?9.:T; float top=.43;
  float rad=length(q.xz), a=atan(q.z,q.x);
  if(P[1]>.5){
    float cov=mix(-.3,2.1,S(.55,2.7,t)); cov+=.16*(ns(vec3(q.xz*2.3,2.))-.5)*2.;
    float run=S(1.35,4.0,t);
    float len=dripLen(a+3.*PI,17.,run*1.6,.22,1.05,5.)+.16*S(1.1,1.9,t);
    float HH=top-len-.02;
    float th=.058+.03*exp(-pow((q.y-HH-.07)/.09,2.))*run;
    float body=box(q,b+.0,.13)-th+.012*ns(q*2.6);
    float c=smax(body,(HH-q.y)*.45,.09); c=smax(c,(rad-cov)*.7,.13);
    float pr=mix(-.2,1.75,S(2.5,5.0,t))+.22*(ns(vec3(q.xz*1.5,5.))-.5);
    float pool=smax(abs(p.y-.12)-.035,(rad-pr)*.6,.09);
    if(pr>.6) c=smin(c,pool,.12);
    if(P[0]<.5){
      float yb=mix(6.,top,S(.0,.6,t)), yt=mix(6.5,top-.3,S(3.0,3.45,t));
      if(yt>yb){ vec3 s=q; s.x+=.035*sin(q.y*3.+t*7.)*S(.4,2.5,q.y); s.z+=.03*cos(q.y*2.6+t*6.)*S(.4,2.5,q.y);
        float w=.105+.014*sin(q.y*5.+t*14.)+.03*S(1.5,4.,q.y); 
        float st=max(length(s.xz)-w,max(q.y-yt,yb-q.y))*.8;
        float md=S(.55,.95,t)*S(3.5,2.9,t);
        st=smin(st,ell(q-vec3(.03*sin(t*9.),top+.06,.03*cos(t*9.)),vec3(.30,.13,.30)*md+.01),.22);
        c=smin(c,st,.2); } }
    r=U(r,vec2(c*.7,4.)); }
  if(P[5]>.5){ vec3 s=q; float z=s.z+.62*sin(s.x*5.2); 
    float dz=length(vec2(z*.29,(s.y-top-.035)))-.062; dz=max(dz,rad-1.12);
    r=U(r,vec2(dz*.55,14.)); }
  if(P[2]>.5) for(int i=0;i<7;i++){ float f=float(i); vec3 c=vec3((h1(f+2.)-.5)*1.45,top+.05,(h1(f+17.)-.5)*1.45); vec3 w=q-c; w.xz=rot(f*2.)*w.xz; w.xy=rot(f)*w.xy;
    r=U(r,vec2((ell(w,vec3(.23,.12,.17))+.045*sin(w.x*24.)*sin(w.z*21.+w.y*9.))*.6,10.)); }
  if(P[3]>.5){ vec3 s=q-vec3(0,top+.55,0); float d=scoop(s,.56); r=U(r,vec2(d,6.));
    float len=dripLen(atan(s.z,s.x)+3.*PI,9.,1.,.1,.6,8.); r=U(r,vec2(smax(d-.035,(.22-len-s.y)*.5,.06)*.8,4.)); }
  if(P[6]>.5){ r=berries(p,r,vec3(-.28,1.36,.18),.92,vec2(.35,.5)); r=berries(p,r,vec3(.42,1.24,-.2),.72,vec2(-.9,-1.1)); r=berries(p,r,vec3(1.32,.42,1.05),.8,vec2(1.1,-.9)); }
  if(P[7]>.5) for(int i=0;i<12;i++){ float f=float(i); vec3 w=q-vec3((h1(f+5.)-.5)*1.5,top+.04,(h1(f+27.)-.5)*1.5); w.xz=rot(f*2.3)*w.xz; w.xy=rot(f*1.3)*w.xy; r=U(r,vec2(box(w,vec3(.045+.03*h1(f)),.01),22.)); }
  return U(r,vec2(p.y,0.)); }
#endif

#if SCENE==3
// brownie dipping into a bowl of melted chocolate, seamless loop of 6 s
vec2 map(vec3 p){
  float t=mod(T,6.); float down=S(.3,2.0,t)*(1.-S(2.7,4.5,t));
  float y0=mix(2.42,1.12,down);
  vec3 b=p-vec3(0,1.02,0);
  float bowl=smax(smax(ell(b-vec3(0,.12,0),vec3(1.72,1.12,1.72)),b.y-.12,.06),-ell(b-vec3(0,.17,0),vec3(1.62,1.0,1.62)),.05);
  bowl=smin(bowl,cyl(p-vec3(0,.06,0),.72,.06,.03),.15);
  vec2 r=vec2(bowl*.8,1.);
  float rad=length(p.xz); float am=.03*S(1.1,1.7,t)*S(5.6,3.,t);
  float sf=1.0+am*sin(rad*11.-t*8.)*exp(-rad*1.1);
  float ch=max(p.y-sf,ell(b-vec3(0,.17,0),vec3(1.61,.99,1.61)));
  vec3 q=p-vec3(0,y0,0); q.xz=rot(.6+.12*sin(t*PI/3.))*q.xz; q.xy=rot(.16)*q.xy;
  float n=fbm(q*5.); float side=S(.34,.28,abs(q.y));
  float bd=box(q,vec3(.60,.46,.60),.08)+.05*(n-.45)*(.4+side)+.016*ns(q*17.)*side;
  float cr=abs(ns(vec3(q.xz*4.2,1.))-.5); bd+=.026*S(.05,.0,cr)*S(.32,.44,q.y);
  r=U(r,vec2(bd*.75,3.));
  // coat: exists once dipped, slides away again just before the loop closes (brownie is out of focus/faded by app)
  float line=mix(-.75,.16,S(1.0,2.0,t)); 
  line+=.05*sin(atan(q.z,q.x)*5.)+.05*(ns(q*4.)-.5);
  float coat=smax(box(q,vec3(.61,.47,.61),.12)-.045,(q.y-line)*.6,.08);
  // strand + drops
  float bot=y0-.55; float tt=t-3.2;
  float th=.13*S(4.7,3.2,t)*S(2.4,2.9,t)+.0001;
  if(bot>1.0&&th>.012){ float my=S(1.,bot,p.y); float w=th*(.45+1.1*pow(abs(my-.5)*2.,2.)); coat=smin(coat,max(length(p.xz-vec2(.05,.03))-w,max(p.y-bot-.1,.95-p.y))*.7,.16); }
  for(int i=0;i<3;i++){ float f=float(i); float dt=(t-4.55-f*.42)/.36; if(dt>0.&&dt<1.){ vec3 c=vec3(.05-f*.16,bot-.02-dt*dt*(bot-1.),.03+f*.12); vec3 w=p-c; w.y*=.7; coat=smin(coat,length(w)-.062,.1);} }
  for(int i=0;i<4;i++){ float f=float(i); float g=S(3.0+f*.2,4.3+f*.2,t); vec3 c=vec3(h1(f+3.)-.5,-.48,h1(f+8.)-.5); coat=smin(coat,cap(q,c,c-vec3(0,.10*g,0),.055*g),.1); }
  ch=smin(ch,coat,.13);
  r=U(r,vec2(ch*.72,4.));
  return U(r,vec2(p.y,0.)); }
#endif

#if SCENE==4
// P0 still  P1 syrup(1 choc,2 caramel)  P2 scoop  P3 strawberries  P4 cocoa waffle  P5 blueberries  P6 butter  P7 choc decorations P8 whip
float waffle(vec3 q,float a){ q.xz=rot(a)*q.xz; float rad=length(q.xz);
  float d=cyl(q,1.48,.20,.12);
  vec2 g=abs(mod(q.xz+.19,.38)-.19)-.125; float pk=length(max(g,0.))+min(max(g.x,g.y),0.)-.02;
  float ed=S(1.36,1.28,rad);
  float dep=.15*S(.03,-.035,pk)*ed; 
  float y=abs(q.y)-(.20-dep); d=max(cyl(q,1.48,.22,.12),y);
  return (d+.016*ns(q*14.))*.55; }
vec2 map(vec3 p){
  vec2 r=vec2(dish(p,2.3),1.); float t=P[0]>.5?20.:T;
  float app1=1.,app2=1.;
  float drop=P[0]>.5?0.:(1.-S(.0,.75,t)); float y2=.79+drop*2.6;
  vec3 w1=p-vec3(.05,.33,0), w2=p-vec3(-.04,y2,.03);
  float a2=.5+drop*1.2;
  r=U(r,vec2(waffle(w1,.15),5.)); r=U(r,vec2(waffle(w2,a2),5.));
  float top=y2+.20; vec3 q=p-vec3(-.04,top,.03); float rad=length(q.xz),a=atan(q.z,q.x);
  if(P[1]>.5){ float cov=mix(-.3,1.75,S(1.2,3.2,t))+.13*sin(a*5.+1.)*S(1.4,2.4,t)+.15*(ns(vec3(q.xz*2.2,4.))-.5);
    float run=S(2.2,4.4,t); float len=dripLen(a+3.*PI,19.,run*1.5,.05,.92,11.)*S(1.0,1.4,rad)+.03;
    vec2 gq=rot(a2)*q.xz; vec2 g=cos(gq*2.*PI/.38); float sag=.028*max(0.,g.x)*max(0.,g.y);
    vec3 bq=q-vec3(0,-.42,0); float body=cyl(bq,1.50,.45,.13)-.035+sag;
    float HH=-len; body-=.03*exp(-pow((q.y-HH-.07)/.09,2.))*run*S(1.3,1.45,rad);
    float c=smax(body,(HH-q.y)*.45,.08); c=smax(c,(rad-cov)*.7,.10);
    if(P[0]<.5){ float yb=mix(6.,0.,S(.75,1.25,t)), yt=mix(6.5,-.3,S(3.2,3.6,t));
      if(yt>yb){ vec3 s=q; float wa=.55*S(1.3,1.8,t)*S(3.3,2.9,t); s.xz-=wa*vec2(cos(t*4.5),sin(t*4.5))*S(5.5,0.,q.y);
        float w=.075+.01*sin(q.y*6.+t*15.); float st=max(length(s.xz)-w,max(q.y-yt,yb-q.y))*.75; c=smin(c,st,.16);} }
    r=U(r,vec2(c*.7,P[1]>1.5?14.:4.)); }
  if(P[2]>.5){ float k=P[0]>.5?1.:S(3.5,4.05,t); float sq=P[0]>.5?0.:.16*exp(-max(t-4.05,0.)*6.)*cos((t-4.05)*20.)*step(4.05,t);
    if(k>.001){ vec3 s=p-vec3(-.06,top+.47+(1.-k)*3.6,-.12); s.y/=1.-sq; s.xz/=1.+sq*.5; float d=scoop(s,.60); r=U(r,vec2(d*.85,6.));
      float g=P[0]>.5?1.:S(4.3,5.4,t); if(g>.01&&P[1]>.5){ float len=dripLen(atan(s.z,s.x)+3.*PI,9.,g*1.5,.08,.55,8.); r=U(r,vec2(smax(d-.04,(mix(.66,.26,g)-len-s.y)*.5,.06)*.75,P[1]>1.5?14.:4.)); } } }
  if(P[3]>.5){ for(int i=0;i<4;i++){ float f=float(i); float t0=4.5+f*.22; float k=P[0]>.5?1.:S(t0,t0+.45,t); if(k<.001)continue;
      vec3 c=i==0?vec3(.72,top+.28,.55):i==1?vec3(-.80,top+.27,.52):i==2?vec3(.02,top+.23,1.02):vec3(1.72,.40,1.02);
      float bn=P[0]>.5?0.:.22*abs(sin((t-t0-.45)*9.))*exp(-(t-t0-.45)*5.)*step(t0+.45,t);
      c.y+=(1.-k)*4.+bn; r=berries(p,r,c,i==2?.62:.78,vec2(.9-f*.35+(1.-k)*3.,.9*sin(f*2.2)+(1.-k)*2.)); } }
  if(P[5]>.5) for(int i=0;i<9;i++){ float f=float(i); float an=f*2.4,rr=.35+.95*h1(f+1.); vec3 c=vec3(cos(an)*rr,top+.13,sin(an)*rr+.1); if(i>6)c=vec3(-1.5+f*.12,.32,1.3-f*.05); vec3 b=p-c; 
      float d=length(b)-.155; d=smax(d,-(length(b-vec3(.02,.16,.05))-.055),.03); r=U(r,vec2(d,15.)); }
  if(P[6]>.5){ vec3 b=p-vec3(-.02,top+.11,.05); b.xz=rot(.5)*b.xz; r=U(r,vec2(box(b,vec3(.26,.10,.24),.05),21.)); }
  if(P[8]>.5){ r=U(r,vec2(whip(p-vec3(0,top-.03,0),.62),13.)); }
  if(P[7]>.5){ for(int i=0;i<2;i++){ float f=float(i); float t0=5.3+f*.2; float k=P[0]>.5?1.:S(t0,t0+.4,t); if(k<.001)continue; 
      vec3 b=p-vec3(-.28+f*.34,top+(P[2]>.5?.98:.36)+(1.-k)*3.,-.36-f*.1); b.xy=rot(-.30+f*.5)*b.xy; b.yz=rot(.25)*b.yz; r=U(r,vec2(box(b,vec3(.17,.42,.025),.012),20.)); }
    for(int i=0;i<5;i++){ float f=float(i); float t0=5.0+f*.12; float k=P[0]>.5?1.:S(t0,t0+.4,t); if(k<.001)continue; float an=2.2+f*1.1;
      vec3 b=p-vec3(cos(an)*1.05,top+.09+(1.-k)*4.,sin(an)*1.0+.1); r=U(r,vec2(length(b)-.09,i%2==0?20.:19.)); } }
  return U(r,vec2(p.y,0.)); }
#endif

#if SCENE==5
// P0 whip  P1 colour look(0 caramel latte,1 cold coffee,2 mocha)  P2 straw
float gl(vec3 p){ float r=.80+.07*(p.y-1.3); return cyl(p-vec3(0,1.40,0),r,1.40,.10)*.95; }
vec2 map(vec3 p){
  float rr=.73+.07*(p.y-1.3); vec3 q=p-vec3(0,1.27,0);
  float lq=smax(length(p.xz)-rr,abs(q.y)-1.12,.10)*.95; vec2 r=vec2(lq,11.);
  for(int i=0;i<4;i++){ float f=float(i); vec3 c=vec3(.36*cos(f*1.7+.6),2.36+.10*sin(f*2.),.36*sin(f*1.7+.6)); vec3 b=p-c; b.xz=rot(f*1.1)*b.xz; b.xy=rot(.5*sin(f*4.))*b.xy; if(P[0]<.5) r=U(r,vec2(box(b,vec3(.25),.07),12.)); }
  if(P[0]>.5){ vec3 w=p-vec3(0,2.38,0); float d=whip(w,.80); r=U(r,vec2(d,13.)); float len=dripLen(atan(w.z,w.x)+3.*PI,8.,1.,.1,.6,2.); 
    r=U(r,vec2(smax(d-.03,(.75-len-w.y)*.5,.05)*.8,P[1]<.5?14.:4.)); vec3 b=p-vec3(.0,3.66,.0); b.xy=rot(.5)*b.xy; r=U(r,vec2(bean(b/.62)*.5,9.)); }
  if(P[2]>.5) r=U(r,vec2(max(cap(p,vec3(-.15,.4,-.2),vec3(.62,4.1,-.5),.065),-p.y+2.3),20.));
  for(int i=0;i<3;i++){ float f=float(i); vec3 b=p-(i==0?vec3(-1.15,.1,.7):i==1?vec3(1.2,.1,.65):vec3(.95,.1,1.05)); b.xz=rot(f*1.9+.4)*b.xz; r=U(r,vec2(bean(b/.72)*.55,9.)); }
  return U(r,vec2(p.y,0.)); }
#endif

#if SCENE==6 || SCENE==7 || SCENE==8
vec2 map(vec3 p){ float a=T*2.*PI; 
  p.xy=rot(.5)*p.xy; p.yz=rot(a)*p.yz; p.xz=rot(.6+.5*sin(a))*p.xz;
#if SCENE==6
  return vec2(bean(p/2.9)*2.9*.8,9.);
#elif SCENE==7
  p.y+=.08; float l,sd; float d=berry(p/1.55,l,sd)*1.55; return U(vec2(d,7.+.4*sd),vec2(l*1.55,8.));
#else
  float d=box(p,vec3(.62,.34,.5),.05)+.06*(ns(p*2.6)-.5); d=smax(d,-(length(p-vec3(.7,.4,.5))-.42),.04); d=smax(d,-(length(p+vec3(.75,-.3,.45))-.36),.04); return vec2(d*.8,20.);
#endif
}
#endif

#if SCENE==9
// the cafe room; sun beams enter through three arched windows on the left wall
const vec3 SUN=normalize(vec3(-.80,.50,.16));
float win(vec3 p){ // >0 inside a window opening, evaluated on the left wall
  float z=p.z+1.0; float c=clamp(floor(z/2.5+.5),-1.,1.); z-=c*2.5; 
  float d=max(abs(z)-.86,abs(p.y-1.95)-1.1); d=min(d,length(vec2(z,p.y-3.05))-.86); 
  return -max(d,-min(min(abs(z)-.03,abs(p.y-2.1)-.025),abs(p.y-3.05)-.03)); }
float tableS(vec3 p,float s){ float d=cyl(p-vec3(0,.98,0),s,.035,.03); d=min(d,cyl(p-vec3(0,.5,0),.045,.48,.01)); return min(d,cyl(p-vec3(0,.03,0),s*.55,.025,.02)); }
float chair(vec3 p){ float d=cyl(p-vec3(0,.56,0),.27,.035,.03); vec3 q=p; q.xz=abs(q.xz); d=min(d,cap(q,vec3(.17,.54,.17),vec3(.24,0,.24),.018));
  float bk=max(abs(length(p.xz)-.27)-.022,abs(p.y-.95)-.10); bk=max(bk,-p.x+.02); d=min(d,bk); vec3 e=p; e.z=abs(e.z); return min(d,cap(e,vec3(.19,.56,.18),vec3(.20,.95,.18),.014)); }
vec2 map(vec3 p){
  vec2 r=vec2(p.y,17.); r=U(r,vec2(4.7-p.y,30.)); r=U(r,vec2(p.z+4.6,30.)); r=U(r,vec2(5.2-p.x,30.));
  float wl=max(abs(p.x+5.0)-.14,win(p)); r=U(r,vec2(wl*.8,30.));
  float wn=max(max(p.z+4.55,p.y-1.15),-p.x-4.9); r=U(r,vec2(wn,31.));
  // tables + chairs
  vec3 a=p-vec3(-2.5,0,-.6); r=U(r,vec2(tableS(a,.62),32.)); vec3 c=a-vec3(.95,0,.25); r=U(r,vec2(chair(c)*.8,33.)); c=a+vec3(.95,0,.1); c.x=-c.x; r=U(r,vec2(chair(c)*.8,33.));
  a=p-vec3(.55,0,-1.9); r=U(r,vec2(tableS(a,.62),32.)); c=a-vec3(.95,0,.0); r=U(r,vec2(chair(c)*.8,33.)); c=a+vec3(.95,0,-.1); c.x=-c.x; r=U(r,vec2(chair(c)*.8,33.));
  a=p-vec3(1.15,0,1.15); r=U(r,vec2(tableS(a,.66),32.)); c=a-vec3(1.0,0,-.15); r=U(r,vec2(chair(c)*.8,33.)); c=a+vec3(1.0,0,-.1); c.x=-c.x; r=U(r,vec2(chair(c)*.8,33.));
  // cups on tables
  a=p-vec3(-2.35,1.02,-.45); r=U(r,vec2(max(cyl(a-vec3(0,.09,0),.095,.09,.02),-cyl(a-vec3(0,.14,0),.08,.09,.02)),1.)); r=U(r,vec2(cyl(a-vec3(0,.012,0),.18,.012,.01),1.));
  a=p-vec3(1.05,1.02,1.25); r=U(r,vec2(max(cyl(a-vec3(0,.09,0),.095,.09,.02),-cyl(a-vec3(0,.14,0),.08,.09,.02)),1.)); r=U(r,vec2(cyl(a-vec3(0,.012,0),.18,.012,.01),1.));
  // vases
  a=p-vec3(.6,1.02,-1.95); r=U(r,vec2(ell(a-vec3(0,.12,0),vec3(.08,.13,.08)),19.)); r=U(r,vec2((length((a-vec3(0,.42,0)))-.17+.09*ns(a*15.))*.6,8.));
  // counter + machine + shelf
  a=p-vec3(3.7,0,-3.35); r=U(r,vec2(box(a-vec3(0,.62,0),vec3(1.5,.62,.42),.03),34.)); r=U(r,vec2(box(a-vec3(0,1.28,0),vec3(1.58,.045,.5),.02),32.));
  r=U(r,vec2(box(a-vec3(-.3,1.68,0),vec3(.55,.30,.28),.09),19.)); r=U(r,vec2(max(box(a-vec3(-.3,1.56,.3),vec3(.42,.14,.14),.02),-1.),35.));
  a=p-vec3(3.6,2.75,-4.42); r=U(r,vec2(box(a,vec3(1.35,.03,.17),.01),32.)); vec3 s=a-vec3(0,.12,0); s.x=mod(s.x+.15,.3)-.15; r=U(r,vec2(max(cyl(s,.09,.09,.02),abs(a.x)-1.2),abs(a.x)<.45?19.:1.));
  // plant
  a=p-vec3(-4.2,0,-3.8); r=U(r,vec2(cyl(a-vec3(0,.35,0),.33,.35,.05),1.)); for(int i=0;i<14;i++){ float f=float(i); float an=f*2.4; vec3 e=vec3(cos(an)*(.35+.2*h1(f)),1.35+.75*h1(f+3.),sin(an)*(.35+.2*h1(f))); float d=ell((a-e)*mat3(1,0,0,0,cos(an),-sin(an),0,sin(an),cos(an)),vec3(.17,.40,.05)); r=U(r,vec2(min(d,cap(a,vec3(0,.6,0),e,.018))*.7,8.)); }
  // pendant lamps
  for(int i=0;i<3;i++){ float f=float(i); vec3 e=i==0?vec3(-2.5,2.95,-.6):i==1?vec3(.55,3.05,-1.9):vec3(1.15,2.9,1.15); a=p-e;
    float sh=max(max(length(a)-.36,-(length(a)-.335)),-a.y); r=U(r,vec2(sh*.9,19.)); r=U(r,vec2(length(a-vec3(0,.07,0))-.11,40.)); r=U(r,vec2(cap(a,vec3(0,.36,0),vec3(0,3.,0),.012),35.)); }
  // framed bloom sign
  a=p-vec3(-1.0,2.75,-4.55); r=U(r,vec2(abs(length(a.xy)-.62)-.03+max(0.,abs(a.z)-.03),19.)); float an=atan(a.y,a.x); float pt=abs(length(a.xy)-.24-.16*cos(an*6.))-.018; r=U(r,vec2(max(pt*.6,abs(a.z)-.03),40.5));
  return r; }
#endif

vec3 nrm(vec3 p){ vec2 e=vec2(.0018,0); 
  return normalize(vec3(map(p+e.xyy).x-map(p-e.xyy).x,map(p+e.yxy).x-map(p-e.yxy).x,map(p+e.yyx).x-map(p-e.yyx).x)); }

vec3 env(vec3 d){
  vec3 c=mix(vec3(.30,.20,.14),vec3(.95,.86,.76),S(-.3,.9,d.y))*.62;
  vec3 a=normalize(vec3(-.62,.62,.48)); vec3 u=normalize(cross(a,vec3(0,1,0))),v=cross(u,a); float f=dot(d,a);
  if(f>0.){ vec2 q=vec2(dot(d,u),dot(d,v))/f; c+=vec3(1.,.93,.82)*4.2*S(.46,.38,abs(q.x))*S(.30,.24,abs(q.y)); }
  vec3 b=normalize(vec3(.85,.35,-.45)); u=normalize(cross(b,vec3(0,1,0))); v=cross(u,b); f=dot(d,b);
  if(f>0.){ vec2 q=vec2(dot(d,u),dot(d,v))/f; c+=vec3(1.,.80,.55)*1.7*S(.16,.10,abs(q.x))*S(.62,.5,abs(q.y)); }
  return c; }

// albedo, roughness(xyz=alb,w=rough), sp = specular strength, ss = softness
vec4 mat(vec2 h,vec3 p,inout vec3 n,out float sp,out float ss){
  float m=h.y; sp=.04; ss=0.; vec3 c=vec3(.5); float ro=.5;
  if(m<.5){ c=vec3(.6); sp=0.; }
  else if(m<1.5){ c=vec3(.80,.69,.55); ro=.12; sp=.05; ss=.15;
#if SCENE==1
    float a=atan(p.x,p.z); if(p.y>.3&&P[0]<.5&&p.z>.5){ vec2 q=vec2(a*.95,p.y-.84); float an=atan(q.y,q.x),rr=length(q); float pt=rr-.17-.075*cos(an*6.); float ln=S(.017,.009,abs(pt))+S(.05,.042,rr); c=mix(c,vec3(.36,.17,.07),clamp(ln,0.,1.)); }
#endif
  }
  else if(m<2.5){ // coffee surface
#if SCENE==1
    float s=P[0]>1.5?.72:1.; float RR=(P[0]>.5&&P[0]<1.5?1.03:.86)*s; vec2 q=p.xz/RR; float r=length(q);
    vec2 w=q*rot(r*2.6+T*.5*S(4.,2.,T)); float f=fbm(vec3(w*3.2,1.+T*.12)); float f2=fbm(vec3(w*7.+f*3.,3.));
    vec3 dk=vec3(.075,.026,.010),cr=vec3(.37,.150,.046); float cm=S(.36,.60,f*.6+f2*.5+.22*r)*S(.6,2.4,P[3]>.5?9.:T); cm=max(cm*.8,S(.88,.97,r));
    c=mix(dk,cr,cm); ro=.07; sp=.045;
    if(P[1]<.5){ float b=P[3]>.5?1.:S(3.1,4.5,T); if(b>.01){ c=mix(c,cr*.82,b*.8); vec2 z=q/max(b*.95,.05); float a=atan(z.y,z.x)+(1.-b)*1.4, rr=length(z); 
        float pt=.50+.24*cos(a*6.); float d=rr-pt; float bands=S(-.62,-.30,cos(d*24.)); float mk=S(.03,-.02,d)*bands*S(.05,.10,rr); 
        float pt2=.66+.17*cos(a*6.+PI); mk=max(mk,S(.055,.030,abs(rr-pt2))*S(.98,.9,rr)*.9); mk=max(mk,S(.075,.045,rr));
        c=mix(c,vec3(.93,.80,.62),mk*S(.05,.4,b)*.96); ro=.16; } }
    else if(P[1]>1.5){ c=vec3(.92,.80,.64); float cc=S(.42,.62,fbm(vec3(q*9.,2.))+.25*(1.-r)); c=mix(c,vec3(.22,.095,.04),cc*S(.9,.55,r)); c=mix(c,cr,S(.86,.97,r)); ro=.5; sp=.03; }
#endif
  }
  else if(m<3.5){ float n1=fbm(p*9.),n2=ns(p*34.); c=mix(vec3(.050,.018,.008),vec3(.125,.052,.022),n1); c*=.7+.6*n2; ro=.55; sp=.03;
#if SCENE==2
    if(P[4]>.5){ c=mix(vec3(.42,.19,.055),vec3(.62,.34,.12),n1)*(.8+.3*n2); }
#endif
    n=normalize(n+.28*(vec3(ns(p*30.),ns(p*30.+9.),ns(p*30.+17.))-.5)); }
  else if(m<4.5){ c=vec3(.062,.020,.0085); ro=.07; sp=.055; ss=.1; }
  else if(m<5.5){ float n1=fbm(p*5.); c=mix(vec3(.66,.315,.070),vec3(.46,.165,.028),S(.3,.65,n1)); c*=.85+.3*ns(p*26.); c=mix(c,vec3(.27,.085,.016),.6*S(.55,.95,abs(n.y))*S(.4,.6,ns(p*3.+4.))); ro=.45; sp=.03; ss=.2;
#if SCENE==4
    if(P[4]>.5) c*=vec3(.24,.17,.22);
#endif
    n=normalize(n+.22*(vec3(ns(p*34.),ns(p*34.+9.),ns(p*34.+17.))-.5)); }
  else if(m<6.5){ c=vec3(.95,.84,.64); c=mix(c,vec3(.16,.08,.03),S(.80,.84,ns(p*38.))*.8); ro=.45; ss=.55; n=normalize(n+.3*(vec3(ns(p*22.),ns(p*22.+9.),ns(p*22.+17.))-.5)); }
  else if(m<7.6){ float sd=(m-7.)/.4; c=mix(vec3(.62,.022,.020),vec3(.80,.55,.16),S(.6,.95,sd)); ro=.14; sp=.05; ss=.25; }
  else if(m<8.5){ c=mix(vec3(.10,.24,.045),vec3(.20,.36,.08),ns(p*8.)); ro=.45; ss=.2; }
  else if(m<9.5){ c=mix(vec3(.105,.040,.016),vec3(.19,.080,.032),fbm(p*6.)); ro=.26; sp=.045; }
  else if(m<10.5){ c=mix(vec3(.42,.21,.08),vec3(.70,.44,.20),ns(p*13.)); ro=.5; }
  else if(m<11.5){
#if SCENE==5
    float y=p.y+.5*(fbm(p*vec3(2.2,1.3,2.2))-.45)*1.6; 
    if(P[1]<.5){ c=mix(vec3(.86,.68,.47),vec3(.20,.075,.022),S(.7,1.75,y)); float a=atan(p.z,p.x); float cs=S(.10,.0,abs(fract(a*1.3+p.y*.55)-.5)-.10*ns(p*2.)); c=mix(c,vec3(.52,.21,.03),cs*.75*S(2.4,1.6,p.y)); }
    else if(P[1]<1.5){ c=mix(vec3(.50,.30,.165),vec3(.70,.49,.31),S(1.7,2.5,y)); }
    else { c=mix(vec3(.13,.05,.022),vec3(.62,.40,.24),S(.9,2.0,y)); }
#endif
    ro=.25; ss=.3; sp=.02; }
  else if(m<12.5){ c=vec3(.86,.76,.64); ro=.05; sp=.10; ss=.8; }
  else if(m<13.5){ c=vec3(.96,.90,.80); ro=.4; ss=.6; }
  else if(m<14.5){ c=vec3(.47,.135,.010); ro=.07; sp=.055; ss=.4; }
  else if(m<15.5){ c=mix(vec3(.035,.045,.13),vec3(.12,.14,.27),S(.35,.7,fbm(p*9.))); ro=.35; }
  else if(m<16.5){ c=vec3(.060,.040,.032); ro=.2; }
  else if(m<17.5){ float pl=floor(p.z*3.2); float gr=fbm(vec3(p.x*1.1+pl*3.,p.z*14.,pl)); c=mix(vec3(.24,.115,.05),vec3(.42,.225,.105),gr)*(.8+.35*h1(pl+floor(p.x*.45+h1(pl)*3.))); c*=.5+.5*S(.0,.05,abs(fract(p.z*3.2)-.5)*-1.+.5); ro=.28; sp=.05; }
  else if(m<18.5){ c=vec3(.13,.048,.016); ro=.06; sp=.06; ss=.3; }
  else if(m<19.5){ c=vec3(.80,.50,.20); ro=.22; sp=.85; }
  else if(m<20.5){ c=vec3(.065,.024,.011); ro=.22; sp=.05; }
  else if(m<21.5){ c=vec3(.95,.76,.30); ro=.2; ss=.5; }
  else if(m<22.5){ c=vec3(.95,.92,.88); ro=.15; ss=.6; }
  else if(m<30.5){ c=vec3(.72,.56,.40)*(.93+.1*ns(p*3.)); ro=.9; sp=.0; }
  else if(m<31.5){ float k=abs(fract(p.x*1.1)-.5); c=vec3(.17,.082,.045)*(.6+.4*S(.01,.03,k)); ro=.5; }
  else if(m<32.5){ c=vec3(.33,.16,.07)*(.7+.6*fbm(vec3(p.x*2.,p.y*9.,p.z*12.))); ro=.2; sp=.05; }
  else if(m<33.5){ c=vec3(.115,.055,.032); ro=.35; }
  else if(m<34.5){ float k=abs(fract(p.x*3.)-.5); c=vec3(.13,.062,.036)*(.5+.5*S(.02,.06,k)); ro=.4; }
  else { c=vec3(.03,.02,.016); ro=.3; }
  return vec4(c,ro); }

float march(vec3 ro,vec3 rd,float mx,int st,out vec2 h){ float t=.012; h=vec2(0.);
  for(int i=0;i<st;i++){ h=map(ro+rd*t); if(h.x<.0009*(1.+t*.25)) return t; t+=h.x*.92; if(t>mx) break; } return -1.; }
vec3 cosdir(vec3 n){ float a=rnd()*6.2831853,z=rnd()*2.-1.; float r=sqrt(max(0.,1.-z*z)); return normalize(n*1.001+vec3(r*cos(a),r*sin(a),z)); }

#if SCENE==9
float sunVis(vec3 p){ vec3 l=normalize(SUN+.012*cosdir(SUN)); float t=(-5.-p.x)/l.x; vec3 w=p+l*t; if(win(w)<0.||w.y<0.) return 0.; vec2 h; return march(p,l,t-.2,60,h)<0.?1.:0.; }
vec3 sky(vec3 d){ return mix(vec3(1.7,1.15,.68),vec3(1.0,.92,.86),S(-.1,.6,d.y))*1.7; }
vec3 lamps(vec3 p,vec3 n){ vec3 c=vec3(0); for(int i=0;i<3;i++){ vec3 e=i==0?vec3(-2.5,2.9,-.6):i==1?vec3(.55,3.0,-1.9):vec3(1.15,2.85,1.15); vec3 l=e-p; float d=length(l); l/=d; float cone=S(-.1,.5,l.y); c+=vec3(1.,.60,.27)*1.5*max(dot(n,l),0.)*cone/(1.+d*d); } return c; }
vec3 shade(vec3 p,vec3 rd,vec2 h){
  vec3 thr=vec3(1),col=vec3(0);
  for(int b=0;b<4;b++){ if(h.y>39.){ col+=thr*vec3(1.,.66,.32)*(b==0?3.2:1.6); return col; }
    vec3 n=nrm(p); float sp,ss; vec4 m=mat(h,p,n,sp,ss); vec3 e=p+n*.006;
    if(sp<.5){ col+=thr*m.rgb*(vec3(6.2,4.2,2.35)*max(dot(n,SUN),0.)*sunVis(e)+lamps(p,n)); }
    float fr=sp+(1.-sp)*pow(1.-max(dot(n,-rd),0.),5.)*(1.-m.w); 
    if(rnd()<fr){ rd=normalize(reflect(rd,n)+m.w*.6*cosdir(n)); if(sp>.5) thr*=m.rgb; } else { rd=cosdir(n); thr*=m.rgb; }
    vec2 h2; float t=march(e,rd,16.,70,h2); if(t<0.){ col+=thr*sky(rd)*(rd.x<0.?1.:.12); return col; } p=e+rd*t; h=h2; }
  return col+thr*vec3(.10,.07,.05); }
#else
vec3 shade(vec3 p,vec3 rd,vec2 h){
  vec3 n=nrm(p); float sp,ss; vec4 m=mat(h,p,n,sp,ss); vec3 e=p+n*.008; vec2 q;
  vec3 L=normalize(vec3(-.55,.78,.50)+.16*(vec3(rnd(),rnd(),rnd())-.5)*2.);
  float nl=dot(n,L); float df=max((nl+ss*.6)/(1.+ss*.6),0.);
  float sh=df>0.?(march(e,L,7.,46,q)<0.?1.:ss*.28):0.;
  vec3 col=m.rgb*vec3(2.35,2.12,1.80)*df*sh;
  vec3 d=cosdir(n); float t=march(e,d,5.,34,q); vec3 amb=env(d);
  if(t>0.){ vec3 nn=vec3(0,1,0); float a,b; vec3 pp=e+d*t; amb=mat(q,pp,nn,a,b).rgb*.55; if(q.y<.5) amb=vec3(.42,.33,.26); }
  col+=m.rgb*amb*1.05;
  col+=m.rgb*ss*vec3(.30,.20,.12);
  float fr=sp+(1.-sp)*pow(1.-max(dot(n,-rd),0.),5.)*(1.-m.w)*.8;
  if(sp>0.&&m.w<.56){ vec3 r=normalize(reflect(rd,n)+m.w*m.w*1.6*(vec3(rnd(),rnd(),rnd())-.5)*2.); if(dot(r,n)<0.) r=reflect(r,n);
    vec3 s=env(r); if(march(e,r,4.,30,q)>0.) s=vec3(.10,.07,.05); vec3 tint=sp>.5?m.rgb:vec3(1); col=sp>.5?col*.15+s*fr*tint:col+min(s,vec3(5.))*fr; }
  return col; }
#endif

void main(){
  seed=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233))+float(F)*7.13)*43758.5453)+.0001; rnd(); rnd();
  vec2 uv=(gl_FragCoord.xy+vec2(rnd(),rnd())-.5*R)/R.y-C;
  vec3 f=normalize(camT-camP),r=normalize(cross(f,vec3(0,1,0))),u=cross(r,f);
  vec3 rd=normalize(f*fov+uv.x*r+uv.y*u),ro=camP; vec2 h; float t;
#if SCENE==9
  t=march(ro,rd,24.,170,h); vec3 c=t<0.?sky(rd):shade(ro+rd*t,rd,h); if(t<0.) t=14.;
  // single random in-scatter sample = visible light beams
  float k=rnd()*t; vec3 q=ro+rd*k; c+=vec3(1.,.70,.40)*.115*t*sunVis(q);
  o=vec4(min(c,vec3(9.)),1.); return;
#else
  t=march(ro,rd,22.,150,h);
  if(t<0.){ o=vec4(0); }
  else { vec3 p=ro+rd*t;
#if SCENE==6||SCENE==7||SCENE==8
    o=vec4(min(shade(p,rd,h),vec3(6.)),1.);
#else
    if(h.y<.5){ vec3 L=normalize(vec3(-.55,.78,.50)+.42*(vec3(rnd(),rnd(),rnd())-.5)*2.); vec2 q; vec3 e=p+vec3(0,.01,0);
      float s=march(e,L,7.,44,q)>0.?1.:0., a=march(e,cosdir(vec3(0,1,0)),3.,30,q)>0.?1.:0.; 
      vec2 su=abs(uv+C); float fade=S(4.2,2.2,length(p.xz))*S(.5,.40,max(su.x,-uv.y-C.y)); o=vec4(vec3(.055,.022,.008),1.)*clamp(s*.42+a*.45,0.,1.)*fade; }
    else o=vec4(min(shade(p,rd,h),vec3(6.)),1.);
#endif
  }
#if SCENE==5
  { float g=.01; bool hit=false; for(int i=0;i<90;i++){ float d=gl(ro+rd*g); if(d<.001){hit=true;break;} g+=d; if(g>20.)break; }
    if(hit&&(t<0.||g<t)){ vec3 p=ro+rd*g; vec2 e=vec2(.002,0); vec3 n=normalize(vec3(gl(p+e.xyy)-gl(p-e.xyy),gl(p+e.yxy)-gl(p-e.yxy),gl(p+e.yyx)-gl(p-e.yyx)));
      float fr=.05+.95*pow(1.-max(dot(n,-rd),0.),4.); vec3 s=min(env(reflect(rd,n)),vec3(5.))*fr; float a=clamp(fr*.75+.05,0.,1.); if(p.y<.14) a=max(a,.35);
      o=vec4(o.rgb*(1.-a*.35)+s*.9,max(o.a,a)); } }
#endif
#endif
}
