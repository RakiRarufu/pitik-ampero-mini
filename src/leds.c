/* Module "leds" of scripts/patch_ui.py (docs/status/ui-patch.md "LED module", leds.md): the footswitch teal (preset
 * mode, and the looper's drum slot) follows the runtime setting settings[S_TEAL] (0 stock, 1 off, 2 white) of the
 * "settings" module. LedLogic's two preset-mode "movs r1,#1; movs r0,#<teal mask>" pairs before LedSet(mask, 1, 0)
 * (V2.2 0x196CC, 0x19742) are B.W teal_fs1 / teal_fs2, which load the mask from teal_mask and jump back to the BL.
 * The drum-slot colour table (SDRAM data 0x80388100, words) is rewritten. LedLogic applies a colour only when its
 * inputs change; clearing its "caches valid" flag (halfword 0x2000615A, LedLogic 0x1965E) makes its next run reset the
 * caches and re-apply, as after the looper, so a change shows without a reboot. All in the main loop. */
static const unsigned char teal_masks[3][2] = { { 5, 0x28 }, { 0, 0 }, { 7, 0x38 } };   /* FS1 / FS2 */
unsigned char teal_mask[2] = { 5, 0x28 };

void leds_apply(void)
{
    const unsigned char *m = teal_masks[settings[S_TEAL]];
    teal_mask[0] = m[0];
    teal_mask[1] = m[1];
    ((volatile unsigned *)0x80388100)[0] = m[0];
    ((volatile unsigned *)0x80388100)[1] = m[1];
    *(volatile unsigned short *)0x2000615A = 0;
}

__asm__(".text\n"
        ".global teal_fs1\n.thumb_func\nteal_fs1:\n"
        "  movs r1, #1\n"
        "  ldr r0, =teal_mask\n"
        "  ldrb r0, [r0]\n"
        "  b.w fs1_resume\n"
        ".global teal_fs2\n.thumb_func\nteal_fs2:\n"
        "  movs r1, #1\n"
        "  ldr r0, =teal_mask\n"
        "  ldrb r0, [r0, #1]\n"
        "  b.w fs2_resume\n"
        ".ltorg\n");
