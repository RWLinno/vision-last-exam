#include <algorithm>
#include <cmath>
#include <vector>
using namespace std;
struct Point{float x,y,z;};
struct Face{int v[3],adj[3];};
const int W=768,H=480;
extern "C" int render(int nv,int nf,Point* v,int *lid,Face*f, double *T,double*K,float*out) {
 vector<Point> p(nv); vector<char>front(nf);
 vector<float>Z(W*H);
 float foc=K[0],cx=K[1],cy=K[2];
 for(int i=0;i<nv;i++){
  auto t=T+lid[i]*16;auto r=v[i];
  float z=t[8]*r.x+t[9]*r.y+t[10]*r.z+t[11];float iz=z>0.04?1.f/z:0;
  p[i]={(float)(foc*(t[0]*r.x+t[1]*r.y+t[2]*r.z+t[3])*iz+cx),(float)(foc*(t[4]*r.x+t[5]*r.y+t[6]*r.z+t[7])*iz+cy),iz};
 }
 for(int i=0;i<nf;i++){
  auto a=p[f[i].v[0]],b=p[f[i].v[1]],c=p[f[i].v[2]];
  if(a.z*b.z*c.z==0)continue;
  float dx=b.x-a.x,dy=b.y-a.y,ex=c.x-a.x,ey=c.y-a.y,det=ex*dy-dx*ey;
  if(det<=0)continue;
  front[i]=1;
  int x0=max(0,(int)ceilf(min({a.x,b.x,c.x})-.5f)),x1=min(W-1,(int)floorf(max({a.x,b.x,c.x})-.5f));
  int y0=max(0,(int)ceilf(min({a.y,b.y,c.y})-.5f)),y1=min(H-1,(int)floorf(max({a.y,b.y,c.y})-.5f));
  if(x1<x0||y1<y0)continue;
  float dz=(b.z-a.z)/det,dw=(c.z-a.z)/det;
  for(int y=y0;y<=y1;y++){
   float t=y+.5f-a.y;
   for(int x=x0;x<=x1;x++){
    float s=x+.5f-a.x,u=ex*t-ey*s,w=dy*s-dx*t;
    if(u>=0&&w>=0&&u+w<=det) Z[y*W+x]=max(Z[y*W+x],a.z+u*dz+w*dw);
   }
  }
 }
 int count=0;
 for(int i=0;i<nf;i++)if(front[i]) for(int k=0;k<3;k++){
  if(f[i].adj[k]>=0 &&front[f[i].adj[k]])continue;
  auto a=p[f[i].v[k]],b=p[f[i].v[(k+1)%3]];
  float dx=b.x-a.x,dy=b.y-a.y;
  int flip=fabs(dx)>fabs(dy);
  if(flip){swap(a.x,a.y);swap(b.x,b.y);swap(dx,dy);}
  int sg=(dy>0?-1:1)*(flip?-1:1);
  int i0=max(0,(int)ceilf(min(a.y,b.y)-.5f)),i1=min((flip?W:H)-1,(int)ceilf(max(a.y,b.y)-.5f)-1);
  for(int j=i0;j<=i1;j++){
   float t=(j+.5f-a.y)/dy,x=a.x+dx*t,iz=a.z+(b.z-a.z)*t;
   if(x<3 || x>(flip?H:W)-3)continue;
   int l=(int)floorf(x+.5f);
   int id=flip?(l*W+j):(j*W+l);
   int ii=id+(sg>0?-1:0)*(flip?W:1),io=ii+sg*(flip?W:1);
   float gap=1/max(0.01f,Z[io])-1/iz;
   if(gap<.003||fabs(1/Z[ii]-1/iz)>.03)continue;
   if(count>=15000)return count;
   float*r=out+count++*9;
   r[0]=x;r[1]=j;r[2]=iz;r[3]=flip;r[4]=sg;r[5]=dx/dy;r[6]=lid[f[i].v[k]];r[7]=gap;r[8]=i;
  }
 }
 return count;
}

