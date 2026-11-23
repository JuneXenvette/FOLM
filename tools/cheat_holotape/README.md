Script sources for FOLM Cheat Holotape. `tools/make_cheat_holotape.py` copies every `*.gek` here
into `NVSE/user_defined_functions/FOLMCheat/`, replacing `@ESP@` (the plugin name) and `@VER@`,
and adds the generated files (SrcOf, CatName, QtyDefault, GetStat, SetStat, StatName).

Rules (see docs/mods/cheat-holotape.md): no bracket over 512 characters; one handler per file;
menus are re-shown one frame later (`CallAfterFrames 1`), never from inside a button callback.

Player AuxVars ("*" = this session only):
  *FCSrc 0 FO3 / 1 NV / 2 Mods   *FCMod mod index   *FCBranch 0 weapons 1 ammo 2 armor 3 aid 4 misc
  *FCCat category   *FCKind 1 categories / 2 mods / 3 items   *FCPage list page
  *FCN category list   *FCM mod list   *FCR item list   *FCBtn button -> entry (-1 qty, -2 next,
  -3 back, -4 open all)   *FCItem item on its page   *FCAm ammo of that weapon   *FCSet armor set
  *FCStat stat on its page   *FCSkPage skills page   *FCBox the loot container
  FCQty<key> quantity per category (saved), key = branch * 20 + category; Character = 100.
