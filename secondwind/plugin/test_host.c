/* Second Wind plugin test: a fake xNVSE that loads SecondWind.dll in Wine, plays a short
 * session (start, load, frames with one hitch, save, a script error, quit) and checks the log.
 * usage (from build.sh): wine test_host.exe <dir holding SecondWind.dll> */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "nvse_min.h"

static char g_dir[MAX_PATH];
static NVSEEventCallback g_cb;

static bool reg_listener(PluginHandle h, const char *sender, NVSEEventCallback cb)
{
    (void)h;
    if (strcmp(sender, "NVSE") != 0) return false;
    g_cb = cb;
    return true;
}
static NVSEMessagingInterface g_msg = { 4, reg_listener, NULL };
static void *query_interface(uint32_t id) { return id == kInterface_Messaging ? &g_msg : NULL; }
static PluginHandle get_handle(void) { return 7; }
static const char *runtime_dir(void) { return g_dir; }

static void send(uint32_t type, void *data, uint32_t len)
{
    NVSEMessage m = { "NVSE", type, len, data };
    g_cb(&m);
}

static int fails;
static void expect(const char *log, const char *what)
{
    if (!strstr(log, what)) { printf("FAIL: log has no \"%s\"\n", what); fails++; }
    else printf("ok: %s\n", what);
}

