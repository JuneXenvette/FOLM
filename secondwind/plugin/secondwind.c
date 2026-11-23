/* Second Wind (xNVSE plugin), layer 1: the base every later piece builds on.
 *
 * What it does, all of it read-only (it changes nothing in the game):
 *   - hears the game's events through xNVSE: loads (and how long they took), saves, new game,
 *     back to the main menu, quitting, and NVSE script errors while playing;
 *   - counts frames: per interval, average FPS, the worst frame and how many frames took over
 *     100 ms (hitches);
 *   - measures, per interval, the room left in the game's 4 GB: the largest piece Windows can
 *     still hand out (found by asking, the way Second Wind NVHR v4 does) and the memory committed.
 * Everything goes to secondwind.log in the game folder, one line at a time, written straight to
 * the file so it survives a crash. The previous session's log is kept as secondwind-previous.log.
 *
 * The last 60 seconds: secondwind-last60.log is rewritten every second with one line per second
 * (FPS, worst frame, memory), so after a crash, a freeze or a kill it shows the minute leading up to
 * it, which the once-a-minute lines can't. And if the game stops sending frames for HangSeconds
 * (outside loading screens), secondwind.log says so, and again when frames come back.
 *
 * Later layers add on top of this: Distance, the low-memory save, commands for other mods.
 * Part of FOLM (https://github.com/JuneXenvette/FOLM), GPL-3.0.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#include "nvse_min.h"

#define SW_VERSION 1
#define SW_VERSION_TEXT "1 (layer 1)"
#define HITCH_US 100000              /* a frame over 100 ms counts as a hitch */
#define MAX_SCRIPT_ERRORS 30         /* logged per session; the rest are only counted */

static HANDLE g_log = INVALID_HANDLE_VALUE;
static CRITICAL_SECTION g_lock;
static char g_dir[MAX_PATH];         /* game folder, ends with a backslash */
static PluginHandle g_handle;
static LARGE_INTEGER g_freq;
static ULONGLONG g_start_ms;
static int g_interval_s = 60;
static volatile LONG g_exit_logged;

/* frame counters: written by the game's main thread, read and reset by the log thread */
static volatile LONG g_frames, g_worst_us, g_hitches;
static LARGE_INTEGER g_last_frame;
static volatile ULONGLONG g_last_frame_ms;   /* GetTickCount64 of the latest frame, 0 = none yet */
static volatile LONG g_loading;              /* between PreLoadGame and PostLoadGame */
static int g_hang_s = 10;

/* the last 60 seconds, one line each, rewritten to secondwind-last60.log every second */
#define RING 60
static char g_ring[RING][96];
static int g_ring_next, g_ring_count;
static HANDLE g_last60 = INVALID_HANDLE_VALUE;

/* session totals for the summary line */
static volatile LONG g_saves, g_loads, g_script_errors, g_total_hitches, g_min_room_mb = 0x7FFFFFFF;
static ULONGLONG g_load_began;

/* ---- log ----------------------------------------------------------------------------------- */

static void log_raw(const char *text, int len)
{
    DWORD w;
    if (g_log == INVALID_HANDLE_VALUE)
        return;
    EnterCriticalSection(&g_lock);
    WriteFile(g_log, text, (DWORD)len, &w, NULL);
    LeaveCriticalSection(&g_lock);
}

/* "hh:mm:ss text\r\n". wsprintfA only (no C runtime), so it is safe at any time, even at exit. */
static void sw_log(const char *fmt, ...)
{
    char body[900], line[1024];
    SYSTEMTIME t;
    va_list ap;
    int n;
    va_start(ap, fmt);
    wvsprintfA(body, fmt, ap);
    va_end(ap);
    GetLocalTime(&t);
    n = wsprintfA(line, "%02d:%02d:%02d %s\r\n", t.wHour, t.wMinute, t.wSecond, body);
    log_raw(line, n);
}

static void open_log(void)
{
    char path[MAX_PATH + 32], prev[MAX_PATH + 32];
    wsprintfA(path, "%ssecondwind.log", g_dir);
    wsprintfA(prev, "%ssecondwind-previous.log", g_dir);
    MoveFileExA(path, prev, MOVEFILE_REPLACE_EXISTING);
    g_log = CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, CREATE_ALWAYS,
                        FILE_ATTRIBUTE_NORMAL | FILE_FLAG_WRITE_THROUGH, NULL);
}

