// Stitch rasteriser + shader. Every stitch is a raised twisted strand drawn into
// height / colour / fibre-direction buffers (z-buffer by height), then lit.
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <omp.h>

#define NP 9   // per pixel: h, r,g,b, tx,ty, emis, gloss, layer
#define NS 16  // per stitch: x0,y0,x1,y1,w,z,r,g,b,emis,gloss,type,seed,u0,tw,pad
#define PI 3.14159265f

static inline float clamp01(float x){return x<0?0:(x>1?1:x);}
static inline float sstep(float a,float b,float x){float t=clamp01((x-a)/(b-a));return t*t*(3-2*t);}
static inline float hash1(uint32_t n){ n=(n<<13)^n; n=n*(n*n*15731u+789221u)+1376312589u; return (float)(n&0x7fffffff)/2147483648.0f; }
static inline float hash2(int i,int j){ return hash1((uint32_t)(i*73856093)^(uint32_t)(j*19349663)); }
static inline float vnoise1(float x,int seed){ float fl=floorf(x); int i=(int)fl; float f=x-fl; f=f*f*(3-2*f); return hash2(i,seed)*(1-f)+hash2(i+1,seed)*f; }
static inline float vnoise2(float x,float y,int seed){
  float fx=floorf(x),fy=floorf(y); int i=(int)fx,j=(int)fy; float u=x-fx,v=y-fy; u=u*u*(3-2*u); v=v*v*(3-2*v);
  float a=hash2(i+seed*131,j),b=hash2(i+1+seed*131,j),c=hash2(i+seed*131,j+1),d=hash2(i+1+seed*131,j+1);
  return (a*(1-u)+b*u)*(1-v)+(c*(1-u)+d*u)*v; }

// ---------------------------------------------------------------- cloth
// Plain-weave linen: warp and weft threads of uneven thickness (slubs), slightly wandering,
// dark gaps between them, each thread its own tone.
void cloth(float*buf,int W,int H,float vx,float vy,float s,const float*cc){
  const float P=6.3f;
  #pragma omp parallel for schedule(static)
  for(int py=0;py<H;py++){
    for(int px=0;px<W;px++){
      float x=vx+(px+0.5f)/s, y=vy+(py+0.5f)/s;
      float xx=x+1.6f*sinf(y*0.011f+0.7f*sinf(x*0.0031f))+2.2f*(vnoise2(x*0.011f,y*0.045f,7)-0.5f);
      float yy=y+1.6f*sinf(x*0.009f+0.9f*sinf(y*0.0027f))+2.2f*(vnoise2(x*0.045f,y*0.011f,9)-0.5f);
      float fx=xx/P, fy=yy/P; float flx=floorf(fx),fly=floorf(fy); int i=(int)flx,j=(int)fly;
      float ax=fx-flx-0.5f, ay=fy-fly-0.5f;
      float sw=((i+j)&1)?-1.f:1.f;
      float si=hash2(i,11), sj=hash2(j,23);
      float wi=0.70f+0.20f*si+(si>0.86f?0.20f:0)+0.40f*(vnoise1(y*0.021f,i*7+3)-0.5f);
      float wj=0.70f+0.20f*sj+(sj>0.86f?0.20f:0)+0.40f*(vnoise1(x*0.021f,j*7+5)-0.5f);
      float cw=1-(ax/(0.5f*wi))*(ax/(0.5f*wi)); cw=cw>0?sqrtf(cw):0;
      float cf=1-(ay/(0.5f*wj))*(ay/(0.5f*wj)); cf=cf>0?sqrtf(cf):0;
      float ow=0.5f+0.5f*sw*cosf(2*PI*ay), of=0.5f-0.5f*sw*cosf(2*PI*ax);
      float hw=cw*(0.38f+0.62f*ow)*(0.75f+0.5f*hash2(i,91)), hf=cf*(0.38f+0.62f*of)*(0.75f+0.5f*hash2(j,93));
      float *p=buf+((size_t)py*W+px)*NP;
      float h,tx,ty,var,fib;
      if(hw>hf){ h=hw; tx=0.22f; ty=1; var=hash2(i,31)+0.6f*(vnoise1(y*0.03f,i*5+1)-0.5f);
        fib=0.6f*vnoise2(xx*2.2f,yy*0.30f+xx*0.8f,3)+0.4f*vnoise2(xx*5.1f,yy*0.6f,13); }
      else { h=hf; tx=1; ty=0.22f; var=hash2(j,37)+0.6f*(vnoise1(x*0.03f,j*5+2)-0.5f);
        fib=0.6f*vnoise2(xx*0.30f+yy*0.8f,yy*2.2f,4)+0.4f*vnoise2(xx*0.6f,yy*5.1f,14); }
      float n=sqrtf(tx*tx+ty*ty); tx/=n; ty/=n;
      float k=(0.55f+0.80f*var)*(0.62f+0.76f*fib);
      float fleck=vnoise2(x*0.19f,y*0.19f,17); fleck=fleck>0.84f?(fleck-0.84f)*5.0f:0;   // pale slubs
      k*=1+fleck;
      float big=0.82f+0.36f*vnoise2(x*0.004f,y*0.004f,21);                                  // uneven dye
      float dark=0.06f+0.94f*sstep(0.05f,0.60f,h);
      p[0]=0.95f*h+0.06f*fib; p[1]=cc[0]*k*dark*big; p[2]=cc[1]*k*dark*big; p[3]=cc[2]*k*dark*big;
      p[4]=tx; p[5]=ty; p[6]=0; p[7]=0.16f; p[8]=0;
    }
  }
}

