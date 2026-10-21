/* iex_tops_daily.c - stream an IEX HIST TOPS pcap/pcapng (decompressed, on stdin) and print one daily bar per symbol
 * built only from IEX trade reports (message type 'T', 0x54) in the regular session.
 *
 * Usage: zcat 20180629_IEXTP1_TOPS1.6.pcap.gz | iex_tops_daily <open_utc_ns> <close_utc_ns> > bars.csv
 *   open/close = 09:30 and 16:00 America/New_York of that date, as UTC epoch nanoseconds (computed by the caller).
 * Output CSV: symbol,open,high,low,close,last_ts_ns,volume,trades,vwap,official_close
 *   regular-session trades = timestamp in [open, close] and sale-condition flags without 0x20 (extended hours)
 *   and without 0x40 (odd lot); prices are IEX venue trades only (not the consolidated close).
 *   official_close = IEX Official Price 'X' with price type 'M' (IEX-listed securities only), else empty.
 * Spec: IEX TOPS v1.6 / IEX-TP v1 (40-byte transport header, 2-byte little-endian message lengths). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#define MAXSYM 400000
typedef struct { char sym[9]; double o,h,l,c,pv; int64_t lastts, firstts; double vol; long n; double oc; int used; } Bar;
static Bar *bars; static int nb = 0;
#define HSZ (1<<20)
static int *htab;
static uint64_t hsh(const char *s){ uint64_t h=1469598103934665603ULL; for(int i=0;i<8;i++){h^=(unsigned char)s[i]; h*=1099511628211ULL;} return h; }
static Bar *get(const char *s){ uint64_t h=hsh(s)&(HSZ-1); while(htab[h]>=0){ if(memcmp(bars[htab[h]].sym,s,8)==0) return &bars[htab[h]]; h=(h+1)&(HSZ-1);} if(nb>=MAXSYM) return NULL; htab[h]=nb; Bar *b=&bars[nb++]; memset(b,0,sizeof(Bar)); memcpy(b->sym,s,8); b->sym[8]=0; return b; }

static int64_t T0, T1;
static void handle_payload(const unsigned char *p, size_t len){
  if (len < 40) return;
  uint16_t plen = p[12] | (p[13]<<8);
  size_t off = 40, end = 40 + plen; if (end > len) end = len;
  while (off + 2 <= end) {
    uint16_t ml = p[off] | (p[off+1]<<8); off += 2;
    if (off + ml > end || ml == 0) break;
    const unsigned char *m = p + off;
    if (m[0] == 0x54 && ml >= 38) {
      uint8_t flags = m[1]; int64_t ts; memcpy(&ts, m+2, 8);
      char sym[8]; memcpy(sym, m+10, 8);
      uint32_t sz; memcpy(&sz, m+18, 4); int64_t px; memcpy(&px, m+22, 8);
      if (ts >= T0 && ts <= T1 && !(flags & 0x60) && px > 0) {
        Bar *b = get(sym); if (b) { double pr = px/10000.0;
          if (!b->used){ b->o=b->h=b->l=pr; b->firstts=ts; b->used=1; }
          if (pr>b->h) b->h=pr; if (pr<b->l) b->l=pr;
          if (ts >= b->lastts){ b->c=pr; b->lastts=ts; }
          b->vol += sz; b->pv += pr*sz; b->n++; }
      }
    } else if (m[0] == 0x58 && ml >= 26 && m[1] == 'M') {
      char sym[8]; memcpy(sym, m+10, 8); int64_t px; memcpy(&px, m+18, 8);
      Bar *b = get(sym); if (b) b->oc = px/10000.0;
    }
    off += ml;
  }
}
static void handle_frame(const unsigned char *d, size_t n){
  /* Ethernet II (+ optional 802.1Q) / IPv4 / UDP */
  size_t o = 12; if (n < 42) return;
  uint16_t et = (d[o]<<8)|d[o+1]; o += 2;
  if (et == 0x8100){ et = (d[o+2]<<8)|d[o+3]; o += 4; }
  if (et != 0x0800) return;
  size_t ihl = (d[o]&0x0f)*4; if (d[o+9] != 17) return;
  o += ihl + 8; if (o >= n) return;
  handle_payload(d+o, n-o);
}
int main(int argc, char **argv){
  if (argc < 3){ fprintf(stderr,"usage: %s open_utc_ns close_utc_ns\n", argv[0]); return 2; }
  T0 = atoll(argv[1]); T1 = atoll(argv[2]);
  bars = calloc(MAXSYM, sizeof(Bar)); htab = malloc(sizeof(int)*HSZ); memset(htab, 0xff, sizeof(int)*HSZ);
  static unsigned char buf[1<<20]; uint32_t magic;
  if (fread(&magic,4,1,stdin)!=1) return 3;
  if (magic == 0x0A0D0D0A) { /* pcapng */
    uint32_t blen; if (fread(&blen,4,1,stdin)!=1) return 3; if (blen>sizeof(buf)) return 4; fread(buf,1,blen-8,stdin);
    for(;;){ uint32_t bt, bl; if (fread(&bt,4,1,stdin)!=1) break; if (fread(&bl,4,1,stdin)!=1) break;
      if (bl < 12 || bl > sizeof(buf)) { fprintf(stderr,"bad block len %u\n", bl); return 5; }
      if (fread(buf,1,bl-8,stdin)!=bl-8) break;
      if (bt == 6) { uint32_t cap; memcpy(&cap, buf+12, 4); handle_frame(buf+20, cap); }
      else if (bt == 3) { uint32_t orig; memcpy(&orig, buf, 4); handle_frame(buf+4, bl-16); }
    }
  } else if (magic == 0xa1b2c3d4 || magic == 0xa1b23c4d) { /* classic pcap, little endian */
    fread(buf,1,20,stdin);
    for(;;){ uint32_t h[4]; if (fread(h,4,4,stdin)!=4) break; if (h[2]>sizeof(buf)) return 5; if (fread(buf,1,h[2],stdin)!=h[2]) break; handle_frame(buf, h[2]); }
  } else { fprintf(stderr,"unknown magic %08x\n", magic); return 6; }
  printf("symbol,open,high,low,close,last_ts_ns,volume,trades,vwap,official_close\n");
  for (int i=0;i<nb;i++){ Bar *b=&bars[i]; char s[9]; memcpy(s,b->sym,8); s[8]=0; for(int k=7;k>=0&&s[k]==' ';k--) s[k]=0;
    if (!b->used && b->oc<=0) continue;
    if (b->used) printf("%s,%.4f,%.4f,%.4f,%.4f,%lld,%.0f,%ld,%.6f,", s,b->o,b->h,b->l,b->c,(long long)b->lastts,b->vol,b->n,b->pv/b->vol);
    else printf("%s,,,,,,0,0,,", s);
    if (b->oc>0) printf("%.4f\n", b->oc); else printf("\n"); }
  return 0;
}