static int minutes_up(void)
{
    return (int)((GetTickCount64() - g_start_ms) / 60000);
}

/* ---- memory room --------------------------------------------------------------------------- */

/* The largest block of address space Windows will reserve right now, in MB: reserve, release,
 * halve. Under Wine VirtualQuery shows free room as reserved, so asking is the only true answer.
 * Only address space is reserved, for an instant; nothing is committed. */
static int largest_gap_mb(void)
{
    int lo = 0, hi = 4095;
    while (lo < hi) {
        int mid = (lo + hi + 1) / 2;
        void *p = VirtualAlloc(NULL, (SIZE_T)mid << 20, MEM_RESERVE, PAGE_NOACCESS);
        if (p) {
            VirtualFree(p, 0, MEM_RELEASE);
            lo = mid;
        } else {
            hi = mid - 1;
        }
    }
    return lo;
}

static int committed_mb(void)
{
    /* PagefileUsage = the process's committed private memory. (Wine fills only the basic
     * structure, so the _EX one's PrivateUsage would be left unset.) */
    PROCESS_MEMORY_COUNTERS pmc;
    ZeroMemory(&pmc, sizeof pmc);
    pmc.cb = sizeof pmc;
    if (!GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof pmc))
        return -1;
    return (int)(pmc.PagefileUsage >> 20);
}

static void write_last60(void)
{
    char buf[RING * 96 + 128];
    int n, i;
    DWORD w;
    SYSTEMTIME t;
    if (g_last60 == INVALID_HANDLE_VALUE)
        return;
    GetLocalTime(&t);
    n = wsprintfA(buf, "Second Wind: the last %d seconds up to %02d:%02d:%02d, oldest first\r\n",
                  g_ring_count, t.wHour, t.wMinute, t.wSecond);
    for (i = 0; i < g_ring_count; i++) {
        const char *line = g_ring[(g_ring_next - g_ring_count + i + RING) % RING];
        int len = lstrlenA(line);
        CopyMemory(buf + n, line, len);
        n += len;
    }
    SetFilePointer(g_last60, 0, NULL, FILE_BEGIN);
    WriteFile(g_last60, buf, (DWORD)n, &w, NULL);
    SetEndOfFile(g_last60);
}

/* Once a second: a line for the last-60 file, the freeze check, and every IntervalSeconds the
 * minute line for secondwind.log (its figures summed from the seconds). */
static DWORD WINAPI log_thread(LPVOID unused)
{
    ULONGLONG last = GetTickCount64(), tick_last = last;
    LONG m_frames = 0, m_worst = 0, m_hitches = 0;
    int secs = 0, room = largest_gap_mb(), frozen = 0;
    (void)unused;
    for (;;) {
        ULONGLONG now, ms, since_frame;
        LONG frames, worst, hitches;
        int comm, fps10;
        SYSTEMTIME t;
        Sleep(1000);
        now = GetTickCount64();
        frames = InterlockedExchange(&g_frames, 0);
        worst = InterlockedExchange(&g_worst_us, 0);
        hitches = InterlockedExchange(&g_hitches, 0);
        InterlockedExchangeAdd(&g_total_hitches, hitches);
        m_frames += frames;
        m_hitches += hitches;
        if (worst > m_worst)
            m_worst = worst;
        secs++;
        if (secs % 10 == 0)                  /* asking for the room costs ~1 ms: every 10 s here */
            room = largest_gap_mb();
        comm = committed_mb();

        /* the last-60 line for this second */
        ms = now - tick_last;
        tick_last = now;
        GetLocalTime(&t);
        wsprintfA(g_ring[g_ring_next], "%02d:%02d:%02d fps=%d worst=%dms%s committed=%dMB room=%dMB%s\r\n",
                  t.wHour, t.wMinute, t.wSecond, ms ? (int)((ULONGLONG)frames * 1000 / ms) : 0,
                  (int)(worst / 1000), hitches ? " HITCH" : "", comm, room, g_loading ? " loading" : "");
        g_ring_next = (g_ring_next + 1) % RING;
        if (g_ring_count < RING)
            g_ring_count++;
        write_last60();

        /* freeze: frames had started, no load running, and none for HangSeconds */
        since_frame = g_last_frame_ms ? now - g_last_frame_ms : 0;
        if (!frozen && g_last_frame_ms && !g_loading && since_frame >= (ULONGLONG)g_hang_s * 1000) {
            frozen = 1;
            sw_log("no frames for %d s: the game froze, or was minimized or paused (last frame %d s ago)",
                   g_hang_s, (int)(since_frame / 1000));
        } else if (frozen && since_frame < 2000) {
            frozen = 0;
            sw_log("frames again");
        }

        if (secs % g_interval_s == 0) {
            if (room < g_min_room_mb)
                g_min_room_mb = room;
            ms = now - last;
            last = now;
            fps10 = ms ? (int)((ULONGLONG)m_frames * 10000 / ms) : 0;
            sw_log("min=%d fps=%d.%d worst=%dms hitches=%d room=%dMB committed=%dMB", minutes_up(),
                   fps10 / 10, fps10 % 10, (int)(m_worst / 1000), (int)m_hitches, room, comm);
            m_frames = m_worst = m_hitches = 0;
        }
    }
    return 0;
}