// ---------------------------------------------------------------- stitches
static void dent(const float*S,float*buf,int W,int H,int ya,int yb,float vx,float vy,float s){
  if((int)S[11]!=0) return;
  float w=S[4], R=0.75f*w;
  for(int e=0;e<2;e++){
    float cx=S[e*2], cy=S[e*2+1];
    int x0=(int)floorf((cx-R-vx)*s), x1=(int)ceilf((cx+R-vx)*s), y0=(int)floorf((cy-R-vy)*s), y1=(int)ceilf((cy+R-vy)*s);
    if(x0<0)x0=0; if(x1>W)x1=W; if(y0<ya)y0=ya; if(y1>yb)y1=yb;
    for(int py=y0;py<y1;py++) for(int px=x0;px<x1;px++){
      float dx=vx+(px+0.5f)/s-cx, dy=vy+(py+0.5f)/s-cy; float d2=(dx*dx+dy*dy)/(0.22f*w*w);
      if(d2>4) continue;
      float g=expf(-d2); float *p=buf+((size_t)py*W+px)*NP;
      float lim=0.95f-0.9f*g; if(p[8]==0&&p[0]>lim){ p[0]=lim; float k=1-0.5f*g; p[1]*=k;p[2]*=k;p[3]*=k; }
    }
  }
}