namespace snapped {
struct Point{float x,y,z;};
struct Face{int v[3],adj[3];};
const int W=768,H=480;
extern "C" int render_snap(int nv,int nf,Point* v,int *lid,Face*f, double *T,double*K,float*out) {
 vector<Point> p(nv); vector<char>front(nf);
 vector<float>Z(W*H);
 float foc=K[0],cx=K[1],cy=K[2];
 for(int i=0;i<nv;i++){
  auto t=T+lid[i]*16;auto r=v[i];
  float z=t[8]*r.x+t[9]*r.y+t[10]*r.z+t[11];float iz=z>0.04?1.f/z:0;
  p[i]={(float)(foc*(t[0]*r.x+t[1]*r.y+t[2]*r.z+t[3])*iz+cx),(float)(foc*(t[4]*r.x+t[5]*r.y+t[6]*r.z+t[7])*iz+cy),iz};
  p[i].x=nearbyintf(p[i].x*256)/256; p[i].y=nearbyintf(p[i].y*256)/256;
 }
 for(int i=0;i<nf;i++){
  auto a=p[f[i].v[0]],b=p[f[i].v[1]],c=p[f[i].v[2]];
  if(a.z*b.z*c.z==0)continue;
  float dx=b.x-a.x,dy=b.y-a.y,ex=c.x-a.x,ey=c.y-a.y,det=ex*dy-dx*ey;
  if(det<=0)continue;
  front[i]=1;
  int x0=max(0,(int)ceilf(min({a.x,b.x,c.x})-.5f)),x1=min(W-1,(int)floorf(max({a.x,b.x,c.x})-.5f));
  int y0=max(0,(int)ceilf(min({a.y,b.y,c.y})-.5f)),y1=min(H-1,(int)floorf(max({a.y,b.y,c.y})-.5f));
  if(x1<x0||y1<y0)continue;
  float dz=(b.z-a.z)/det,dw=(c.z-a.z)/det;
  for(int y=y0;y<=y1;y++){
   float t=y+.5f-a.y;
   for(int x=x0;x<=x1;x++){
    float s=x+.5f-a.x,u=ex*t-ey*s,w=dy*s-dx*t;
    if(u>=0&&w>=0&&u+w<=det) Z[y*W+x]=max(Z[y*W+x],a.z+u*dz+w*dw);
   }
  }
 }
 int count=0;
 for(int i=0;i<nf;i++)if(front[i]) for(int k=0;k<3;k++){
  if(f[i].adj[k]>=0 &&front[f[i].adj[k]])continue;
  auto a=p[f[i].v[k]],b=p[f[i].v[(k+1)%3]];
  float dx=b.x-a.x,dy=b.y-a.y;
  int flip=fabs(dx)>fabs(dy);
  if(flip){swap(a.x,a.y);swap(b.x,b.y);swap(dx,dy);}
  int sg=(dy>0?-1:1)*(flip?-1:1);
  int i0=max(0,(int)ceilf(min(a.y,b.y)-.5f)),i1=min((flip?W:H)-1,(int)ceilf(max(a.y,b.y)-.5f)-1);
  for(int j=i0;j<=i1;j++){
   float t=(j+.5f-a.y)/dy,x=a.x+dx*t,iz=a.z+(b.z-a.z)*t;
   if(x<3 || x>(flip?H:W)-3)continue;
   int l=(int)floorf(x+.5f);
   int id=flip?(l*W+j):(j*W+l);
   int ii=id+(sg>0?-1:0)*(flip?W:1),io=ii+sg*(flip?W:1);
   float gap=1/max(0.01f,Z[io])-1/iz;
   if(gap<.003||fabs(1/Z[ii]-1/iz)>.03)continue;
   if(count>=15000)return count;
   float*r=out+count++*9;
   r[0]=x;r[1]=j;r[2]=iz;r[3]=flip;r[4]=sg;r[5]=dx/dy;r[6]=lid[f[i].v[k]];r[7]=gap;r[8]=i;
  }
 }
 return count;
}

}