int main(int argc, char **argv)
{
    typedef bool (*query_t)(const NVSEInterface *, PluginInfo *);
    typedef bool (*load_t)(const NVSEInterface *);
    NVSEInterface nvse = { 0x06040090, RUNTIME_VERSION_1_4_0_525, 0, 0, NULL, NULL, query_interface,
                           get_handle, NULL, runtime_dir };
    PluginInfo info = { 0 };
    char path[MAX_PATH], ini[MAX_PATH], buf[8192];
    HMODULE dll;
    query_t query;
    load_t load;
    FILE *f;
    size_t n;
    int i;
    char ok = 1;
    const char *save = "C:\\Users\\x\\Documents\\My Games\\FalloutNV\\Saves\\Save 1  Test.fos";

    if (argc < 2) return 2;
    if (argc > 2 && strcmp(argv[2], "noquit") == 0) {
        /* second run: start, then end the process without ExitGame (Alt-F4 / a crash handled by
         * Windows): DllMain must write the quit line; the parent run checks it */
        snprintf(g_dir, sizeof g_dir, "%s\\", argv[1]);
        snprintf(path, sizeof path, "%sSecondWind.dll", g_dir);
        dll = LoadLibraryA(path);
        query = (query_t)GetProcAddress(dll, "NVSEPlugin_Query");
        load = (load_t)GetProcAddress(dll, "NVSEPlugin_Load");
        if (!dll || !query || !load || !query(&nvse, &info) || !load(&nvse)) return 1;
        send(kMessage_PostLoad, NULL, 0);
        ExitProcess(0);
    }
    snprintf(g_dir, sizeof g_dir, "%s\\", argv[1]);
    snprintf(ini, sizeof ini, "%sData\\NVSE\\plugins", g_dir);
    CreateDirectoryA(strcat(strcpy(path, g_dir), "Data"), NULL);
    CreateDirectoryA(strcat(strcpy(path, g_dir), "Data\\NVSE"), NULL);
    CreateDirectoryA(ini, NULL);
    strcat(ini, "\\SecondWind.ini");
    WritePrivateProfileStringA("Log", "IntervalSeconds", "1", ini);
    WritePrivateProfileStringA("Log", "HangSeconds", "2", ini);

    snprintf(path, sizeof path, "%sSecondWind.dll", g_dir);
    dll = LoadLibraryA(path);
    if (!dll) { printf("FAIL: can't load %s (%lu)\n", path, GetLastError()); return 1; }
    query = (query_t)GetProcAddress(dll, "NVSEPlugin_Query");
    load = (load_t)GetProcAddress(dll, "NVSEPlugin_Load");
    if (!query || !load) { printf("FAIL: exports missing\n"); return 1; }

    nvse.isEditor = 1;
    if (query(&nvse, &info)) { printf("FAIL: accepted the GECK\n"); fails++; }
    nvse.isEditor = 0;
    nvse.runtimeVersion = 0x040020C0;
    if (query(&nvse, &info)) { printf("FAIL: accepted a wrong game version\n"); fails++; }
    nvse.runtimeVersion = RUNTIME_VERSION_1_4_0_525;
    if (!query(&nvse, &info) || info.infoVersion != 1 || strcmp(info.name, "SecondWind") != 0) {
        printf("FAIL: query\n"); return 1;
    }
    if (!load(&nvse) || !g_cb) { printf("FAIL: load / listener\n"); return 1; }

    send(kMessage_PostLoad, NULL, 0);
    send(kMessage_PreLoadGame, (void *)save, (uint32_t)strlen(save));
    Sleep(50);
    send(kMessage_PostLoadGame, &ok, 1);
    for (i = 0; i < 150; i++) {             /* ~2.5 s of 60 fps, one 250 ms hitch */
        send(kMessage_MainGameLoop, NULL, 0);
        Sleep(i == 60 ? 250 : 16);
    }
    Sleep(3500);                            /* no frames: a freeze */
    for (i = 0; i < 90; i++) {              /* frames again */
        send(kMessage_MainGameLoop, NULL, 0);
        Sleep(16);
    }
    send(kMessage_SaveGame, (void *)save, (uint32_t)strlen(save));
    send(kMessage_RuntimeScriptError, "Error in script 12345678\nOperator := failed", 40);
    send(kMessage_ExitGame, NULL, 0);
    Sleep(300);

    snprintf(path, sizeof path, "%ssecondwind.log", g_dir);
    f = fopen(path, "rb");
    if (!f) { printf("FAIL: no log\n"); return 1; }
    n = fread(buf, 1, sizeof buf - 1, f);
    buf[n] = 0;
    fclose(f);
    printf("---- secondwind.log ----\n%s------------------------\n", buf);
    expect(buf, "Second Wind 1 (layer 1), xNVSE 6.4.9, log every 1 s, freeze after 2 s");
    expect(buf, "no frames for 2 s");
    expect(buf, "frames again");
    expect(buf, "ready: room=");
    expect(buf, "loading Save 1  Test.fos");
    expect(buf, "loaded in ");
    expect(buf, "hitches=1 ");
    expect(buf, "saved Save 1  Test.fos");
    expect(buf, "script error: Error in script 12345678 Operator := failed");
    expect(buf, "game exited after 0 min (quit from the menu): loads=1 saves=1 hitches=2 script_errors=1");
    {   /* every committed= must be a real figure: over 0 and under 4 GB */
        const char *c = buf;
        while ((c = strstr(c, "committed=")) != NULL) {
            int mb = atoi(c + 10);
            if (mb <= 0 || mb >= 4096) { printf("FAIL: committed=%d\n", mb); fails++; }
            c += 10;
        }
        printf("ok: committed= figures look real\n");
    }
    {   /* the last-60 file: a header and one line a second */
        char p60[MAX_PATH], b60[8192];
        FILE *g;
        int lines = 0;
        snprintf(p60, sizeof p60, "%ssecondwind-last60.log", g_dir);
        g = fopen(p60, "rb");
        n = g ? fread(b60, 1, sizeof b60 - 1, g) : 0;
        b60[n] = 0;
        if (g) fclose(g);
        for (i = 0; b60[i]; i++) lines += b60[i] == '\n';
        printf("---- secondwind-last60.log ----\n%s-------------------------------\n", b60);
        expect(b60, "Second Wind: the last ");
        expect(b60, " HITCH ");
        expect(b60, " fps=0 ");
        if (lines < 6) { printf("FAIL: only %d lines in the last-60 file\n", lines); fails++; }
    }
    {   /* the process-end path, in a second process */
        STARTUPINFOA si = { sizeof si };
        PROCESS_INFORMATION pi;
        char cmd[MAX_PATH * 2 + 32], exe[MAX_PATH];
        GetModuleFileNameA(NULL, exe, MAX_PATH);
        snprintf(cmd, sizeof cmd, "\"%s\" \"%s\" noquit", exe, argv[1]);
        if (CreateProcessA(NULL, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
            WaitForSingleObject(pi.hProcess, 20000);
            CloseHandle(pi.hProcess);
            CloseHandle(pi.hThread);
            f = fopen(path, "rb");
            n = f ? fread(buf, 1, sizeof buf - 1, f) : 0;
            buf[n] = 0;
            if (f) fclose(f);
            expect(buf, "game exited after 0 min (process ended)");
        } else {
            printf("FAIL: couldn't start the second run\n");
            fails++;
        }
    }
    printf(fails ? "%d FAILED\n" : "all passed\n", fails);
    return fails != 0;
}