static void draw(const float*S,float*buf,int W,int H,int ya,int yb,float vx,float vy,float s){
  int type=(int)S[11];
  float w=S[4], hw=0.5f*w, z=S[5];
  float X0=S[0],Y0=S[1],X1=S[2],Y1=S[3];
  float cr=powf(S[6],2.2f), cg=powf(S[7],2.2f), cb=powf(S[8],2.2f);
  float emis=S[9], gloss=S[10], seed=S[12], u0=S[13], tw=S[14], lay=S[15];
  int iseed=(int)(seed*60000);
  if(type==2){ // french knot
    float R=hw*1.12f;
    int x0=(int)floorf((X0-R-vx)*s), x1=(int)ceilf((X0+R-vx)*s), y0=(int)floorf((Y0-R-vy)*s), y1=(int)ceilf((Y0+R-vy)*s);
    if(x0<0)x0=0; if(x1>W)x1=W; if(y0<ya)y0=ya; if(y1>yb)y1=yb;
    float ea=seed*6.283f, ce=cosf(ea), se=sinf(ea), el=1.0f/(0.86f+0.14f*hash1(iseed));
    float turns=1.9f+0.8f*hash1(iseed+5);
    for(int py=y0;py<y1;py++) for(int px=x0;px<x1;px++){
      float qx=vx+(px+0.5f)/s-X0, qy=vy+(py+0.5f)/s-Y0;
      float ex=qx*ce+qy*se, ey=(-qx*se+qy*ce)*el;
      float d=sqrtf(ex*ex+ey*ey); if(d>=hw*1.1f) continue;
      float ang=atan2f(ey,ex); float lob=1+0.07f*sinf(3*ang+seed*20)+0.045f*sinf(5*ang+seed*50); float rn=d/(hw*lob); if(rn>=1) continue;
      float rr=rn*turns+ang/(2*PI)+seed*5;
      float bump=sqrtf(fabsf(sinf(PI*rr)));
      float edge=1-0.05f*(1-bump); if(rn>=edge) continue;
      float dome=powf(1-(rn/edge)*(rn/edge),0.45f);
      float fib=vnoise2(rr*5.0f,ang*2.2f+rn*3,iseed);
      float ply=fabsf(sinf(PI*(ang*hw*rn/(0.55f*w*0.6f)+rr*3.0f))); ply=sqrtf(ply);
      float h=z+hw*1.05f*dome*(0.60f+0.30f*bump+0.10f*ply)-0.25f*hw*expf(-rn*rn*40);
      float *p=buf+((size_t)py*W+px)*NP; if(lay<p[8]||(lay==p[8]&&h<=p[0])) continue;
      float k=(0.66f+0.26f*bump+0.08f*ply)*(0.84f+0.32f*fib);
      float tx=-ey/(d+1e-4f), ty=ex/(d+1e-4f); // tangential in ellipse frame
      float gx=tx*ce-ty*se, gy=tx*se+ty*ce;
      p[0]=h; p[1]=cr*k; p[2]=cg*k; p[3]=cb*k; p[4]=gx; p[5]=gy; p[6]=emis; p[7]=gloss; p[8]=lay;
    }
    return;
  }
  float dx=X1-X0, dy=Y1-Y0; float L=sqrtf(dx*dx+dy*dy); if(L<1e-4f){dx=1;dy=0;L=1e-4f;}
  float ux=dx/L, uy=dy/L;
  float ext=hw*1.1f+1.0f/s;
  int x0=(int)floorf((fminf(X0,X1)-ext-vx)*s), x1=(int)ceilf((fmaxf(X0,X1)+ext-vx)*s);
  int y0=(int)floorf((fminf(Y0,Y1)-ext-vy)*s), y1=(int)ceilf((fmaxf(Y0,Y1)+ext-vy)*s);
  if(x0<0)x0=0; if(x1>W)x1=W; if(y0<ya)y0=ya; if(y1>yb)y1=yb;
  float pitch=1.0f*w;
  float beta=0.32f*tw, cb_=cosf(beta), sb_=sinf(beta);
  float tgx=ux*cb_-uy*sb_, tgy=ux*sb_+uy*cb_;
  for(int py=y0;py<y1;py++) for(int px=x0;px<x1;px++){
    float qx=vx+(px+0.5f)/s-X0, qy=vy+(py+0.5f)/s-Y0;
    float u=qx*ux+qy*uy, v=-qx*uy+qy*ux;
    float te=1, hwe=hw, d=fabsf(v);
    if(type==0){
      if(u<-0.3f*hw||u>L+0.3f*hw) continue;
      float e=fminf(u,L-u);
      te=sstep(-0.3f*hw,1.35f*w,e);
      hwe=hw*(0.70f+0.30f*sqrtf(te));
      if(e<0.7f*hw){ float q=(0.7f*hw-e)/hw; hwe*=sqrtf(fmaxf(0.f,1-q*q)); }   // rounded end, not a cut one
    } else if(type==1){
      float uc=u<0?0:(u>L?L:u); float ddx=qx-uc*ux, ddy=qy-uc*uy; d=sqrtf(ddx*ddx+ddy*ddy);
    } else { // needle: eye end at 0, point at L
      if(u<0||u>L) continue; float f=u/L;
      float pr= f<0.03f? sqrtf(f/0.03f) : (f<0.55f?1.0f:powf((1-f)/0.45f,0.8f));
      hwe=hw*pr; if(d>=hwe) continue;
      float c=sqrtf(1-(d/hwe)*(d/hwe));
      float h=z+hwe*1.0f*c; float k=1;
      if(f>0.05f&&f<0.17f&&d<0.34f*hw){ float ef=fminf(f-0.05f,0.17f-f)/0.02f; if(ef>1)ef=1; float q=1-d/(0.34f*hw); q=q>0.4f?1:q/0.4f; k=1-0.93f*ef*q; h-=0.5f*hw*ef*q; }
      float *p=buf+((size_t)py*W+px)*NP; if(lay<p[8]||(lay==p[8]&&h<=p[0])) continue;
      p[0]=h; p[1]=cr*k; p[2]=cg*k; p[3]=cb*k; p[4]=ux; p[5]=uy; p[6]=emis; p[7]=gloss; p[8]=lay;
      continue;
    }
    int metal=(gloss>1.95f&&gloss<2.5f);
    float *p=buf+((size_t)py*W+px)*NP;
    if(metal){   // metallic thread: a hard 2-ply rope
      float rho=(u+u0)/pitch+seed*7.31f;
      float edge=1-0.06f*(0.5f+0.5f*cosf(2*PI*rho+(v>0?0:PI)));
      float hh=hwe*edge; if(d>=hh) continue;
      float c=sqrtf(1-(d/hh)*(d/hh));
      float rr=rho+0.5f*tw*(v/hw);
      float bump=sqrtf(fabsf(sinf(PI*rr)));
      float h=z+hw*0.92f*c*(0.57f+0.36f*bump);
      if(lay<p[8]||(lay==p[8]&&h<=p[0])) continue;
      float k=(0.58f+0.42f*bump);
      p[0]=h; p[1]=cr*k; p[2]=cg*k; p[3]=cb*k; p[4]=tgx; p[5]=tgy; p[6]=emis; p[7]=gloss; p[8]=lay;
      continue;
    }
    // silky stranded floss: a soft, slightly flattened bundle of fine strands with a lazy twist
    float us=(u+u0)/w;
    float wv=1+0.16f*(vnoise1(us*0.45f+seed*31,iseed&1023)-0.5f);
    float f01=u/L; f01=f01<0?0:(f01>1?1:f01);
    float hh=hwe*wv*(type==0?(0.86f+0.14f*sinf(PI*f01)):1.0f); if(d>=hh) continue;
    float vn_=v/hh;
    float c=sqrtf(1-vn_*vn_); float cs=powf(c,0.72f);
    float sidx=vn_*2.6f+tw*us*0.085f+seed*3+0.35f*(vnoise1(us*0.6f,iseed+7)-0.5f);
    float groove=powf(fabsf(cosf(PI*sidx)),0.6f);              // 1 on a strand, 0 between strands
    float fa=vn_*5.5f-tw*us*0.20f, fb=us*0.11f;
    float fib=0.45f*vnoise2(fa,fb,iseed)+0.33f*vnoise2(fa*2.9f,fb*1.6f,iseed+1)+0.22f*vnoise2(fa*7.7f,fb*3.3f,iseed+2);
    float zc=z;
    if(type==0){ float dive=fminf(z-0.25f,1.25f*hw); if(dive<0)dive=0; zc=z-dive*(1-te)*(1-te); }
    float body=(type==0)?(0.22f+0.78f*te):1.0f;
    float h=zc+hw*0.86f*cs*body*(0.86f+0.14f*groove)+0.07f*hw*(fib-0.5f);
    if(type==0) h+=0.16f*w*sinf(PI*f01);
    if(lay<p[8]||(lay==p[8]&&h<=p[0])) continue;
    float k=(0.80f+0.20f*groove)*(0.74f+0.52f*fib)*(0.90f+0.10f*te);
    // fibres wander a little, so the sheen breaks into fine streaks
    float ja=0.10f*tw+0.22f*(fib-0.5f); float cj=cosf(ja), sj=sinf(ja);
    p[0]=h; p[1]=cr*k; p[2]=cg*k; p[3]=cb*k; p[4]=ux*cj-uy*sj; p[5]=ux*sj+uy*cj; p[6]=emis; p[7]=gloss; p[8]=lay;
  }
}

