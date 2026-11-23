/* Second Wind: the few parts of xNVSE's plugin interface this plugin uses.
 * Written for Second Wind from the layout xNVSE documents in nvse/PluginAPI.h
 * (https://github.com/xNVSE/NVSE); only fields up to the last one used are declared,
 * which is safe because xNVSE only ever adds fields at the end. */
#ifndef SW_NVSE_MIN_H
#define SW_NVSE_MIN_H
#include <stdint.h>
#include <stdbool.h>

typedef uint32_t PluginHandle;

typedef struct NVSEInterface {
    uint32_t nvseVersion;
    uint32_t runtimeVersion;
    uint32_t editorVersion;
    uint32_t isEditor;
    void *RegisterCommand;
    void (*SetOpcodeBase)(uint32_t opcode);
    void *(*QueryInterface)(uint32_t id);
    PluginHandle (*GetPluginHandle)(void);
    void *RegisterTypedCommand;
    const char *(*GetRuntimeDirectory)(void);
} NVSEInterface;

typedef struct PluginInfo {
    uint32_t infoVersion;            /* 1 */
    const char *name;
    uint32_t version;
} PluginInfo;

typedef struct NVSEMessage {
    const char *sender;
    uint32_t type;
    uint32_t dataLen;
    void *data;
} NVSEMessage;

typedef void (*NVSEEventCallback)(NVSEMessage *msg);

typedef struct NVSEMessagingInterface {
    uint32_t version;
    bool (*RegisterListener)(PluginHandle listener, const char *sender, NVSEEventCallback handler);
    bool (*Dispatch)(PluginHandle sender, uint32_t type, void *data, uint32_t dataLen, const char *receiver);
} NVSEMessagingInterface;

enum { kInterface_Messaging = 2 };

/* NVSEMessagingInterface message types (the enum's order in PluginAPI.h) */
enum {
    kMessage_PostLoad = 0, kMessage_ExitGame = 1, kMessage_ExitToMainMenu = 2, kMessage_LoadGame = 3,
    kMessage_SaveGame = 4, kMessage_PreLoadGame = 6, kMessage_ExitGame_Console = 7,
    kMessage_PostLoadGame = 8, kMessage_RuntimeScriptError = 10, kMessage_NewGame = 14,
    kMessage_MainGameLoop = 20
};

/* MAKE_NEW_VEGAS_VERSION(4, 0, 525): the only Fallout: New Vegas runtime xNVSE supports */
#define RUNTIME_VERSION_1_4_0_525 0x040020D0u

#endif
