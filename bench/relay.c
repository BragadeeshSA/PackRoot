// Relays TCP connections with a fixed one-way delay and a line speed. usage: relay delay_ms mbit listen:target [listen:target ...]
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <time.h>
#include <poll.h>
#include <signal.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <arpa/inet.h>
typedef struct C{struct C*n;double t;int len,off;char d[];}C;
typedef struct{int a,b,eof,shut;C*h,*l;double busy;}Dir;           // bytes read from a are written to b after the delay
static double now(){struct timespec s;clock_gettime(CLOCK_MONOTONIC,&s);return s.tv_sec+s.tv_nsec*1e-9;}
static int mk(){int s=socket(AF_INET,SOCK_STREAM,0),o=1;setsockopt(s,SOL_SOCKET,SO_REUSEADDR,&o,sizeof o);setsockopt(s,IPPROTO_TCP,TCP_NODELAY,&o,sizeof o);return s;}
int main(int c,char**v){double dl=atof(v[1])/1e3,sp=atof(v[2])*1e6/8;int L=c-3,ls[64],tg[64];signal(SIGPIPE,SIG_IGN);static Dir D[512];int nd=0;static char buf[65536];
 for(int i=0;i<L;i++){int lp;sscanf(v[i+3],"%d:%d",&lp,&tg[i]);ls[i]=mk();struct sockaddr_in a={AF_INET,htons(lp),{htonl(INADDR_LOOPBACK)}};if(bind(ls[i],(void*)&a,sizeof a)||listen(ls[i],16)){perror("bind");return 1;}}
 for(;;){struct pollfd p[1100];int k=0;double t=now(),nx=t+0.5;for(int i=0;i<L;i++)p[k++]=(struct pollfd){ls[i],POLLIN,0};
  for(int i=0;i<nd;i++){Dir*d=&D[i];int rd=d->a>=0&&!d->eof;p[k++]=(struct pollfd){rd?d->a:-1,POLLIN,0};int w=0;if(d->b>=0&&d->h){if(d->h->t<=t)w=1;else if(d->h->t<nx)nx=d->h->t;}p[k++]=(struct pollfd){w?d->b:-1,POLLOUT,0};}
  int ms=(int)((nx-t)*1e3);poll(p,k,ms<1?1:ms);t=now();
  for(int i=0;i<nd;i++){Dir*d=&D[i];if(d->a<0)continue;
   if(p[L+2*i].revents){int n=recv(d->a,buf,sizeof buf,MSG_DONTWAIT);if(n>0){C*x=malloc(sizeof(C)+n);memcpy(x->d,buf,n);x->len=n;x->off=0;x->n=0;if(d->busy<t)d->busy=t;d->busy+=n/sp;x->t=d->busy+dl;if(d->l)d->l->n=x;else d->h=x;d->l=x;}else if(n==0||(errno!=EAGAIN&&errno!=EINTR))d->eof=1;}
   while(d->h&&d->h->t<=t){int n=send(d->b,d->h->d+d->h->off,d->h->len-d->h->off,MSG_DONTWAIT);if(n<0){if(errno!=EAGAIN&&errno!=EINTR){d->eof=1;while(d->h){C*x=d->h;d->h=x->n;free(x);}d->l=0;}break;}d->h->off+=n;if(d->h->off<d->h->len)break;C*x=d->h;d->h=x->n;if(!d->h)d->l=0;free(x);}
   if(d->eof&&!d->h&&!d->shut){shutdown(d->b,SHUT_WR);d->shut=1;Dir*o=&D[i^1];if(o->shut){close(d->a);close(d->b);d->a=o->a=-1;d->b=o->b=-1;}}}
  for(int i=0;i<L;i++)if(p[i].revents&POLLIN){int a=accept(ls[i],0,0),o=1;if(a<0)continue;setsockopt(a,IPPROTO_TCP,TCP_NODELAY,&o,sizeof o);int b=mk();struct sockaddr_in q={AF_INET,htons(tg[i]),{htonl(INADDR_LOOPBACK)}};if(connect(b,(void*)&q,sizeof q)){close(a);close(b);continue;}
   int s=-1;for(int j=0;j<nd;j+=2)if(D[j].a<0){s=j;break;}if(s<0){if(nd>=510){close(a);close(b);continue;}s=nd;nd+=2;}D[s]=(Dir){a,b,0,0,0,0,0};D[s+1]=(Dir){b,a,0,0,0,0,0};}
 }}