void raster(float*buf,int W,int H,float vx,float vy,float s,const float*st,int n){
  if(n<=0) return;
  int NB=96; int bh=(H+NB-1)/NB;
  int *cnt=calloc(NB+1,sizeof(int)); int *ba=malloc(n*sizeof(int)), *bb=malloc(n*sizeof(int));
  for(int i=0;i<n;i++){
    const float*S=st+(size_t)i*NS; float ext=S[4]*0.8f+1.0f/s;
    float xa=(fminf(S[0],S[2])-ext-vx)*s, xb=(fmaxf(S[0],S[2])+ext-vx)*s;
    float ya=(fminf(S[1],S[3])-ext-vy)*s, yb=(fmaxf(S[1],S[3])+ext-vy)*s;
    if((int)S[11]==2){ xa=(S[0]-ext-vx)*s; xb=(S[0]+ext-vx)*s; ya=(S[1]-ext-vy)*s; yb=(S[1]+ext-vy)*s; }
    if(xb<0||xa>W||yb<0||ya>H||!(S[4]>0)){ ba[i]=1; bb[i]=0; continue; }
    int a=(int)floorf(ya)/bh, b=(int)ceilf(yb)/bh; if(ya<0)a=0; if(b>=NB)b=NB-1; if(a>=NB)a=NB-1;
    ba[i]=a; bb[i]=b; for(int k=a;k<=b;k++) cnt[k+1]++;
  }
  for(int k=0;k<NB;k++) cnt[k+1]+=cnt[k];
  int *lst=malloc((cnt[NB]+1)*sizeof(int)); int *pos=malloc(NB*sizeof(int)); memcpy(pos,cnt,NB*sizeof(int));
  for(int i=0;i<n;i++) for(int k=ba[i];k<=bb[i];k++) lst[pos[k]++]=i;
  #pragma omp parallel for schedule(dynamic,1)
  for(int b=0;b<NB;b++){
    int ya=b*bh, yb=ya+bh; if(yb>H)yb=H;
    for(int q=cnt[b];q<cnt[b+1];q++) dent(st+(size_t)lst[q]*NS,buf,W,H,ya,yb,vx,vy,s);
    for(int q=cnt[b];q<cnt[b+1];q++) draw(st+(size_t)lst[q]*NS,buf,W,H,ya,yb,vx,vy,s);
  }
  free(cnt);free(ba);free(bb);free(lst);free(pos);
}

