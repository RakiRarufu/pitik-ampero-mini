/* Module "settings" of scripts/patch_ui.py (docs/status/settings-storage.md "Record format v1"): our settings in
 * flash, two alternating CRC'd copies in the sectors 0x67D000 / 0x67F000 (no Hotone path erases or writes them),
 * written through Hotone's FlashWrite. Read once, on the first call of the builder's show-buffer hook (the flash
 * driver is up, LedLogic has not run yet). Set / read over the app's USB request handler (V2.2 0x29540, whose first
 * instruction is B.W usb_req): request ids 0x27900 SET <key> <value> and 0x27A00 GET, both answered with
 * 12 00 02 <79|7A> 00 <status> <source> <seq & 0x7F> <n> <n values> (status 0 ok, 1 bad key/value, 2 flash write
 * or read-back failed; source 0 defaults, 1 = 0x67D000, 2 = 0x67F000). The request handler runs in the main loop
 * (main 0x49B7C -> 0x1DCF8 -> UsbMidiMessageDispatch 0x1EDB0), the context Hotone's own FlashWrite calls use. */
#ifndef F
#define F(a, t) ((t)((a) | 1))
#endif
#define FlashRead      F(0x204A0, int (*)(unsigned, unsigned, void *))           /* (off, len, dst): 0 = ok */
#define FlashWrite     F(0xD680, int (*)(const void *, unsigned, unsigned))      /* (src, off, len): 0 = ok */
#define SendReply      F(0x29BAC, int (*)(unsigned, const unsigned char *, unsigned))  /* (id, payload, len) */

#define SET_A    0x67D000
#define SET_B    0x67F000
#define MAGIC    0x53504D41u      /* "AMPS" little-endian */
#define PMAX     0x40             /* longest payload read (ponytail: a later format over 64 bytes needs a chunked CRC) */
#define NSET     1
#define ID_SET   0x27900
#define ID_GET   0x27A00

/* the settings, index = key; 0 is every setting's default (= stock behaviour) */
enum { S_TEAL };                                    /* teal: 0 stock, 1 off, 2 white */
static const unsigned char set_max[NSET] = { 2 };
unsigned char settings[NSET];
static unsigned set_seq, set_src, set_loaded;
static unsigned char rec_a[0xC + PMAX + 4], rec_b[0xC + PMAX + 4];

static void settings_apply(void);

static unsigned rd32(const unsigned char *p)
{
    return p[0] | p[1] << 8 | p[2] << 16 | (unsigned)p[3] << 24;
}

static void wr32(unsigned char *p, unsigned v)
{
    p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24;
}

static unsigned crc32(const unsigned char *p, unsigned n)   /* zlib CRC32, bitwise */
{
    unsigned c = ~0u;
    while (n--) {
        c ^= *p++;
        for (int k = 0; k < 8; k++)
            c = c >> 1 ^ (0xEDB88320u & -(c & 1));
    }
    return ~c;
}

/* read the record at off into r; payload length, or -1 if not a valid v1 record */
static int load_rec(unsigned off, unsigned char *r)
{
    if (FlashRead(off, 0xC, r) || rd32(r) != MAGIC || r[4] != 1 || r[5])
        return -1;
    unsigned n = r[6] | r[7] << 8;
    if (n > PMAX || FlashRead(off + 0xC, n + 4, r + 0xC) || crc32(r, 0xC + n) != rd32(r + 0xC + n))
        return -1;
    return n;
}

/* both copies; the valid one with the higher sequence number (signed difference) wins; none = defaults */
static void settings_load(void)
{
    int na = load_rec(SET_A, rec_a), nb = load_rec(SET_B, rec_b);
    if (nb >= 0 && (na < 0 || (int)(rd32(rec_b + 8) - rd32(rec_a + 8)) > 0))
        na = nb, set_src = 2;
    else if (na >= 0)
        set_src = 1;
    if (set_src) {
        const unsigned char *r = set_src == 1 ? rec_a : rec_b;
        set_seq = rd32(r + 8);
        for (int i = 0; i < NSET && i < na; i++)            /* fields the record lacks keep their default */
            settings[i] = r[0xC + i] <= set_max[i] ? r[0xC + i] : 0;
    }
    settings_apply();
}

/* write the settings to the sector not holding the newest copy, sequence + 1; 0 = ok (read back and compared) */
static int settings_save(void)
{
    unsigned off = set_src == 1 ? SET_B : SET_A;
    unsigned char *r = rec_a;
    wr32(r, MAGIC);
    r[4] = 1; r[5] = 0; r[6] = NSET; r[7] = 0;
    wr32(r + 8, set_seq + 1);
    for (int i = 0; i < NSET; i++)
        r[0xC + i] = settings[i];
    wr32(r + 0xC + NSET, crc32(r, 0xC + NSET));
    if (FlashWrite(r, off, 0xC + NSET + 4) || load_rec(off, rec_b) != NSET || rd32(rec_b + 8) != set_seq + 1)
        return 1;
    set_seq++;
    set_src = off == SET_A ? 1 : 2;
    return 0;
}

/* draw step: load once, on the first presented frame */
static void settings_tick(void)
{
    if (!set_loaded) {
        set_loaded = 1;
        settings_load();
    }
}

/* -> 1 if the request was ours (answered), 0 = let Hotone's handler run */
int settings_req(unsigned char **pf)
{
    const unsigned char *f = *pf;
    unsigned id = (unsigned)f[9] << 24 | f[10] << 16 | f[11] << 8 | f[12];
    if (id != ID_SET && id != ID_GET)
        return 0;
    settings_tick();                                    /* a request before the first frame */
    unsigned char st = 0, k = f[13], v = f[14];          /* a short frame puts F7 (> any key) at f[13] */
    if (id == ID_SET) {
        if (k >= NSET || v > set_max[k])
            st = 1;
        else if (settings[k] != v || !set_src) {
            settings[k] = v;
            settings_apply();
            st = settings_save() ? 2 : 0;
        }
    }
    unsigned char rep[4 + NSET] = { st, set_src, set_seq & 0x7F, NSET };
    for (int i = 0; i < NSET; i++)
        rep[4 + i] = settings[i];
    SendReply(id, rep, sizeof rep);
    return 1;
}

/* entry of Hotone's request handler (r0 = message, *r0 = frame); its PUSH.W {r4-r11,lr} replaced by B.W usb_req */
__asm__(".text\n.global usb_req\n.thumb_func\nusb_req:\n"
        "  push {r0-r3, r12, lr}\n"
        "  bl settings_req\n"
        "  cmp r0, #0\n"
        "  pop {r0-r3, r12, lr}\n"
        "  it ne\n"
        "  bxne lr\n"
        "  push.w {r4-r11, lr}\n"        /* Hotone's first instruction */
        "  b.w req_resume\n");

#ifdef MOD_LEDS
void leds_apply(void);
#endif
static void settings_apply(void)
{
#ifdef MOD_LEDS
    leds_apply();
#endif
}
