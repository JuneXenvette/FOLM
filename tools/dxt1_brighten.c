/* dxt1_brighten - make DXT1 (BC1) textures brighter or darker by a factor, in place, without re-compressing.
 *
 *   dxt1_brighten FACTOR FILE.dds [FILE.dds ...]
 *
 * A DXT1 block is two 5:6:5 end colors plus 2-bit indices that pick one of four colors between them, so
 * scaling the two end colors scales every pixel of the block. When rounding or clipping at white swaps which
 * end color is larger (which would change the block's mode and can make pixels transparent black), the ends
 * are swapped back and the indices remapped, so every pixel keeps its place between them. All mip levels are
 * done. Files that aren't DXT1 are skipped and named. Made for FOLM to rebalance generated terrain LOD.
 * Part of FOLM, GPL-3.0.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint16_t scale565(uint16_t c, double f)
{
    int r = (c >> 11) & 31, g = (c >> 5) & 63, b = c & 31;
    double rf = r * f, gf = g * f, bf = b * f;
    int r2 = (int)(rf + 0.5), g2 = (int)(gf + 0.5), b2 = (int)(bf + 0.5);
    if (r2 > 31) r2 = 31;
    if (g2 > 63) g2 = 63;
    if (b2 > 31) b2 = 31;
    return (uint16_t)((r2 << 11) | (g2 << 5) | b2);
}

static uint32_t swap01(uint32_t idx, int four)
{
    /* four-color mode: 0<->1 and 2<->3; three-color mode: 0<->1 only (2 is the middle, 3 transparent) */
    uint32_t out = 0;
    for (int i = 0; i < 16; i++) {
        uint32_t v = (idx >> (2 * i)) & 3;
        if (v == 0) v = 1; else if (v == 1) v = 0;
        else if (four) v = (v == 2) ? 3 : 2;
        out |= v << (2 * i);
    }
    return out;
}

static int do_file(const char *path, double f)
{
    FILE *fh = fopen(path, "r+b");
    if (!fh) { perror(path); return 1; }
    fseek(fh, 0, SEEK_END); long n = ftell(fh); fseek(fh, 0, SEEK_SET);
    unsigned char *d = malloc(n);
    if (!d || fread(d, 1, n, fh) != (size_t)n) { fprintf(stderr, "%s: read failed\n", path); fclose(fh); free(d); return 1; }
    if (n < 128 || memcmp(d, "DDS ", 4) || memcmp(d + 84, "DXT1", 4)) {
        fprintf(stderr, "%s: not DXT1, skipped\n", path); fclose(fh); free(d); return 0;
    }
    for (long p = 128; p + 8 <= n; p += 8) {
        uint16_t c0 = d[p] | d[p + 1] << 8, c1 = d[p + 2] | d[p + 3] << 8;
        uint32_t idx = d[p + 4] | d[p + 5] << 8 | d[p + 6] << 16 | (uint32_t)d[p + 7] << 24;
        int four = c0 > c1;
        uint16_t n0 = scale565(c0, f), n1 = scale565(c1, f);
        if (four) {
            if (n0 < n1) { uint16_t t = n0; n0 = n1; n1 = t; idx = swap01(idx, 1); }
            else if (n0 == n1) {           /* both ends clipped to one color: every pixel is that color */
                if (n0 > 0) n1 = n0 - 1; else n0 = 1;   /* keep four-color mode; index 0 = n0 */
                idx = 0;
            }
        } else if (n0 > n1) {              /* three-color (or flat) block whose order flipped */
            uint16_t t = n0; n0 = n1; n1 = t; idx = swap01(idx, 0);
        }
        d[p] = n0 & 255; d[p + 1] = n0 >> 8; d[p + 2] = n1 & 255; d[p + 3] = n1 >> 8;
        d[p + 4] = idx & 255; d[p + 5] = (idx >> 8) & 255; d[p + 6] = (idx >> 16) & 255; d[p + 7] = idx >> 24;
    }
    fseek(fh, 0, SEEK_SET);
    int bad = fwrite(d, 1, n, fh) != (size_t)n;
    fclose(fh); free(d);
    if (bad) { fprintf(stderr, "%s: write failed\n", path); return 1; }
    return 0;
}

int main(int argc, char **argv)
{
    if (argc < 3) { fprintf(stderr, "usage: %s FACTOR FILE.dds...\n", argv[0]); return 2; }
    double f = atof(argv[1]);
    if (f <= 0.1 || f > 4.0) { fprintf(stderr, "factor %s out of range\n", argv[1]); return 2; }
    int err = 0;
    for (int i = 2; i < argc; i++) err |= do_file(argv[i], f);
    return err;
}