// ---------------------------------------------------------------- shading
static void boxblur(const float*src,float*dst,float*tmp,int W,int H,int r){
  float inv=1.0f/(2*r+1);
  #pragma omp parallel for schedule(static)
  for(int y=0;y<H;y++){ const float*a=src+(size_t)y*W; float*o=tmp+(size_t)y*W; float acc=0;
    for(int x=-r;x<=r;x++){int xx=x<0?0:(x>=W?W-1:x); acc+=a[xx];}
    for(int x=0;x<W;x++){ o[x]=acc*inv; int xa=x-r, xb=x+r+1; if(xa<0)xa=0; if(xb>=W)xb=W-1; acc+=a[xb]-a[xa]; } }
  #pragma omp parallel for schedule(static)
  for(int x=0;x<W;x++){ float acc=0;
    for(int y=-r;y<=r;y++){int yy=y<0?0:(y>=H?H-1:y); acc+=tmp[(size_t)yy*W+x];}
    for(int y=0;y<H;y++){ dst[(size_t)y*W+x]=acc*inv; int ya=y-r, yb=y+r+1; if(ya<0)ya=0; if(yb>=H)yb=H-1; acc+=tmp[(size_t)yb*W+x]-tmp[(size_t)ya*W+x]; } }
}

// ------------------------------------------------ the sheen of silk
// A strand of floss is not a smooth surface. It is a bundle of fine
// fibres, and each fibre mirrors the light into a cone around its
// own direction. So the highlight is not a dot on a bump: it is a
// bright band lying ACROSS the fibres, and it slides along the
// stitch when the stitch turns to the light (Kajiya-Kay).
//   t = direction of the fibre, bent over the strand's roundness
//   h = half-way between the light and the eye
static inline float sheen(float tx, float ty, float tz,
                          float hx, float hy, float hz,
                          float facing, float sharpness)
{
  float along = tx * hx + ty * hy + tz * hz;   // 0 in mid-band
  float across = sqrtf(fmaxf(0.f, 1 - along * along));
  float band = powf(across, sharpness);        // narrow and bright
  // nothing shines on the side turned away from the light
  return band * sstep(-0.1f, 0.35f, facing);
}