/* ---- game events --------------------------------------------------------------------------- */

static const char *base_name(const char *path)
{
    const char *b = path;
    for (; path && *path; path++)
        if (*path == '\\' || *path == '/')
            b = path + 1;
    return b ? b : "";
}

static void on_frame(void)
{
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    if (g_last_frame.QuadPart) {
        LONG us = (LONG)((now.QuadPart - g_last_frame.QuadPart) * 1000000 / g_freq.QuadPart);
        LONG old = g_worst_us;
        while (us > old && InterlockedCompareExchange(&g_worst_us, us, old) != old)
            old = g_worst_us;
        if (us > HITCH_US)
            InterlockedIncrement(&g_hitches);
    }
    g_last_frame = now;
    g_last_frame_ms = GetTickCount64();
    InterlockedIncrement(&g_frames);
}

static void log_exit(const char *how)
{
    if (InterlockedExchange(&g_exit_logged, 1))
        return;
    sw_log("game exited after %d min (%s): loads=%d saves=%d hitches=%d script_errors=%d lowest_room=%dMB",
         minutes_up(), how, (int)g_loads, (int)g_saves, (int)(g_total_hitches + g_hitches),
         (int)g_script_errors, g_min_room_mb == 0x7FFFFFFF ? -1 : (int)g_min_room_mb);
}

static void on_message(NVSEMessage *m)
{
    switch (m->type) {
    case kMessage_MainGameLoop:
        on_frame();
        break;
    case kMessage_PostLoad:
        sw_log("ready: room=%dMB committed=%dMB", largest_gap_mb(), committed_mb());
        break;
    case kMessage_PreLoadGame:
        g_load_began = GetTickCount64();
        g_loading = 1;
        sw_log("loading %s", base_name((const char *)m->data));
        break;
    case kMessage_PostLoadGame: {
        int ok = m->data && *(const char *)m->data;     /* data: bool, true if the load worked */
        int took = (int)(GetTickCount64() - g_load_began);
        g_loads++;
        g_loading = 0;
        g_last_frame.QuadPart = 0;                      /* the loading screen isn't a hitch */
        g_last_frame_ms = GetTickCount64();             /* nor a freeze */
        sw_log("loaded%s in %d ms: room=%dMB committed=%dMB", ok ? "" : " (FAILED)",
             took, largest_gap_mb(), committed_mb());
        break;
    }
    case kMessage_SaveGame:
        g_saves++;
        sw_log("saved %s", base_name((const char *)m->data));
        break;
    case kMessage_NewGame:
        sw_log("new game");
        break;
    case kMessage_ExitToMainMenu:
        sw_log("back to the main menu");
        break;
    case kMessage_ExitGame:
        log_exit("quit from the menu");
        break;
    case kMessage_ExitGame_Console:
        log_exit("qqq from the console");
        break;
    case kMessage_RuntimeScriptError: {
        LONG n = InterlockedIncrement(&g_script_errors);
        if (n <= MAX_SCRIPT_ERRORS) {
            char text[600];
            int i;
            lstrcpynA(text, m->data ? (const char *)m->data : "", sizeof text);
            for (i = 0; text[i]; i++)
                if (text[i] == '\r' || text[i] == '\n' || text[i] == '\t')
                    text[i] = ' ';
            sw_log("script error: %s", text);
            if (n == MAX_SCRIPT_ERRORS)
                sw_log("(further script errors are counted, not logged)");
        }
        break;
    }
    }
}

