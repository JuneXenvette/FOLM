/* Second Wind research (road map Q4): what a 4 GB-aware 32-bit program's address space looks like
 * under Wine, and whether space VirtualQuery calls "reserved" (not ours) can still be had.
 * Build: i686-w64-mingw32-gcc -O1 -Wl,--large-address-aware -o vaprobe.exe vaprobe.c
 * Run:   wine vaprobe.exe */
#include <windows.h>
#include <stdio.h>

static const char *state(DWORD s)
{
    return s == MEM_FREE ? "free" : s == MEM_RESERVE ? "reserved" : "committed";
}

int main(void)
{
    MEMORY_BASIC_INFORMATION mbi;
    char *p = 0;
    SIZE_T tot[3] = {0};
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    printf("max app address 0x%08lX\n", (unsigned long)(DWORD_PTR)si.lpMaximumApplicationAddress);
    printf("regions of 16 MB or more:\n");
    while (VirtualQuery(p, &mbi, sizeof mbi) && (DWORD_PTR)p < 0xFFFF0000u) {
        int k = mbi.State == MEM_FREE ? 0 : mbi.State == MEM_RESERVE ? 1 : 2;
        tot[k] += mbi.RegionSize;
        if (mbi.RegionSize >= (16u << 20))
            printf("  0x%08lX %6lu MB %-9s alloc_base=0x%08lX type=0x%lX\n", (unsigned long)(DWORD_PTR)p,
                   (unsigned long)(mbi.RegionSize >> 20), state(mbi.State),
                   (unsigned long)(DWORD_PTR)mbi.AllocationBase, (unsigned long)mbi.Type);
        p = (char *)mbi.BaseAddress + mbi.RegionSize;
        if (!p) break;
    }
    printf("totals: free %lu MB, reserved %lu MB, committed %lu MB\n", (unsigned long)(tot[0] >> 20),
           (unsigned long)(tot[1] >> 20), (unsigned long)(tot[2] >> 20));

    /* Ask for big pieces anywhere, and see where they land */
    {
        int i;
        void *got[8];
        printf("reserve 256 MB pieces (anywhere), until it fails:\n");
        for (i = 0; i < 8; i++) {
            got[i] = VirtualAlloc(NULL, 256u << 20, MEM_RESERVE, PAGE_NOACCESS);
            printf("  #%d -> 0x%08lX\n", i, (unsigned long)(DWORD_PTR)got[i]);
            if (!got[i]) break;
        }
        for (i = 0; i < 8 && got[i]; i++) VirtualFree(got[i], 0, MEM_RELEASE);
    }
    /* The largest single piece, by asking (as Second Wind NVHR v4 does) */
    {
        int lo = 0, hi = 4095;
        while (lo < hi) {
            int mid = (lo + hi + 1) / 2;
            void *q = VirtualAlloc(NULL, (SIZE_T)mid << 20, MEM_RESERVE, PAGE_NOACCESS);
            if (q) { VirtualFree(q, 0, MEM_RELEASE); lo = mid; } else hi = mid - 1;
        }
        printf("largest piece by asking: %d MB\n", lo);
    }
    /* Ask for exactly 0x80000000 */
    {
        void *q = VirtualAlloc((void *)0x80000000u, 64u << 20, MEM_RESERVE, PAGE_NOACCESS);
        printf("reserve 64 MB at exactly 0x80000000 -> 0x%08lX (error %lu)\n", (unsigned long)(DWORD_PTR)q,
               q ? 0ul : (unsigned long)GetLastError());
        if (q) VirtualFree(q, 0, MEM_RELEASE);
    }
    return 0;
}