// P: 0-2 light dir (to light), 3-5 light rgb, 6-8 ambient rgb, 9 specK, 10 shin, 11 shadowK, 12 aoK, 13 emK, 14-16 fill rgb
// low-res emission (linear rgb) from the stitch buffer
void emfield(const float*buf,int W,int H,int ds,float*out){
  int w=W/ds,h=H/ds; float inv=1.0f/(ds*ds);
  #pragma omp parallel for schedule(static)
  for(int y=0;y<h;y++) for(int x=0;x<w;x++){ float a0=0,a1=0,a2=0;
    for(int j=0;j<ds;j++){ const float*p=buf+((size_t)(y*ds+j)*W+x*ds)*NP; for(int i=0;i<ds;i++,p+=NP){ float e=p[6]; if(e>0){a0+=p[1]*e;a1+=p[2]*e;a2+=p[3]*e;} } }
    float*o=out+((size_t)y*w+x)*3; o[0]=a0*inv;o[1]=a1*inv;o[2]=a2*inv; }
}
// LF: lw x lh x 3 local light arriving from windows / fairy lights (already blurred), LFds = buffer px per texel
void shade(const float*buf,float*out,float*em,int W,int H,float s,const float*P,const float*LF,int lw,int lh,int LFds){
  size_t N=(size_t)W*H;
  float *Hh=malloc(N*sizeof(float)), *Hb=malloc(N*sizeof(float)), *tmp=malloc(N*sizeof(float)), *Hc=malloc(N*sizeof(float));
  #pragma omp parallel for schedule(static)
  for(size_t i=0;i<N;i++) Hh[i]=buf[i*NP];
  int r=(int)(1.3f*s+0.5f); if(r<1)r=1;
  boxblur(Hh,Hb,tmp,W,H,r); boxblur(Hb,Hc,tmp,W,H,r);            // small-scale occlusion
  int r2=(int)(4.5f*s+0.5f); float *Hw=malloc(N*sizeof(float)); boxblur(Hc,Hw,tmp,W,H,r2); // wide occlusion
  float lx=P[0],ly=P[1],lz=P[2]; float ln=sqrtf(lx*lx+ly*ly); float l2x=lx/ln, l2y=ly/ln, tanE=lz/ln;
  float hx=lx,hy=ly,hz=lz+1; float hn=sqrtf(hx*hx+hy*hy+hz*hz); hx/=hn;hy/=hn;hz/=hn;
  float Dmax=13.0f; int K=(int)(Dmax*s/1.6f); if(K<8)K=8; if(K>64)K=64;
  #pragma omp parallel for schedule(dynamic,16)
  for(int y=0;y<H;y++){
    for(int x=0;x<W;x++){
      size_t i=(size_t)y*W+x; const float*p=buf+i*NP; float h0=Hh[i];
      int xm=x>0?x-1:x, xp=x<W-1?x+1:x, ym=y>0?y-1:y, yp=y<H-1?y+1:y;
      float gx=(Hh[(size_t)y*W+xp]-Hh[(size_t)y*W+xm])*0.5f*s, gy=(Hh[(size_t)yp*W+x]-Hh[(size_t)ym*W+x])*0.5f*s;
      float nx=-gx*1.5f, ny=-gy*1.5f, nz=1.0f; float nn=sqrtf(nx*nx+ny*ny+nz*nz); nx/=nn; ny/=nn; nz/=nn;
      // cast shadow
      float sh=0;
      for(int k=1;k<=K;k++){ float d=Dmax*k/K; int sx=(int)(x+l2x*d*s+0.5f), sy=(int)(y+l2y*d*s+0.5f);
        if(sx<0||sx>=W||sy<0||sy>=H) break;
        float o=(Hh[(size_t)sy*W+sx]-(h0+d*tanE))/(0.35f+0.10f*d); if(o>sh) sh=o; }
      float shadow=1-P[11]*clamp01(sh);
      float ao=1-P[12]*(0.40f*(Hc[i]-h0)+0.24f*(Hw[i]-h0)); if(ao<0.26f)ao=0.26f; if(ao>1.12f)ao=1.12f;
      float ndl=nx*lx+ny*ly+nz*lz; float dif=(ndl+0.22f)/1.22f; if(dif<0)dif=0;
      float tx=p[4],ty=p[5]; float tdn=tx*nx+ty*ny; float t3x=tx-nx*tdn,t3y=ty-ny*tdn,t3z=-nz*tdn;
      float tn=sqrtf(t3x*t3x+t3y*t3y+t3z*t3z)+1e-5f; t3x/=tn;t3y/=tn;t3z/=tn;
      float tdh=t3x*hx+t3y*hy+t3z*hz; float sinth=sqrtf(fmaxf(0,1-tdh*tdh));
      float gloss=p[7];
      float spec=sheen(t3x,t3y,t3z,hx,hy,hz,ndl,P[10]);
      float fill=0.5f+0.5f*(-nx*lx*0.6f-ny*ly*0.6f+nz*0.5f);
      // local warm light: sample the field, light comes from where it is brighter
      float fxl=(x+0.5f)/LFds-0.5f, fyl=(y+0.5f)/LFds-0.5f; int ix=(int)floorf(fxl), iy=(int)floorf(fyl); float ux_=fxl-ix, uy_=fyl-iy;
      int ix0=ix<0?0:(ix>=lw?lw-1:ix), ix1=ix+1<0?0:(ix+1>=lw?lw-1:ix+1), iy0=iy<0?0:(iy>=lh?lh-1:iy), iy1=iy+1<0?0:(iy+1>=lh?lh-1:iy+1);
      const float*q00=LF+((size_t)iy0*lw+ix0)*3,*q10=LF+((size_t)iy0*lw+ix1)*3,*q01=LF+((size_t)iy1*lw+ix0)*3,*q11=LF+((size_t)iy1*lw+ix1)*3;
      float L3[3]; for(int c=0;c<3;c++) L3[c]=(q00[c]*(1-ux_)+q10[c]*ux_)*(1-uy_)+(q01[c]*(1-ux_)+q11[c]*ux_)*uy_;
      float l00=q00[0]+q00[1]+q00[2], l10=q10[0]+q10[1]+q10[2], l01=q01[0]+q01[1]+q01[2], l11=q11[0]+q11[1]+q11[2];
      float lgx=((l10-l00)*(1-uy_)+(l11-l01)*uy_), lgy=((l01-l00)*(1-ux_)+(l11-l10)*ux_);
      float lsum=L3[0]+L3[1]+L3[2]+1e-6f; float gm=sqrtf(lgx*lgx+lgy*lgy)/lsum*7.0f; if(gm>1)gm=1;
      float gn=sqrtf(lgx*lgx+lgy*lgy)+1e-9f; float ldx=lgx/gn*gm*0.85f, ldy=lgy/gn*gm*0.85f, ldz=sqrtf(1-ldx*ldx-ldy*ldy);
      float nl2=nx*ldx+ny*ldy+nz*ldz; float wrap2=(nl2+0.30f)/1.30f; if(wrap2<0)wrap2=0;
      float h2x=ldx,h2y=ldy,h2z=ldz+1; float h2n=sqrtf(h2x*h2x+h2y*h2y+h2z*h2z); float tdh2=(t3x*h2x+t3y*h2y+t3z*h2z)/h2n;
      float spec2=powf(sqrtf(fmaxf(0,1-tdh2*tdh2)),P[10])*wrap2;
      float aol=0.35f+0.65f*ao; if(aol>1)aol=1;
      float *o=out+i*3, *e=em+i*3;
      for(int c=0;c<3;c++){
        float a=p[1+c];
        float col=a*(P[6+c]*ao+P[14+c]*fill*ao+P[3+c]*dif*shadow);
        col+=L3[c]*P[17]*aol*(a*wrap2+(0.25f*a+0.10f)*spec2*gloss*0.6f);
        if(gloss>2.5f){ col=a*(P[6+c]*ao*0.6f+P[3+c]*dif*shadow*0.5f)+ (a*2.2f*powf(sinth,14)+0.9f*powf(sinth,160))*P[3+c]*shadow; }
        else if(gloss>1.95f){ col=a*(P[6+c]*ao*0.8f+P[3+c]*dif*shadow*0.75f)+a*(1.6f*powf(sinth,10)+2.2f*powf(sinth,90))*P[3+c]*shadow*sstep(-0.1f,0.35f,ndl); }
        else col+=(0.72f*a+0.28f*(0.12f+0.88f*a))*P[3+c]*spec*P[9]*gloss*shadow*ao;
        float ee=a*p[6]*P[13];
        o[c]=col+ee; e[c]=ee;
      }
    }
  }
  free(Hh);free(Hb);free(tmp);free(Hc);free(Hw);
}

void down(const float*src,int W,int H,int ch,int ss,float*dst){
  int w=W/ss,h=H/ss; float inv=1.0f/(ss*ss);
  #pragma omp parallel for schedule(static)
  for(int y=0;y<h;y++) for(int x=0;x<w;x++) for(int c=0;c<ch;c++){ float a=0;
    for(int j=0;j<ss;j++) for(int i=0;i<ss;i++) a+=src[((size_t)(y*ss+j)*W+(x*ss+i))*ch+c];
    dst[((size_t)y*w+x)*ch+c]=a*inv; }
}

void blur(float*img,int W,int H,int ch,int r,int passes){
  size_t N=(size_t)W*H; float*a=malloc(N*sizeof(float)),*b=malloc(N*sizeof(float)),*t=malloc(N*sizeof(float));
  for(int c=0;c<ch;c++){ for(size_t i=0;i<N;i++) a[i]=img[i*ch+c];
    for(int k=0;k<passes;k++){ boxblur(a,b,t,W,H,r); float*q=a;a=b;b=q; }
    for(size_t i=0;i<N;i++) img[i*ch+c]=a[i]; }
  free(a);free(b);free(t);
}