/* ---- xNVSE entry points -------------------------------------------------------------------- */

__declspec(dllexport) bool NVSEPlugin_Query(const NVSEInterface *nvse, PluginInfo *info)
{
    info->infoVersion = 1;
    info->name = "SecondWind";
    info->version = SW_VERSION;
    if (nvse->isEditor)
        return false;                                   /* nothing to do in the GECK */
    return nvse->runtimeVersion == RUNTIME_VERSION_1_4_0_525;
}

__declspec(dllexport) bool NVSEPlugin_Load(const NVSEInterface *nvse)
{
    NVSEMessagingInterface *msg;
    const char *dir;
    char ini[MAX_PATH + 48];
    int n;

    InitializeCriticalSection(&g_lock);
    QueryPerformanceFrequency(&g_freq);
    g_start_ms = GetTickCount64();
    g_handle = nvse->GetPluginHandle();
    dir = nvse->GetRuntimeDirectory ? nvse->GetRuntimeDirectory() : NULL;
    if (dir && *dir) {
        lstrcpynA(g_dir, dir, MAX_PATH - 2);
    } else {
        GetModuleFileNameA(NULL, g_dir, MAX_PATH);
        *(char *)base_name(g_dir) = 0;
    }
    n = lstrlenA(g_dir);
    if (n && g_dir[n - 1] != '\\' && g_dir[n - 1] != '/')
        lstrcatA(g_dir, "\\");

    wsprintfA(ini, "%sData\\NVSE\\plugins\\SecondWind.ini", g_dir);
    g_interval_s = GetPrivateProfileIntA("Log", "IntervalSeconds", 60, ini);
    if (g_interval_s < 1)
        g_interval_s = 1;
    g_hang_s = GetPrivateProfileIntA("Log", "HangSeconds", 10, ini);
    if (g_hang_s < 2)
        g_hang_s = 2;

    open_log();
    {
        char p60[MAX_PATH + 32];
        wsprintfA(p60, "%ssecondwind-last60.log", g_dir);
        g_last60 = CreateFileA(p60, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, CREATE_ALWAYS,
                               FILE_ATTRIBUTE_NORMAL, NULL);
    }
    sw_log("Second Wind %s, xNVSE %d.%d.%d, log every %d s, freeze after %d s", SW_VERSION_TEXT,
         (int)(nvse->nvseVersion >> 24), (int)((nvse->nvseVersion >> 16) & 0xFF),
         (int)((nvse->nvseVersion >> 4) & 0xFFF), g_interval_s, g_hang_s);

    msg = (NVSEMessagingInterface *)nvse->QueryInterface(kInterface_Messaging);
    if (!msg || !msg->RegisterListener(g_handle, "NVSE", on_message)) {
        sw_log("could not listen to xNVSE's messages: only the memory lines will be written");
    }
    CloseHandle(CreateThread(NULL, 0, log_thread, NULL, 0, NULL));
    return true;
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID reserved)
{
    (void)h;
    /* reserved != NULL: the process is ending (not FreeLibrary). Only WriteFile here: no locks
     * that a killed thread might hold, so quitting can never hang on Second Wind. */
    if (reason == DLL_PROCESS_DETACH && reserved && g_log != INVALID_HANDLE_VALUE
        && !InterlockedExchange(&g_exit_logged, 1)) {
        char line[160];
        DWORD w;
        int n = wsprintfA(line, "game exited after %d min (process ended)\r\n", minutes_up());
        WriteFile(g_log, line, (DWORD)n, &w, NULL);
    }
    return TRUE;
}
