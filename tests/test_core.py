"""Core tests for FOLM's engine. No game, Steam or network needed.

Run from the project folder:  .venv/bin/python -m unittest discover tests
"""

import json
import re
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from folm_core import deploy, fomod, requires, scriptcode as sc, setupcheck  # noqa: E402
from folm_core.esp import Group, Plugin, Record, Subrecord, build_subrecords, read_masters, scan  # noqa: E402


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="folm-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, data=b"x"):
        p = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb" if isinstance(data, bytes) else "w") as fh:
            fh.write(data)
        return p


# ------------------------------------------------------------------ compiled scripts

def _script():
    """scn  begin GameMode  if s1 == 1  set s1 to 2  else  return  endif  end"""
    return [
        sc.Statement(sc.BEGIN, struct.pack("<HI", 0, 0)),
        sc.if_(sc.IF, sc.expr(sc.local("s", 1), "1", "==")),
        sc.Statement(sc.SET, sc.local("s", 1) + struct.pack("<H", 2) + b" 2"),
        sc.Statement(sc.ELSE, struct.pack("<H", 0)),
        sc.Statement(sc.RETURN),
        sc.Statement(sc.ENDIF),
        sc.Statement(sc.END),
    ]


class ScriptCode(unittest.TestCase):
    def test_build_sets_jumps_and_block_length(self):
        code = sc.build(_script())
        stmts = sc.parse(code)
        sc.check(stmts)                                       # raises if anything disagrees
        self.assertEqual(struct.unpack_from("<H", stmts[1].data)[0], 1)   # If -> Else: skips the Set
        self.assertEqual(struct.unpack_from("<H", stmts[3].data)[0], 1)   # Else -> EndIf: skips the Return
        self.assertEqual(sc.parse(code)[0].op, sc.BEGIN)

    def test_round_trip_is_byte_exact(self):
        code = sc.build(_script())
        self.assertEqual(b"".join(s.to_bytes() for s in sc.parse(code)), code)

    def test_insert_recomputes(self):
        stmts = sc.parse(sc.build(_script()))
        extra = [sc.if_(sc.IF, sc.expr("1")), sc.Statement(sc.RETURN), sc.Statement(sc.ENDIF)]
        code = sc.build(stmts[:1] + extra + stmts[1:])
        sc.check(sc.parse(code))

    def test_reference_call(self):
        s = sc.Statement(0x10EF, b"\x01\x00", ref=3)
        (back,) = sc.parse(s.to_bytes())
        self.assertEqual((back.op, back.ref, back.data), (0x10EF, 3, b"\x01\x00"))

    def test_bad_structure_raises(self):
        with self.assertRaises(ValueError):
            sc.build(_script()[:-2] + [sc.Statement(sc.END)])        # If without EndIf


# ------------------------------------------------------------------ plugin files

class Plugins(Temp):
    def test_keep_at_the_end(self):
        """A plugin kept at the end stays last after plugins added later; masters still load first."""
        from folm_core.plugins import sort_plugins
        pl = lambda *m: {"masters": list(m), "is_master": False}
        plugins = {"FalloutNV.esm": {"masters": [], "is_master": True}, "A.esp": pl("FalloutNV.esm"),
                   "DNWeathers.esp": pl("FalloutNV.esm"), "ALT.esp": pl("FalloutNV.esm"),
                   "Zeta Late.esp": pl("FalloutNV.esm"), "NeedsDNW.esp": pl("DNWeathers.esp")}
        order, problems = sort_plugins(plugins, [], last=["ALT.esp", "DNWeathers.esp"])
        self.assertEqual(problems, [])
        self.assertLess(order.index("Zeta Late.esp"), order.index("ALT.esp"))        # added later: still before
        self.assertLess(order.index("ALT.esp"), order.index("DNWeathers.esp"))       # in the order kept
        self.assertGreater(order.index("NeedsDNW.esp"), order.index("DNWeathers.esp"))   # its master first

    def test_missing_masters_only_for_plugins_that_load(self):
        """A turned-off plugin's missing master is no problem; an active plugin whose master is off is."""
        from folm_core.loadorder import active_problems
        from folm_core.plugins import sort_plugins
        pl = lambda *m: {"masters": list(m), "is_master": False}
        plugins = {"FalloutNV.esm": {"masters": [], "is_master": True},
                   "Fix_AWOP.esp": pl("FalloutNV.esm", "AWorldOfPainFO3.esm"),
                   "Base.esp": pl("FalloutNV.esm"), "Patch.esp": pl("Base.esp")}
        _, problems = sort_plugins(plugins, [])
        self.assertEqual(active_problems(plugins, problems, ["Fix_AWOP.esp"]), [])
        self.assertEqual(active_problems(plugins, problems, ["fix_awop.esp", "Base.esp"]),
                         ["Patch.esp needs missing master Base.esp"])

    def test_save_and_load(self):
        hdr = Record(b"TES4", 0, 0, 0, 15, 0, build_subrecords([
            Subrecord(b"HEDR", struct.pack("<fII", 1.34, 1, 0x800)),
            Subrecord(b"MAST", b"FalloutNV.esm\0"), Subrecord(b"DATA", b"\0" * 8)]))
        rec = Record(b"GLOB", 0, 0x01000800, 0, 15, 0,
                     build_subrecords([Subrecord(b"EDID", b"FolmTest\0"), Subrecord(b"FNAM", b"s")]))
        g = Group(b"GLOB", 0, 0, 0, 0, 0)
        g.children.append(rec)
        path = os.path.join(self.tmp, "Test.esp")
        Plugin(hdr, [g], name="Test.esp").save(path)

        p = Plugin.load(path)
        self.assertEqual(p.masters, ["FalloutNV.esm"])
        self.assertEqual(p.version, 1.34)
        (r,) = list(p.records())
        self.assertEqual((r.type, r.form_id), (b"GLOB", 0x01000800))
        self.assertEqual(r.subrecords[0].data, b"FolmTest\0")
        with open(path, "rb") as fh:
            self.assertEqual(Plugin.load(path).to_bytes(), fh.read())

    def test_scan_reads_only_what_is_asked(self):
        hdr = Record(b"TES4", 0, 0, 0, 15, 0, build_subrecords([
            Subrecord(b"HEDR", struct.pack("<fII", 1.34, 3, 0x800)),
            Subrecord(b"MAST", b"FalloutNV.esm\0"), Subrecord(b"DATA", b"\0" * 8)]))
        mk = lambda typ, fid: Record(typ, 0, fid, 0, 15, 0, build_subrecords([Subrecord(b"EDID", b"X\0")]))
        glob = Group(b"GLOB", 0, 0, 0, 0, 0)
        glob.children += [mk(b"GLOB", 0x01000800), mk(b"GLOB", 0x01000801)]
        cells = Group(b"CELL", 0, 0, 0, 0, 0)
        block = Group(struct.pack("<i", 0), 2, 0, 0, 0, 0)
        refs = Group(struct.pack("<I", 0x01000802), 6, 0, 0, 0, 0)   # the cell's placed objects
        refs.children.append(mk(b"REFR", 0x01000803))
        block.children += [mk(b"CELL", 0x01000802), refs]
        cells.children.append(block)
        path = os.path.join(self.tmp, "Scan.esp")
        Plugin(hdr, [glob, cells], name="Scan.esp").save(path)

        self.assertEqual(read_masters(path), ["FalloutNV.esm"])
        self.assertEqual([r.form_id for r in scan(path, types=[b"GLOB"])], [0x01000800, 0x01000801])
        self.assertEqual([r.type for r in scan(path, types=[b"CELL", b"REFR"])], [b"CELL"])
        self.assertEqual([r.type for r in scan(path, types=[b"REFR"], placed=True)], [b"REFR"])
        (r,) = scan(path, ids=[0x01000801])
        self.assertEqual(r.subrecords[0].data, b"X\0")

    def test_override_only_plugin_adds_no_forms(self):
        """A merge/conflict patch only overrides its masters' records (and cells' placed objects): nothing in a
        save points at it, so the "used by your saves" guard lets it go (a Merge Fix, 2026-11-27)."""
        from folm_core import esp
        hdr = Record(b"TES4", 0, 0, 0, 15, 0, build_subrecords([
            Subrecord(b"HEDR", struct.pack("<fII", 1.34, 2, 0x800)),
            Subrecord(b"MAST", b"FalloutNV.esm\0"), Subrecord(b"DATA", b"\0" * 8),
            Subrecord(b"MAST", b"Base.esp\0"), Subrecord(b"DATA", b"\0" * 8)]))
        mk = lambda typ, fid: Record(typ, 0, fid, 0, 15, 0, build_subrecords([Subrecord(b"EDID", b"X\0")]))

        def plugin(name, ref_id):
            cells = Group(b"CELL", 0, 0, 0, 0, 0)
            block = Group(struct.pack("<i", 0), 2, 0, 0, 0, 0)
            refs = Group(struct.pack("<I", 0x0000ABCD), 6, 0, 0, 0, 0)
            refs.children.append(mk(b"REFR", ref_id))
            block.children += [mk(b"CELL", 0x0000ABCD), refs]
            cells.children.append(block)
            glob = Group(b"GLOB", 0, 0, 0, 0, 0)
            glob.children += [mk(b"GLOB", 0x00001234), mk(b"GLOB", 0x01000900)]   # NV's and Base.esp's
            path = os.path.join(self.tmp, name)
            Plugin(hdr, [glob, cells], name=name).save(path)
            return path
        self.assertFalse(esp.adds_forms(plugin("Merge Fix.esp", 0x01000901)))
        self.assertTrue(esp.adds_forms(plugin("Adds a ref.esp", 0x02000800)))     # its own index: a new form

    def test_not_a_plugin(self):
        with self.assertRaises(ValueError):
            Plugin.load(self.write("junk.esp", b"PK\x03\x04 not a plugin"))


# ------------------------------------------------------------------ FOMOD

CONFIG = """<?xml version="1.0" encoding="utf-8"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <moduleName>Test Mod</moduleName>
  <requiredInstallFiles><file source="core/Core.esp" destination="Core.esp"/></requiredInstallFiles>
  <installSteps order="Explicit">
    <installStep name="Main">
      <optionalFileGroups order="Explicit">
        <group name="Textures" type="SelectExactlyOne">
          <plugins order="Explicit">
            <plugin name="2K"><description>big</description>
              <files><folder source="tex2k" destination="textures"/></files>
              <typeDescriptor><type name="Optional"/></typeDescriptor></plugin>
            <plugin name="1K"><description>small</description>
              <files><folder source="tex1k" destination="textures"/></files>
              <conditionFlags><flag name="lowres">On</flag></conditionFlags>
              <typeDescriptor><type name="Recommended"/></typeDescriptor></plugin>
          </plugins>
        </group>
      </optionalFileGroups>
    </installStep>
  </installSteps>
  <conditionalFileInstalls><patterns><pattern>
    <dependencies><flagDependency flag="lowres" value="On"/></dependencies>
    <files><file source="extra/Low.ini" destination="Low.ini"/></files>
  </pattern></patterns></conditionalFileInstalls>
</config>"""


class Fomod(Temp):
    def setUp(self):
        super().setUp()
        self.write("fomod/ModuleConfig.xml", CONFIG)
        self.write("core/Core.esp")
        self.write("tex2k/a.dds", b"2k")
        self.write("tex1k/a.dds", b"1k")
        self.write("extra/Low.ini")

    def test_defaults_pick_recommended_and_flags(self):
        entries, choices, info = fomod.run(self.tmp, lambda step, group: fomod.default_choice(group))
        self.assertEqual(info["name"], "Test Mod")
        self.assertEqual(choices, {"Main/Textures": ["1K"]})
        self.assertEqual({e["source"] for e in entries}, {"core/Core.esp", "tex1k", "extra/Low.ini"})

    def test_install_files(self):
        entries, _, _ = fomod.run(self.tmp, fomod.replay_chooser({"Main/Textures": ["2K"]}))
        dest = os.path.join(self.tmp, "out")
        fomod.install_files(self.tmp, entries, dest)
        with open(os.path.join(dest, "textures", "a.dds"), "rb") as fh:
            self.assertEqual(fh.read(), b"2k")
        self.assertTrue(os.path.exists(os.path.join(dest, "Core.esp")))
        self.assertFalse(os.path.exists(os.path.join(dest, "Low.ini")))   # flag not set with 2K

    def test_rules_enforced(self):
        with self.assertRaises(fomod.FomodError):
            fomod.run(self.tmp, lambda step, group: [0, 1])        # two picks in SelectExactlyOne


# ------------------------------------------------------------------ deploy / undeploy

class Deploy(Temp):
    def setUp(self):
        super().setUp()
        self.game = os.path.join(self.tmp, "game")
        self.data = os.path.join(self.game, "Data")
        self.mods = os.path.join(self.tmp, "mods")
        self.write("game/Data/Meshes/Rock.nif", b"vanilla")      # a game file, different case
        self.write("mods/A/meshes/rock.nif", b"mod A")
        self.write("mods/A/A.esp", b"A")
        self.write("mods/B/meshes/rock.nif", b"mod B")
        self.manifest = os.path.join(self.tmp, "state", "manifest.json")
        self.backup = os.path.join(self.tmp, "state", "backup")

    def run_deploy(self, order):
        return deploy.deploy(self.game, self.data, self.mods, order, self.manifest, self.backup, log=lambda *a: None)

    def read(self, rel):
        with open(os.path.join(self.data, rel), "rb") as fh:
            return fh.read()

    def test_later_mod_wins_and_undeploy_restores(self):
        self.run_deploy(["A", "B"])
        self.assertEqual(self.read("Meshes/Rock.nif"), b"mod B")       # case-insensitive match, B wins
        self.assertFalse(os.path.exists(os.path.join(self.data, "meshes")))  # no duplicate folder
        self.assertTrue(os.path.exists(os.path.join(self.data, "A.esp")))
        deploy.undeploy(self.manifest, log=lambda *a: None)
        self.assertEqual(self.read("Meshes/Rock.nif"), b"vanilla")
        self.assertFalse(os.path.exists(os.path.join(self.data, "A.esp")))

    def test_file_removed_from_a_deployed_mod_is_not_taken_for_a_game_file(self):
        """A mod's file replaced or moved away while deployed (a reinstall) is still ours at
        undeploy: it must not stay in Data and then be backed up as an original game file."""
        self.write("mods/B/meshes/body.nif", b"body mod")
        self.write("mods/A/meshes/body.nif", b"content mod's body")
        self.run_deploy(["B", "A"])                                       # A's body wins
        os.rename(os.path.join(self.mods, "A", "meshes", "body.nif"), os.path.join(self.tmp, "aside.nif"))
        manifest = self.run_deploy(["B", "A"])
        self.assertEqual(self.read("Meshes/body.nif"), b"body mod")       # B's body is back
        self.assertEqual([os.path.basename(b["target"]) for b in manifest["backups"]], ["Rock.nif"])
        deploy.undeploy(self.manifest, log=lambda *a: None)
        self.assertFalse(os.path.exists(os.path.join(self.data, "Meshes", "body.nif")))

    def test_backup_of_a_game_file_is_never_overwritten(self):
        """Something left where a backed-up game file belongs must not replace that backup."""
        self.run_deploy(["A"])
        target = os.path.join(self.data, "Meshes", "Rock.nif")
        os.remove(target)
        self.write("game/Data/Meshes/Rock.nif", b"left behind")         # not ours, not the original
        self.run_deploy(["A"])
        self.assertEqual(self.read("Meshes/Rock.nif"), b"mod A")
        deploy.undeploy(self.manifest, log=lambda *a: None)
        self.assertEqual(self.read("Meshes/Rock.nif"), b"vanilla")

    def test_undeploy_cut_off_after_restoring_game_files_does_not_catch_them(self):
        """Seen 2026-11-23: an undeploy stopped after it put the game's originals back but before it
        removed the manifest. The next deploy took vanilla FalloutNV.esm for a changed file and caught
        it into Overwrite, where it beat TTW's copy."""
        self.write("game/Data/FalloutNV.esm", b"vanilla master")
        self.write("mods/TTW/FalloutNV.esm", b"ttw master")
        over = os.path.join(self.tmp, "mods", "Overwrite")
        self.run_deploy(["TTW", "A"])
        with open(self.manifest) as fh:
            m = json.load(fh)
        for r in m["files"]:                         # what the cut-off undeploy had done
            os.remove(r["target"])
        for b in m["backups"]:
            os.rename(b["backup"], b["target"])
        deploy.deploy(self.game, self.data, self.mods, ["TTW", "A"], self.manifest, self.backup,
                      log=lambda *a: None, overwrite_dir=over)
        self.assertFalse(os.path.exists(os.path.join(over, "FalloutNV.esm")))
        self.assertEqual(self.read("FalloutNV.esm"), b"ttw master")
        deploy.undeploy(self.manifest, log=lambda *a: None, overwrite_dir=over)
        self.assertEqual(self.read("FalloutNV.esm"), b"vanilla master")

    def test_deploy_stopped_half_way_is_recovered_from_its_journal(self):
        """FOLM killed mid-deploy (no chance to write the manifest): the journal still tells the next run
        which files were ours, so none of them is caught into Overwrite or backed up as a game file."""
        over = os.path.join(self.tmp, "mods", "Overwrite")
        real_save, real_remove = deploy._save, os.remove
        calls = []

        def killed_save(path, m):                    # the final save never happens
            calls.append(1)
            if len(calls) == 1:
                real_save(path, m)
        deploy._save = killed_save
        try:
            with mock.patch("folm_core.deploy.os.remove",
                            side_effect=lambda p: None if p.endswith(".journal") else real_remove(p)):
                self.run_deploy(["A", "B"])
        finally:
            deploy._save = real_save
        self.assertTrue(os.path.exists(self.manifest + ".journal"))
        self.run_deploy(["A"])
        deploy.undeploy(self.manifest, log=lambda *a: None, overwrite_dir=over)
        self.assertFalse(os.path.exists(over))
        self.assertEqual(self.read("Meshes/Rock.nif"), b"vanilla")
        self.assertFalse(os.path.exists(os.path.join(self.data, "A.esp")))
        self.assertFalse(os.path.exists(self.manifest + ".journal"))

    def test_readmes_are_not_conflicts(self):
        self.write("mods/A/Readme.txt", b"a")
        self.write("mods/B/readme.txt", b"b")
        self.write("mods/B/meshes/README - B.txt", b"b")
        self.write("mods/A/meshes/README - B.txt", b"a")
        c = deploy.conflicts(self.game, self.data, self.mods, ["A", "B"])
        self.assertEqual(list(c), ["meshes/rock.nif"])

    def test_conflict_scan_stays_fast(self):
        """A scan once took 17 s (TTW + generated LOD) and later 3 s (a per-file game-folder lookup), and the
        tiny test mods couldn't show it. 4,000 mod files over a 3,000-file game must scan in well under 2 s."""
        for i in range(3000):
            p = os.path.join(self.data, "Textures", f"set{i % 30}", f"t{i}.dds")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").close()
        mods = []
        for k in range(20):
            mods.append(f"M{k}")
            for i in range(200):
                p = os.path.join(self.mods, f"M{k}", "textures", f"set{i % 30}", f"t{i * 7 + k}.dds")
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w").close()
        real_listdir, calls = os.listdir, []
        with mock.patch("folm_core.deploy.os.listdir", side_effect=lambda p: calls.append(p) or real_listdir(p)):
            t = time.time()
            c = deploy.conflicts(self.game, self.data, self.mods, mods)
            took = time.time() - t
        self.assertTrue(c)
        self.assertLess(took, 2.0, f"conflict scan took {took:.2f} s")
        self.assertLess(len(calls), 50, "the game folder is listed once per scan, not once per mod file")

    def test_redeploy_changes_order(self):
        self.run_deploy(["A", "B"])
        self.run_deploy(["B", "A"])
        self.assertEqual(self.read("Meshes/Rock.nif"), b"mod A")
        deploy.undeploy(self.manifest, log=lambda *a: None)
        self.assertEqual(self.read("Meshes/Rock.nif"), b"vanilla")


# ------------------------------------------------------------------ requirement detection

class Requirements(Temp):
    def test_dll_hard_requirement(self):
        blob = (b"\0\0junk\0Fallout Shader Loader.dll\0\0\0LOD Flicker Fix not found.\0"
                b"LOD Flicker Fix cannot be used without it\0\0LODFlickerFix.dll\0")
        self.write("needs.dll", blob)
        needs = requires.dll_needs(os.path.join(self.tmp, "needs.dll"))
        self.assertEqual([d for d, _ in needs], ["lodflickerfix.dll"])

    def test_logged_only_message_is_not_a_requirement(self):
        self.write("soft.dll", b"\0Vanilla Plus Skin not found.\0Skipping skin shaders\0VanillaPlusSkin.dll\0")
        self.assertEqual(requires.dll_needs(os.path.join(self.tmp, "soft.dll")), [])

    def test_conflict_message(self):
        self.write("clash.dll", b"\0This plugin is not compatible with OldThing.dll, remove it\0")
        c = requires.dll_checks(os.path.join(self.tmp, "clash.dll"))["conflicts"]
        self.assertEqual([d for d, _ in c], ["oldthing.dll"])

    def test_nexus_id_from_download_names(self):
        self.assertEqual(requires.nexus_id({"source": "/dl/JIP LN NVSE-58277-57-40-1700000000.7z"}), 58277)
        # the browser's name for a second download of the same file
        self.assertEqual(requires.nexus_id({"source": "/dl/ISControl-75417-2-3-1688602677(1).7z"}), 75417)
        self.assertEqual(requires.nexus_id({"source": "/dl/ISA 81933 5.4 2026-08-22T17-39Z Ge (2).zip"}), 81933)

    def test_filters(self):
        self.assertTrue(requires.WINDOWS_RUNTIME.search("Microsoft Visual C++ 2019 Redistributable"))
        self.assertTrue(requires._is_extender("xNVSE 6"))
        self.assertTrue(requires._is_extender("Fallout Script Extender"))
        self.assertTrue(requires._is_extender("FOSE"))
        self.assertTrue(requires._is_extender("xNVSE version 6.3.3 or higher"))
        self.assertTrue(requires._is_extender("xNVSE (NOT regular NVSE)"))
        self.assertFalse(requires._is_extender("JIP LN NVSE Plugin"))
        self.assertFalse(requires._is_extender("Fallout 3 Patch"))
        self.assertTrue(requires.CONDITIONAL.search("Only for the TTW version"))
        self.assertTrue(requires.CONDITIONAL.search("If you need a patch for ySI Sorting"))   # Novac Apartment Revised
        self.assertTrue(requires.CONDITIONAL.search("Soft requirement due to new normal texture being used"))
        self.assertTrue(requires.CONDITIONAL.search("Only required for FNV version."))   # Atmospheric Lighting Tweaks
        self.assertTrue(requires.CONDITIONAL.search("Only needed in Dead Money"))
        self.assertTrue(requires.CONDITIONAL.search("You'll need to download this mod if you plan on using the robobuddy ms. galtron patch"))   # TTW Perks Expanded
        self.assertTrue(requires.CONDITIONAL.search("Needed if you're using the DLC version"))
        self.assertTrue(requires.CONDITIONAL.search("If you intend to use the ESP"))
        self.assertFalse(requires.CONDITIONAL.search("Required for the updated star rotation."))
        self.assertFalse(requires.CONDITIONAL.search("The only fix for the crash"))

    def test_update_check(self):
        import io
        import types
        from folm_core import updates
        self.assertEqual(updates.upload_time("/dl/JIP LN NVSE-58277-57-40-1700000000.7z"), (1700000000, 2))
        self.assertEqual(updates.upload_time("/dl/Mod 123 1.0 2023-11-14T22-13Z ab12.zip"), (1699999980, 60))
        self.assertEqual(updates.upload_time("/dl/my own mod.zip"), (None, 0))

        files = {"m100": [{"name": "Main File", "version": "1.0", "category": "OLD_VERSION", "date": 1700000000},
                          {"name": "Main File", "version": "1.1", "category": "MAIN", "date": 1700500000},
                          {"name": "A Patch", "version": "2.0", "category": "OPTIONAL", "date": 1700600000}],
                 "m200": [{"name": "Gone", "version": "1", "category": "ARCHIVED", "date": 1600000000}],
                 "m300": [{"name": "Current", "version": "3", "category": "MAIN", "date": 1650000000}]}

        def opener(req, timeout=0):
            if "github" in req.full_url:
                return io.BytesIO(b'{"tag_name": "v99.0.0", "html_url": "https://example.invalid"}')
            return io.BytesIO(json.dumps({"data": files}).encode())
        mods = [{"name": "Old one", "source": "/dl/Main File-100-1-0-1700000000.7z"},
                {"name": "Archived", "source": "/dl/Gone-200-1-1600000000.zip"},
                {"name": "Up to date", "source": "/dl/Current-300-3-1650000000.7z"},
                {"name": "Hand made", "source": "/dl/mine.zip"}]
        m = types.SimpleNamespace(edition="courier", mods=lambda: mods)
        folm, ups = updates.check(m, log=lambda *a: None, opener=opener)
        self.assertEqual(folm[0], "99.0.0")
        self.assertEqual([(u["mod"], u["kind"], u["new"]) for u in ups],
                         [("Old one", "update", "Main File 1.1"), ("Archived", "old", "")])

        # the Updates window: every mod in a branch, each with a link
        mods += [{"name": "Renamed", "source": "/dl/Renamed-100.7z"},
                 {"name": "xNVSE 6.4.9", "source": "/dl/xnvse_6_4_9.7z"},
                 {"name": "TTW NVSE 3.3.3b", "source": "/dl/ttw nvse.7z"},
                 {"name": "Some Mod 2.1", "source": "/dl/somemod.zip"},
                 {"name": "Readius TTW Patch (FOLM)", "source": ""},
                 {"name": "Overwrite [Default]", "source": ""}]
        m.mod_plugins = lambda n: ["SomeMod.esp"] if n == "Some Mod 2.1" else []
        m.plugin_sources = lambda ps: {p: {"url": "https://example.invalid/somemod", "link": "Some page"}
                                       for p in ps}
        rows = {r["mod"]: r for r in updates.mod_status(m, opener=opener)}
        self.assertEqual({n: r["state"] for n, r in rows.items() if r["state"] != "unknown"},
                         {"Old one": "update", "Archived": "old", "Up to date": "current"})
        self.assertTrue(rows["Old one"]["url"].endswith("/mods/100?tab=files"))
        self.assertEqual(rows["Renamed"]["link"], "Files page")             # can't tell, still a link
        self.assertIn("renamed or repacked", rows["Renamed"]["why"])
        self.assertIn("github.com/xNVSE", rows["xNVSE 6.4.9"]["url"])
        self.assertIn("search?keyword=TTW%20NVSE", rows["TTW NVSE 3.3.3b"]["url"])   # not xNVSE's page
        self.assertEqual(rows["Some Mod 2.1"]["link"], "LOOT: Some page")
        self.assertEqual(rows["Hand made"]["link"], "Search Nexus")
        for n in ("Readius TTW Patch (FOLM)", "Overwrite [Default]"):
            self.assertEqual((rows[n]["url"], rows[n]["why"][:12]), ("", "made on this"))
        folm, ferr, rows2, merr = updates.check_all(m, opener=opener)
        self.assertEqual((folm[0], ferr, len(rows2), merr), ("99.0.0", None, len(rows), None))

    def test_update_check_finds_renamed_downloads(self):
        """A download whose name lost the upload time is matched by its exact size (saved at install, or the
        archive on disk), else by Nexus's own name for the file; two files of one size don't guess."""
        import io
        import types
        from folm_core import updates
        files = {"m100": [{"name": "Main", "version": "1.0", "category": "OLD_VERSION", "date": 1700000000,
                           "sizeInBytes": "5000", "uri": "Main-100-1-0.7z"},
                          {"name": "Main", "version": "1.1", "category": "MAIN", "date": 1700500000,
                           "sizeInBytes": "5100", "uri": "Main-100-1-1.7z"}],
                 "m200": [{"name": "Twin", "version": "1", "category": "MAIN", "date": 1600000000,
                           "sizeInBytes": "7", "uri": "a.7z"},
                          {"name": "Twin", "version": "2", "category": "MAIN", "date": 1600000001,
                           "sizeInBytes": "7", "uri": "b.7z"}]}
        opener = lambda req, timeout=0: io.BytesIO(json.dumps({"data": files}).encode())
        on_disk = os.path.join(self.tmp, "main copy-100.7z")
        with open(on_disk, "wb") as fh:
            fh.write(b"x" * 5100)
        mods = [{"name": "By saved size", "source": "/dl/renamed-100.7z", "source_size": 5000},
                {"name": "By disk size", "source": on_disk},
                {"name": "By Nexus name", "source": "/elsewhere/Main-100-1-0.7z"},
                {"name": "Twins", "source": "/dl/twin-200.7z", "source_size": 7}]
        m = types.SimpleNamespace(edition="courier", mods=lambda: mods)
        rows = {r["mod"]: r for r in updates.mod_status(m, opener=opener)}
        self.assertEqual({n: (r["state"], r["have"]) for n, r in rows.items()},
                         {"By saved size": ("update", "Main 1.0"), "By disk size": ("current", "Main 1.1"),
                          "By Nexus name": ("update", "Main 1.0"), "Twins": ("unknown", "")})
        ups = updates.mod_updates(m, opener=opener)
        self.assertEqual(sorted(u["mod"] for u in ups), ["By Nexus name", "By saved size"])

    def test_memory_gauge(self):
        from folm_core import crash, memwatch
        s = memwatch.parse("mem used=4081 commit=3600 reserve=481 free=14 largest=0 image=115 mapped=99 private=3866")
        self.assertEqual((s["used"], s["commit"], s["free"]), (4081, 3600, 14))
        self.assertIsNone(memwatch.parse("waiting"))
        self.assertEqual(memwatch.level(s), "warn")                       # 496 MB of room left
        self.assertEqual(memwatch.level(dict(s, commit=3900)), "critical")
        # measured on a healthy game: the heap reserves nearly everything up front, little is in use
        self.assertEqual(memwatch.level(dict(s, commit=1247, free=14, largest=0)), "ok")
        log = ("23:30:00 avail=2500 swapfree=10000 game=up game_ram=1500 used=4081 commit=1247 reserve=2834 "
               "free=14 largest=0 image=115 mapped=99 private=3866\n"
               "23:45:00 avail=2500 swapfree=10000 game=up game_ram=1900 used=4090 commit=3650 reserve=440 "
               "free=6 largest=0 image=115 mapped=300 private=3675\n")
        g = crash.memory_gauge(log)
        self.assertEqual((g["last_used"], g["last_room"]), (3650, 446))
        self.assertIn("Fullest: 3650 of 4096 MB in use", g["summary"])
        self.assertIsNone(crash.memory_gauge("23:30:00 avail=2500 swapfree=10000 game=up\n"))

    def test_crash_report_reads_the_crash_not_the_module_list(self):
        from folm_core import crash
        body = ("Exception C0000005 caught!\nCalltrace:\n0x00ED2C9E ==> EntryPoint+0x0 in falloutnv\n"
                "0x1234 ==> SomeMod.dll+0x10\nLISTING MODULE BASES ...\n"
                " - 0x7BF10000: C:\\windows\\system32\\ntdll.dll\n - 0x3BC80000: S:\\Data\\NVSE\\Plugins\\MCM.dll\n"
                "GAME CRASHED AT INSTRUCTION Base+0x00AD2C9E IN MODULE: S:\\Fallout New Vegas\\FalloutNV.exe\n")
        self.assertEqual(crash._named_in_crash(body), ["SomeMod.dll"])     # not MCM.dll from the listing

    def test_out_of_memory_from_nvhr_log(self):
        from folm_core import crash
        self.write("game/hr.log", "[23:25:20] - <sheap_get_thread_local> new sheap\n")
        self.assertFalse(crash._out_of_memory(os.path.join(self.tmp, "game"), 0, []))
        self.write("game/hr.log", "[23:25:20] - new sheap\n[00:29:33] - <hr_malloc> returned NULL\n")
        self.assertTrue(crash._out_of_memory(os.path.join(self.tmp, "game"), 0, []))
        self.assertFalse(crash._out_of_memory(os.path.join(self.tmp, "game"), time.time() + 60, []))  # older log
        self.assertTrue(crash._out_of_memory(self.tmp, 0, ["EXCEPTION_OUT_OF_MEMORY"]))

    def test_second_wind_heap_log(self):
        from folm_core import crash
        game = os.path.join(self.tmp, "game")
        self.assertEqual(crash.heap_log(game, 0), (None, None))
        self.write("game/secondwind-heap.log", "\n".join([
            "19:05:09 Second Wind measuring NVHR (NVHR 4.3 + counters). One line a minute:",
            "19:06:09 min=1 pools=300/320/1184 dheap=200/368 big=40(2) bigfail=0 poolsfull=0 va_free=60 largest=15.0",
            "19:10:09   pool    8 B: in use     1.0 MB, committed    2.0 of   32 MB (full 0 times)",
            "20:04:00 min=59 pools=900/950/1184 dheap=360/368 big=85(1) bigfail=0 poolsfull=1 va_free=40 largest=3.0",
            "20:04:44 FAILED alloc of 85.3 MB (89443584 bytes): largest free gap 3.0 MB, free in total 40.0 MB",
        ]) + "\n")
        finding, evidence = crash.heap_log(game, 0)
        self.assertIn("85.3 MB in one piece", finding)
        self.assertIn("3.0 MB", finding)
        self.assertIn("FAILED alloc", evidence)
        self.assertIn("pool    8 B", evidence)
        self.assertIn("min=59", evidence)
        self.assertEqual(crash.heap_log(game, time.time() + 60), (None, None))    # an older log: not this session
        # v3: the reserve caught the big requests; the map of who holds the 4 GB is evidence
        self.write("game/secondwind-heap.log", "\n".join([
            "07:24:55 Second Wind NVHR v3 (NVHR 4.3 + counters, right-sized pools, reserve for big requests).",
            "08:20:00 RESERVE: no 85.3 MB gap left in the 4 GB (largest 2.0 MB), so it came from Second Wind's reserve",
            "08:20:00 map (first use of the reserve): who holds the 4 GB, MB held (committed) in how many allocations:",
            "08:20:00   pools       736 (  252) in 34",
            "08:20:00   big: 0x12340000   64.0 MB (  10.0 committed) mapped d3d9.dll",
            "08:21:00 min=56 pools=200/252/736 dheap=110/320 big=0(0) bigfail=0 poolsfull=0 va_free=20 largest=2.0",
        ]) + "\n")
        finding, evidence = crash.heap_log(game, 0)
        self.assertIn("reserve caught 1", finding)
        self.assertIn("RESERVE:", evidence)
        self.assertIn("mapped d3d9.dll", evidence)
        self.assertNotIn("  pools       736", evidence.split("map (")[0])             # not taken for a pool line
        # v4: blocks given back, the map's timing, and the game quitting normally
        self.write("game/secondwind-heap.log", "\n".join([
            "10:30:46 Second Wind NVHR v4 (NVHR 4.3 + counters, right-sized pools, reserve for big requests).",
            "11:25:11 RESERVE: no 85.3 MB gap left in the 4 GB (largest 40.0 MB), so it came from Second Wind's reserve",
            "11:26:00 GAVE BACK: 3 empty dheap block(s), 48 MB, to Windows (empty for a minute)",
            "11:30:00 map (every 30 minutes): who holds the 4 GB, MB held (committed) in how many allocations:",
            "11:30:00   pools       736 (  252) in 34",
            "11:30:00   (the map took 4.2 ms)",
            "11:51:51 min=81 pools=206/266/736 dheap=115/272 big=0(0) bigfail=0 largest=410.3 bigtotal=14/12/8 "
            "gaveback=3 took=1.1ms",
            "11:52:10 game exited after 81 min",
        ]) + "\n")
        finding, evidence = crash.heap_log(game, 0)
        self.assertIn("quit normally", finding)
        self.assertIn("GAVE BACK", evidence)
        self.assertIn("map took", evidence)
        self.assertIn("game exited after 81 min", evidence)

    def _nexus_check(self, reqs, extra_mods=()):
        """requires.check for one Nexus mod (id 88898) whose page lists `reqs`; returns what's needed."""
        import types
        from unittest import mock
        os.makedirs(os.path.join(self.tmp, "game", "Data"), exist_ok=True)
        mods = [{"name": "High Priority LOD", "enabled": True, "source": "/dl/High Priority LOD-88898-1-0-1700000000.7z"},
                *extra_mods]
        m = types.SimpleNamespace(edition="courier", mods=lambda: mods, mods_dir=os.path.join(self.tmp, "mods"),
                                  data_dir=os.path.join(self.tmp, "game", "Data"), manifest=os.path.join(self.tmp, "none"),
                                  data={"game_dir": os.path.join(self.tmp, "game")})
        reqs = [{"mod_id": r[0], "name": r[1], "external": r[0] is None, "url": "", "notes": r[2]} for r in reqs]
        with mock.patch.object(requires, "nexus_requirements", return_value={88898: reqs}):
            return [r["needs"] for r in requires.check(m, online=False) if r["severity"] in ("error", "warn")]

    def test_tools_and_guides_are_not_play_requirements(self):
        reqs = [(58562, "FNVLODGen", ""), (None, "xLODGen", ""), (78835, "Global Imposter Region - GECK addons", ""),
                (None, "LOD install via the Viva New Vegas LOD Guide", ""), (74295, "NVMIM", "Flags a mesh"),
                (97376, "Curated Rock LOD", "Soft requirement"), (12345, "Real Requirement", "")]
        self.assertEqual(self._nexus_check(reqs), ["FNVLODGen", "xLODGen", "Real Requirement"])   # no LOD made yet
        self.assertEqual(self._nexus_check(reqs, [{"name": "Generated LOD", "enabled": True}]), ["Real Requirement"])

    def test_requirement_marked_not_needed_is_not_named(self):
        """The player knows their setup doesn't need it: marked per mod, the checks stop naming it."""
        reqs = [(12345, "Real Requirement", ""), (23456, "Other Mod", "")]
        mods = [{"name": "High Priority LOD", "enabled": True,
                 "source": "/dl/High Priority LOD-88898-1-0-1700000000.7z", "not_needed": ["real requirement!"]}]
        import types
        from unittest import mock
        m = types.SimpleNamespace(edition="courier", mods=lambda: mods, mods_dir=os.path.join(self.tmp, "mods"),
                                  data_dir=os.path.join(self.tmp, "game", "Data"), manifest=os.path.join(self.tmp, "none"),
                                  data={"game_dir": os.path.join(self.tmp, "game")})
        os.makedirs(m.data_dir, exist_ok=True)
        reqs = [{"mod_id": r[0], "name": r[1], "external": False, "url": "", "notes": r[2]} for r in reqs]
        with mock.patch.object(requires, "nexus_requirements", return_value={88898: reqs}):
            self.assertEqual([r["needs"] for r in requires.check(m, online=False)], ["Other Mod"])


# ------------------------------------------------------------------ setup check and archives

class SetupAndArchives(Temp):
    def test_report_shape(self):
        items = [{"tools": ("7z",), "why": "unpacking", "required": True, "package": "p7zip-full"}]
        lines = setupcheck.report(items)
        self.assertTrue(lines[0].startswith("✖ 7z (needed)"))
        self.assertEqual(setupcheck.report([]), [])

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_extract_zip(self):
        from folm_core import archive
        z = os.path.join(self.tmp, "m.zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("Data/Test.esp", b"hi")
        out = os.path.join(self.tmp, "out")
        archive.extract(z, out)
        self.assertTrue(os.path.exists(os.path.join(out, "Data", "Test.esp")))


class InstallerKinds(Temp):
    """BAIN, Windows tools and other games' mods, through the Manager with a fake game."""

    def setUp(self):
        super().setUp()
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"                          # no Nexus lookups from tests
        from folm_core.manager import Manager
        self.game = os.path.join(self.tmp, "game")
        os.makedirs(os.path.join(self.game, "Data"))
        self.m = Manager("wanderer")
        self.m.init(game_dir=self.game, prefix=os.path.join(self.tmp, "pfx"))

    def tearDown(self):
        os.environ.pop("FOLM_HOME", None)
        os.environ.pop("FOLM_OFFLINE", None)
        super().tearDown()

    def zip(self, name, files):
        z = os.path.join(self.tmp, name)
        with zipfile.ZipFile(z, "w") as zf:
            for rel, data in files.items():
                zf.writestr(rel, data)
        return z

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_detect_kinds(self):
        from folm_core import detect
        self.assertEqual(detect.detect(self.zip("t.zip", {"Patcher.exe": "MZ", "patch/a.xd3": "x"}))["type"],
                         "exe-installer")
        bain = self.zip("b.zip", {"00 Core/A.esp": "a", "10 Extra/B.esp": "b"})
        self.assertEqual(detect.detect(bain)["type"], "bain")

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_race_menu_presets_install(self):
        """A pack of presets for Character Preset Menu is a Data folder of its own (mahPresetFemale, 2026-11-28)."""
        from folm_core import detect
        z = self.zip("presets.zip", {"RaceMenuPresets/rosa.preset": "x", "RaceMenuPresets/panam.preset": "y"})
        self.assertEqual(detect.detect(z)["type"], "data")
        name, r = self.m.install(z, "Presets")
        self.assertTrue(os.path.exists(os.path.join(self.m.mods_dir, "Presets", "RaceMenuPresets", "rosa.preset")))

    def test_optional_folders_are_left_out(self):
        """Vegas Shaders ships 'Optional - ...' folders beside its real files: they don't go into Data.
        OptionalMods is a real Data folder and stays."""
        z = self.zip("shaders.zip", {"Shaders/a.pso": "x", "Optional - Author's settings/x.ini": "y",
                                     "OptionalMods/m.esp": "m"})
        name, r = self.m.install(z, "Shaders")
        d = os.path.join(self.m.mods_dir, "Shaders")
        self.assertEqual(sorted(os.listdir(d)), ["OptionalMods", "Shaders"])
        self.assertTrue(any("Optional - Author's settings" in w for w in r["warnings"]))

    def test_second_data_folder_inside_data_is_left_out(self):
        """Delilah's archive: Data/ and an older Data/data/ copy. Only the top one is installed."""
        z = self.zip("delilah.zip", {"Data/Delilah.esp": "new", "Data/data/Delilah.esp": "old"})
        name, r = self.m.install(z, "Delilah")
        self.assertEqual(os.listdir(os.path.join(self.m.mods_dir, "Delilah")), ["Delilah.esp"])
        self.assertTrue(any("second data/" in w for w in r["warnings"]))

    def test_bare_plugin_installs_as_a_mod(self):
        """Some sites offer an update as just the .esp: it installs as a mod of its own."""
        esp = os.path.join(self.tmp, "Quest Mod.esp")
        with open(esp, "wb") as fh:
            fh.write(b"TES4")
        name, r = self.m.install(esp, "Quest Mod update")
        self.assertEqual(name, "Quest Mod update")
        self.assertTrue(os.path.isfile(os.path.join(self.m.mods_dir, "Quest Mod update", "Quest Mod.esp")))
        self.assertTrue(self.m.mod("Quest Mod update")["enabled"])

    def test_fose_counts_as_installed(self):
        from folm_core import requires
        self.assertFalse(requires._has_xnvse(self.m))
        os.makedirs(os.path.join(self.m.mods_dir, "FOSE", "_root"))
        open(os.path.join(self.m.mods_dir, "FOSE", "_root", "fose_loader.exe"), "w").close()
        self.m.add_folder("FOSE")
        self.assertTrue(requires._has_xnvse(self.m))                 # enabled, not deployed yet

    def test_new_version_by_name_updates_in_place(self):
        from folm_core.manager import Manager
        self.assertEqual(Manager.version_stem("Second Wind NVHR v3.zip"), "second wind nvhr")
        self.assertEqual(Manager.version_stem("Stewie Tweaks 10.05b"), "stewie tweaks")
        self.assertEqual(Manager.version_stem("Stewie Tweaks INI-23561-10-0-1700000000.7z"), "stewie tweaks ini")
        self.assertNotEqual(Manager.version_stem("Pack Part 1 of 2"), Manager.version_stem("Pack Part 2 of 2"))
        self.m.install(self.zip("Other.zip", {"Data/o.esp": "o"}), "Other")
        self.m.install(self.zip("My Mod v2.zip", {"Data/a.esp": "v2"}), "My Mod v2")
        self.m.install(self.zip("Last.zip", {"Data/z.esp": "z"}), "Last")
        self.m.set_enabled("My Mod v2", False)
        v3 = self.zip("My Mod v3.zip", {"Data/a.esp": "v3"})
        self.assertEqual([(k, x["name"]) for k, _, x in self.m.find_duplicates(v3, "My Mod v3")],
                         [("version", "My Mod v2")])
        self.m.install(v3, "My Mod v3")                   # default choice: Update, in place, new name
        names = [x["name"] for x in self.m.mods()]
        self.assertEqual(names, ["Other", "My Mod v3", "Last"])
        self.assertFalse(self.m.mod("My Mod v3")["enabled"])   # its on/off state is kept
        self.assertFalse(os.path.exists(os.path.join(self.m.mods_dir, "My Mod v2")))
        with open(os.path.join(self.m.mods_dir, "My Mod v3", "a.esp")) as fh:
            self.assertEqual(fh.read(), "v3")
        self.assertEqual(self.m.find_duplicates(self.zip("Unrelated 2.0.zip", {"Data/u.esp": "u"}), "Unrelated"), [])

    def test_update_keeps_its_name_when_the_new_one_is_taken(self):
        self.m.install(self.zip("My Mod v2.zip", {"Data/a.esp": "v2"}), "My Mod v2")
        os.makedirs(os.path.join(self.m.mods_dir, "My Mod v3"))      # the folder name is already taken
        said = []
        self.m.install(self.zip("My Mod v3.zip", {"Data/a.esp": "v3"}), "My Mod v3", log=said.append)
        self.assertEqual([x["name"] for x in self.m.mods()], ["My Mod v2"])
        with open(os.path.join(self.m.mods_dir, "My Mod v2", "a.esp")) as fh:
            self.assertEqual(fh.read(), "v3")
        self.assertTrue(any("kept the name" in x for x in said))

    def test_renaming_a_deployed_mod_keeps_undeploy_clean(self):
        """The folder rename and the deploy record change together: undeploy still removes the mod's
        files instead of keeping them in the game as the user's own."""
        self.m.install(self.zip("Old.zip", {"Data/old.esp": "x"}), "Old Name")
        self.m.deploy(log=lambda *a: None)
        self.m.rename_mod("Old Name", "New Name")
        self.assertEqual([x["name"] for x in self.m.mods()], ["New Name"])
        data = os.path.join(self.m.data["game_dir"], "Data")
        self.assertTrue(os.path.exists(os.path.join(data, "old.esp")))
        self.m.undeploy(log=lambda *a: None)
        self.assertFalse(os.path.exists(os.path.join(data, "old.esp")))
        self.assertEqual(self.m.overwrite_count(), 0)

    def test_update_of_a_deployed_mod_reaches_the_game(self):
        """Updating a deployed mod, then deploying: the game gets the new files, and the old version's
        hard links aren't caught into Overwrite (where they'd win over the update)."""
        self.m.install(self.zip("Heap v3.zip", {"Data/NVHR/x.dll": "v3", "Data/NVHR/old.txt": "o"}), "Heap v3")
        self.m.deploy(log=lambda *a: None)
        game_dll = os.path.join(self.game, "Data", "NVHR", "x.dll")
        with open(game_dll) as fh:
            self.assertEqual(fh.read(), "v3")
        self.m.install(self.zip("Heap v4.zip", {"Data/NVHR/x.dll": "v4", "Data/NVHR/new.ini": "n"}), "Heap v4")
        self.assertFalse(os.path.exists(game_dll))           # the old version's link is out of the game
        self.m.deploy(log=lambda *a: None)
        with open(game_dll) as fh:
            self.assertEqual(fh.read(), "v4")
        self.assertTrue(os.path.exists(os.path.join(self.game, "Data", "NVHR", "new.ini")))
        self.assertFalse(os.path.exists(os.path.join(self.game, "Data", "NVHR", "old.txt")))
        ow = self.m.overwrite_dir
        caught = [f for _, _, fs in os.walk(ow) for f in fs] if os.path.isdir(ow) else []
        self.assertEqual(caught, [])

    def test_rebuilt_mod_is_not_caught_into_overwrite(self):
        """A build script writes a new file into a deployed mod's folder (CoreOut rebuilt): the game's copy is
        the old build, untouched by the game. Deploying again must not catch it into Overwrite, where it
        would beat every later build. A file a tool really replaced in the game folder is still caught."""
        with open(os.path.join(self.game, "Data", "Fallout3.esm"), "w") as fh:     # a real Data is never empty
            fh.write("game")
        self.m.install(self.zip("Built.zip", {"Data/Built.esp": "build 1", "Data/cfg.ini": "a=1"}), "Built")
        self.m.deploy(log=lambda *a: None)
        mod = os.path.join(self.m.mods_dir, "Built")
        tmp = os.path.join(mod, "Built.esp.new")             # how builders write: new file, then rename
        with open(tmp, "w") as fh:
            fh.write("build 2")
        os.replace(tmp, os.path.join(mod, "Built.esp"))
        game_ini = os.path.join(self.game, "Data", "cfg.ini")
        os.remove(game_ini)                                   # a tool saving its settings: a new file
        with open(game_ini, "w") as fh:
            fh.write("a=2")
        self.m.deploy(log=lambda *a: None)
        with open(os.path.join(self.game, "Data", "Built.esp")) as fh:
            self.assertEqual(fh.read(), "build 2")
        ow = self.m.overwrite_dir
        caught = sorted(f for _, _, fs in os.walk(ow) for f in fs) if os.path.isdir(ow) else []
        self.assertEqual(caught, ["cfg.ini"])

    def test_overwrite_copies_of_mod_files(self):
        """Overwrite always wins. An identical copy of a mod's file is set aside at deploy (it'd beat the
        mod's next version); an older copy is named by Health and set aside on request (deployed or not);
        an edit made after the mod's file stays. Nothing is deleted."""
        from folm_core import health
        with open(os.path.join(self.game, "Data", "Fallout3.esm"), "w") as fh:
            fh.write("game")
        self.m.install(self.zip("Mod.zip", {"Data/a.esp": "v2", "Data/b.ini": "same", "Data/c.ini": "x=1"}), "Mod")
        ow = self.m.overwrite_dir
        os.makedirs(ow, exist_ok=True)
        for rel, text, age in (("a.esp", "v1", 86400), ("b.ini", "same", 0), ("c.ini", "x=2", -60)):
            p = os.path.join(ow, rel)
            with open(p, "w") as fh:
                fh.write(text)
            t = os.path.getmtime(os.path.join(self.m.mods_dir, "Mod", rel)) - age
            os.utime(p, (t, t))
        self.assertEqual({x["path"]: (x["mod"], x["kind"]) for x in self.m.overwrite_shadows()},
                         {"a.esp": ("Mod", "older"), "b.ini": ("Mod", "same"), "c.ini": ("Mod", "newer")})
        warn = health._overwrite_old(self.m)
        self.assertEqual(len(warn), 1)
        self.assertIn("Mod (1)", warn[0]["text"])

        said = []
        self.m.deploy(log=said.append)
        self.assertFalse(os.path.exists(os.path.join(ow, "b.ini")))               # identical: set aside
        self.assertTrue(any("set aside 1 identical" in x for x in said))
        game = os.path.join(self.game, "Data")
        with open(os.path.join(game, "a.esp")) as fh:
            self.assertEqual(fh.read(), "v1")                                        # the stale copy still wins

        self.assertEqual(self.m.set_aside_overwrite(log=lambda *a: None), 1)         # deployed: redeploys itself
        self.assertTrue(self.m.deployed)
        with open(os.path.join(game, "a.esp")) as fh:
            self.assertEqual(fh.read(), "v2")
        with open(os.path.join(game, "c.ini")) as fh:
            self.assertEqual(fh.read(), "x=2")                                       # the later edit stays
        kept = sorted(os.path.relpath(os.path.join(d, f), os.path.join(self.m.dir, "backups", "overwrite set aside"))
                      .split(os.sep, 1)[1] for d, _, fs in os.walk(os.path.join(self.m.dir, "backups",
                                                                               "overwrite set aside")) for f in fs)
        self.assertEqual(kept, ["a.esp", "b.ini"])
        self.assertEqual(health._overwrite_old(self.m), [])

    def test_shared_files_say_whose_skeleton_and_body_win(self):
        """Health names which mod's skeleton/body wins over which; facts only, never a warning. Overwrite's
        identical copy of a mod's file counts as that mod's."""
        from folm_core import health
        sk, sk1 = "meshes/characters/_male/skeleton.nif", "meshes/characters/_1stperson/skeleton.nif"
        body = "meshes/characters/_male/femaleupperbody.nif"
        self.m.install(self.zip("A.zip", {f"Data/{sk}": "a", f"Data/{sk1}": "a"}), "Anims")
        self.m.install(self.zip("S.zip", {f"Data/{sk}": "s", f"Data/{sk1}": "s"}), "Skeleton")
        self.m.install(self.zip("B.zip", {f"Data/{body}": "b"}), "Body")
        self.assertEqual([f["text"] for f in health._shared_files(self.m)],      # the body has no rival yet
                         ["Skeleton (skeleton.nif, 1st-person skeleton.nif) comes from Skeleton, over Anims."])
        self.m.install(self.zip("C.zip", {f"Data/{body}": "c"}), "Body 2")
        os.makedirs(os.path.join(self.m.overwrite_dir, os.path.dirname(body)))
        with open(os.path.join(self.m.overwrite_dir, body), "w") as fh:
            fh.write("c")
        t = os.path.getmtime(os.path.join(self.m.mods_dir, "Body 2", body))
        os.utime(os.path.join(self.m.overwrite_dir, body), (t, t))
        found = health._shared_files(self.m)
        self.assertEqual({f["status"] for f in found}, {"info"})
        self.assertEqual([f["text"] for f in found],
                         ["Skeleton (skeleton.nif, 1st-person skeleton.nif) comes from Skeleton, over Anims.",
                          "Body (femaleupperbody.nif) comes from Body 2, over Body."])

    def test_every_health_area_is_shown(self):
        """The window and 'folm.py health' print only the areas in AREAS: a finding in any other is never seen."""
        from folm_core import health
        src = open(os.path.join(os.path.dirname(health.__file__), "health.py")).read()
        used = set(re.findall(r'_f\((?:"\w+"|"\w+" if [^,]+|\w+),\s*"([^"]+)"', src))
        self.assertTrue(used)
        self.assertEqual(used - set(health.AREAS), set())

    def test_every_command_has_a_parser(self):
        """A command in the dispatch table without its subparser can't be run (health was lost that way)."""
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "folm.py")).read()
        table = re.search(r'\{"init": cmd_init.*?\}', src, re.S)
        self.assertIsNotNone(table)
        cmds = set(re.findall(r'"([\w-]+)": cmd_', table.group(0)))
        parsed = set(re.findall(r'add_parser\(\s*"([\w-]+)"', src))
        for loop in re.findall(r'for c in \(([^)]*)\):\s*\n\s*(?:\w+ = )?sub\.add_parser\(c', src):
            parsed |= set(re.findall(r'"([\w-]+)"', loop))
        self.assertEqual(cmds - parsed, set())

    def test_move_plugin(self):
        from folm_core.plugins import write_test_plugin
        data = self.m.data_dir
        os.makedirs(data, exist_ok=True)
        for n in ("FalloutNV.esm", "A.esp", "B.esp", "C.esp", "W.esp"):
            write_test_plugin(os.path.join(data, n), masters=[] if n.endswith(".esm") else ["FalloutNV.esm"])
        names = lambda: [r[0] for r in self.m.plugin_order()[0] if r[0] != "FalloutNV.esm"]
        self.assertEqual(names(), ["A.esp", "B.esp", "C.esp", "W.esp"])
        self.m.move_plugin("W.esp", "end")
        self.m.move_plugin("A.esp", "end")
        self.assertEqual(names(), ["B.esp", "C.esp", "W.esp", "A.esp"])
        self.m.move_plugin("A.esp", "earlier")                # among the end ones: A before W
        self.assertEqual(names(), ["B.esp", "C.esp", "A.esp", "W.esp"])
        self.m.move_plugin("C.esp", "earlier")
        self.assertEqual(names(), ["C.esp", "B.esp", "A.esp", "W.esp"])
        write_test_plugin(os.path.join(data, "AA New.esp"), masters=["FalloutNV.esm"])
        self.assertEqual(names()[-2:], ["A.esp", "W.esp"])     # a new plugin doesn't go after the end ones
        snap = self.m.snapshot()
        self.m.move_plugin("W.esp", "auto")
        self.assertNotIn("W.esp", self.m.cur["plugin_last"])
        self.m.restore(snap)                                   # undo puts it back at the end
        self.assertEqual(names()[-1], "W.esp")

    def test_undo_snapshot_and_restore(self):
        for n in ("A", "B", "C"):
            self.m.install(self.zip(f"{n}.zip", {f"Data/{n}.esp": n}), n)
        snap = self.m.snapshot()
        self.m.set_enabled("B", False)
        self.m.reorder(["C", "A", "B"])
        self.m.remove("A")
        after = self.m.restore(snap)
        self.assertEqual([(x["name"], x["enabled"]) for x in self.m.mods()], [("A", True), ("B", True), ("C", True)])
        self.m.restore(after)                              # redo
        self.assertEqual([x["name"] for x in self.m.mods()], ["C", "B"])
        self.m.create_profile("Other")
        self.m.switch_profile("Other")
        from folm_core.manager import FolmError
        with self.assertRaises(FolmError):
            self.m.restore(snap)                          # made in another profile

    def test_saves_follow_the_games_ini(self):
        ini_dir = self.m.ini_dir()
        os.makedirs(ini_dir, exist_ok=True)
        with open(os.path.join(ini_dir, "Fallout.ini"), "w") as fh:
            fh.write("[General]\r\nSLocalSavePath=Saves\\Profile A\\\r\n")
        self.assertTrue(self.m.save_dir().endswith(os.path.join("Saves", "Profile A")))
        with open(os.path.join(ini_dir, "FalloutPrefs.ini"), "w") as fh:     # read after Fallout.ini: wins
            fh.write("[General]\r\nSLocalSavePath=Saves\\\r\n")
        self.assertEqual(self.m.save_dir(), os.path.join(ini_dir, "Saves"))
        saves = os.path.join(ini_dir, "Saves")
        os.makedirs(saves, exist_ok=True)
        plugins = [b"FalloutNV.esm", b"Gone.esp"]
        body = bytes([len(plugins)]) + b"|" + b"".join(len(p).to_bytes(2, "little") + b"|" + p + b"|" for p in plugins)
        with open(os.path.join(saves, "Save 1.fos"), "wb") as fh:
            fh.write(b"FO3SAVEGAME" + b"\0" * 400 + body + b"\0" * 100)
        rows = self.m.saves_overview(active=["FalloutNV.esm"])
        self.assertEqual([(r["name"], r["missing"]) for r in rows], [("Save 1.fos", ["Gone.esp"])])

    def test_saves_are_checked_against_the_selected_profile(self):
        for n in ("Big", "Small"):
            self.m.install(self.zip(f"{n}.zip", {f"Data/{n}.esp": n}), n)
        self.m.create_profile("Lean", copy_from="Default")
        self.m.switch_profile("Lean")
        self.m.set_enabled("Big", False)
        self.m.set_enabled("Small", True)
        ini_dir = self.m.ini_dir()
        saves = os.path.join(ini_dir, "Saves")
        os.makedirs(saves, exist_ok=True)
        plugins = [b"Big.esp", b"Small.esp"]
        body = bytes([len(plugins)]) + b"|" + b"".join(len(p).to_bytes(2, "little") + b"|" + p + b"|" for p in plugins)
        with open(os.path.join(saves, "Save 2.fos"), "wb") as fh:
            fh.write(b"FO3SAVEGAME" + b"\0" * 400 + body)
        self.assertEqual(self.m.save_dir(), saves)                   # one Saves folder for every profile
        r = self.m.saves_overview()[0]
        self.assertEqual((r["missing"], r["fits"]), (["Big.esp"], ["Default"]))   # red here, fits Default
        self.m.set_enabled("Big", True)                              # not deployed yet: already green
        r = self.m.saves_overview()[0]
        self.assertEqual((r["missing"], r["fits"]), ([], []))
        self.assertNotIn("profile_saves", self.m.SETTINGS)

    def test_plugin_sources(self):
        os.environ["FOLM_OFFLINE"] = "1"
        self.m.install(self.zip("Cool Mod-12345-1-0-1700000000.zip", {"Data/Cool.esp": "c"}), "Cool Mod")
        hdr = Record(b"TES4", 1, 0, 0, 15, 0, build_subrecords([                   # the game's own master
            Subrecord(b"HEDR", struct.pack("<fII", 0.94, 0, 0x800))]))
        Plugin(hdr, [], name="Fallout3.esm").save(os.path.join(self.m.data_dir, "Fallout3.esm"))
        r = self.m.plugin_sources(["Fallout3.esm", "Cool.esp", "NevadaSkies.esm"])
        self.assertEqual((r["Fallout3.esm"]["url"], r["Fallout3.esm"]["link"]), (None, "comes with the game"))
        self.assertEqual(r["Cool.esp"]["mod"], "Cool Mod")
        self.assertTrue(r["Cool.esp"]["url"].endswith("/mods/12345"))
        self.assertIsNone(r["NevadaSkies.esm"]["mod"])
        self.assertIn("search?keyword=Nevada%20Skies", r["NevadaSkies.esm"]["url"])

    def test_new_downloads(self):
        from folm_core import appprefs
        dl = os.path.join(self.tmp, "dl")
        os.makedirs(dl)
        for n in ("Old.7z", "notes.txt"):
            open(os.path.join(dl, n), "w").close()
        seen = set()
        self.assertEqual(appprefs.new_mod_files([dl], seen), [os.path.join(dl, "Old.7z")])
        for n in ("New Mod-1-0.zip", "Big.7z.part", "Half.zip.crdownload"):
            open(os.path.join(dl, n), "w").close()
        self.assertEqual(appprefs.new_mod_files([dl], seen), [os.path.join(dl, "New Mod-1-0.zip")])
        self.assertEqual(appprefs.new_mod_files([dl], seen), [])
        home = os.environ["FOLM_HOME"]
        self.assertTrue(appprefs.get(home, "watch_downloads"))
        appprefs.set(home, "watch_downloads", False)
        self.assertFalse(appprefs.get(home, "watch_downloads"))

    def _xedit_setup(self):
        os.makedirs(os.path.join(self.m.mods_dir, "Cool Mod"))
        self.src = os.path.join(self.m.mods_dir, "Cool Mod", "Cool.esp")
        with open(self.src, "w") as fh:
            fh.write("original mod plugin")
        os.utime(self.src, (1500000000, 1500000000))                       # a Fallout 3 load-order date
        self.m.add_folder("Cool Mod")
        self.esm = os.path.join(self.game, "Data", "Anchorage.esm")
        with open(self.esm, "w") as fh:
            fh.write("vanilla")
        self.m.deploy()
        self.dep = os.path.join(self.game, "Data", "Cool.esp")
        self.assertTrue(os.path.samefile(self.dep, self.src))                 # deployed as a hard link

    def test_xedit_cannot_touch_mods_or_game(self):
        self._xedit_setup()

        def bad_xedit(out):
            self.assertFalse(os.path.samefile(self.dep, self.src))            # it only sees a copy
            self.assertEqual(int(os.path.getmtime(self.dep)), 1500000000)      # with the same date
            with open(self.dep, "r+") as fh:                                  # writes INTO the file
                fh.write("EDITED")
            with open(self.esm, "w") as fh:                                   # and into a game file
                fh.write("cleaned")
            open(os.path.join(self.game, "Data", "Cool.esp.save.2026_11_18"), "w").close()   # half-saved
        got = self.m.run_tool("xedit", runner=bad_xedit)
        with open(self.src) as fh:
            self.assertEqual(fh.read(), "original mod plugin")                # the mod's own file: untouched
        d = os.path.join(self.m.mods_dir, got)
        self.assertEqual(sorted(os.listdir(d)), ["Anchorage.esm", "Cool.esp"])  # no half-saved file
        with open(os.path.join(d, "Cool.esp")) as fh:
            self.assertTrue(fh.read().startswith("EDITED"))
        self.assertEqual(self.m.cur["mods"][-1]["name"], got)                   # last: its edits win
        self.m.undeploy()
        with open(self.esm) as fh:
            self.assertEqual(fh.read(), "vanilla")                             # game file back
        self.m.deploy()
        self.m.set_enabled(got, False)
        self.m.deploy()
        with open(self.dep) as fh:
            self.assertEqual(fh.read(), "original mod plugin")                # turning it off undoes it
        self.assertEqual(self.m.stale_tool_output(), [])
        self.m.set_enabled(got, True)
        with open(self.src, "w") as fh:                                       # the mod gets updated
            fh.write("version 2 of the mod")
        self.assertEqual(self.m.stale_tool_output(), [(got, "Cool.esp", "Cool Mod")])
        self.assertTrue(any("older version of 'Cool Mod'" in t for _s, t in self.m.preflight()))

    def test_xedit_interrupted_is_finished_later(self):
        from folm_core.manager import Manager
        self._xedit_setup()
        target = os.path.join(self.m.mods_dir, "xEdit output")
        self.m._begin_tool_session(target)                                   # FOLM crashes mid-run:
        with open(self.dep, "r+") as fh:
            fh.write("EDITED")
        tmp = self.esm + ".tmp"
        with open(tmp, "w") as fh:
            fh.write("cleaned")
        os.replace(tmp, self.esm)
        m2 = Manager("wanderer")                                              # next start
        m2.deploy()
        with open(self.src) as fh:
            self.assertEqual(fh.read(), "original mod plugin")
        self.assertIn("xEdit output", [x["name"] for x in m2.mods()])
        with open(os.path.join(target, "Anchorage.esm")) as fh:
            self.assertEqual(fh.read(), "cleaned")
        m2.undeploy()
        with open(self.esm) as fh:
            self.assertEqual(fh.read(), "vanilla")

    def test_xedit_keeps_earlier_work_and_cleans(self):
        self._xedit_setup()

        def edit(text):
            def run(out):
                with open(self.dep, "w") as fh:
                    fh.write(text)
            return run
        self.m.run_tool("xedit", runner=edit("first edit"))
        self.m.run_tool("xedit", runner=edit("second edit"))
        hist = self.m._tool_history_dir(os.path.join(self.m.mods_dir, "xEdit output"))
        runs = sorted(os.listdir(hist))
        with open(os.path.join(hist, runs[-1], "Cool.esp")) as fh:
            self.assertEqual(fh.read(), "first edit")                          # the earlier version is kept
        from folm_core.manager import FolmError
        with self.assertRaises(FolmError):
            self.m.clean_plugin("Fallout3.esm", runner=lambda out: None)       # never the main file
        self.assertIsNone(self.m.clean_plugin("Cool.esp", runner=lambda out: None) and None)

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_tools_tab(self):
        from folm_core import detect, tools
        st = {t["id"]: t for t in self.m.tools_status()}
        self.assertEqual(set(st), {"geck", "xedit", "xlodgen"})
        self.assertFalse(any(t["exe"] for t in st.values()))                       # all greyed out
        geck = os.path.join(self.game, "Fallout3 - Garden of Eden Creation Kit.exe")
        open(geck, "w").close()
        self.assertTrue(self.m.tools_status()[0]["exe"])                            # FO3's GECK name
        os.remove(geck)                                                             # (not part of the fake game)
        z = self.zip("xEdit 4.1.5-164-4-1-5.7z.zip", {"xEdit/xEdit.exe": "MZ", "xEdit/FO3Edit.exe": "MZ",
                                                      "xEdit/Edit Scripts/a.pas": "x"})
        self.assertEqual(detect.detect(z)["type"], "tool")
        name, r = self.m.install(z, "ignored")
        self.assertEqual(r["type"], "tool")
        exe = {t["id"]: t for t in self.m.tools_status()}["xedit"]["exe"]
        self.assertEqual(os.path.basename(exe), "FO3Edit.exe")                      # this game's own name first
        self.assertEqual(self.m.mods(), [])                                         # not a mod
        self.assertEqual(tools.args_for("xedit", "wanderer", "/g/Data")[0], "-fo3")
        self.assertEqual(tools.args_for("xlodgen", "courier", "/g/Data", "/o")[2], "-o:Z:\\o\\")

        def fake_xedit(out):                                                        # saves a plugin + a backup
            with open(os.path.join(self.game, "Data", "Fixed.esp"), "w") as fh:
                fh.write("fixed")
            os.makedirs(os.path.join(self.game, "Data", "FO3Edit Backups"))
            open(os.path.join(self.game, "Data", "FO3Edit Backups", "Fixed.esp.bak"), "w").close()
        esm = os.path.join(self.game, "Data", "Anchorage.esm")            # a game file xEdit will "clean"
        with open(esm, "w") as fh:
            fh.write("vanilla")
        self.m.undeploy()
        self.m.deploy()                                                       # (part of the game, not a mod)

        def fake_xedit2(out):
            fake_xedit(out)
            tmp = esm + ".save"
            with open(tmp, "w") as fh:
                fh.write("cleaned")
            os.replace(tmp, esm)                                              # xEdit saves by renaming over
        got = self.m.run_tool("xedit", runner=fake_xedit2)
        self.assertEqual(got, "xEdit output")
        d = os.path.join(self.m.mods_dir, got)
        self.assertEqual(sorted(os.listdir(d)), ["Anchorage.esm", "Fixed.esp"])     # backups kept aside
        with open(os.path.join(d, "Anchorage.esm")) as fh:
            self.assertEqual(fh.read(), "cleaned")
        self.m.undeploy()
        with open(esm) as fh:
            self.assertEqual(fh.read(), "vanilla")                                   # the game file is back
        self.assertTrue(self.m.mod(got)["enabled"])
        self.assertTrue(os.path.exists(os.path.join(tools.tools_dir(os.environ["FOLM_HOME"], "xedit"),
                                                    "FOLM backups", "wanderer", "FO3Edit Backups", "Fixed.esp.bak")))

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_bain_install_order(self):
        z = self.zip("Bain-1-0.zip", {"00 Core/Core.esp": "core", "10 A/Opt.esp": "A",
                                      "20 B/Data/Opt.esp": "B", "20 B/Data/Textures/x.dds": "t",
                                      "00 Core/textures/y.dds": "t"})
        name, _ = self.m.install(z, "Bain", chooser=fomod.replay_chooser({"BAIN/Packages": ["00 Core", "10 A", "20 B"]}))
        d = os.path.join(self.m.mods_dir, name)
        with open(os.path.join(d, "Opt.esp")) as fh:
            self.assertEqual(fh.read(), "B")                              # later package wins
        self.assertEqual(len([x for x in os.listdir(d) if x.lower() == "textures"]), 1)   # case twins merged
        self.assertEqual(self.m.mod(name)["bain_choices"], {"BAIN/Packages": ["00 Core", "10 A", "20 B"]})

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_other_game_refused(self):
        from folm_core.manager import FolmError
        z = self.zip("starfield.zip", {"SFSE/Plugins/thing.toml": "x", "readme.txt": "for Starfield"})
        with self.assertRaises(FolmError) as e:
            self.m.install(z, "SF")
        self.assertIn("another game", str(e.exception))

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_duplicates(self):
        from folm_core.manager import FolmError
        pick = lambda answer: (lambda step, g: [next(i for i, p in enumerate(g["plugins"]) if p["name"] == answer)]
                               if step == "Already installed" else fomod.default_choice(g))   # noqa: E731
        v1 = self.zip("Cool Mod-1234-1-0-1700000000.zip", {"Cool.esp": "v1"})
        name, _ = self.m.install(v1, "Cool Mod")
        self.m.mod(name)["notes"] = "mine"
        with self.assertRaises(FolmError) as e:                       # same file again, under another name
            self.m.install(v1, "Cool Mod - ENG")
        self.assertIn("already installed as 'Cool Mod'", str(e.exception))
        other = os.path.join(self.tmp, "elsewhere")                    # same file name, different contents
        os.makedirs(other)
        with zipfile.ZipFile(os.path.join(other, os.path.basename(v1)), "w") as zf:
            zf.writestr("Other.esp", "not the same mod")
        kinds = [k for k, _p, _m in self.m.find_duplicates(os.path.join(other, os.path.basename(v1)))]
        self.assertNotIn("same", kinds)                                 # the contents decide, not the name
        name2, _ = self.m.install(v1, "Cool Mod", chooser=pick("Install a second copy"))
        self.assertEqual(name2, "Cool Mod (2)")
        self.m.remove(name2)
        self.m.mod(name)["enabled"] = False
        v2 = self.zip("Cool Mod-1234-1-1-1710000000.zip", {"Cool.esp": "v2"})
        self.assertEqual(self.m.find_duplicates(v2)[0][0], "version")
        self.m.install(v2)                                            # default answer: Update
        self.assertEqual([x["name"] for x in self.m.mods()], ["Cool Mod"])
        mod = self.m.mod("Cool Mod")
        self.assertEqual((mod["notes"], mod["enabled"]), ("mine", False))   # kept through the update
        with open(os.path.join(self.m.mods_dir, "Cool Mod", "Cool.esp")) as fh:
            self.assertEqual(fh.read(), "v2")
        ini = self.zip("Cool Mod INI-1234-1-0-1700000001.zip", {"Cool.ini": "x"})   # other file, same page
        self.assertEqual(self.m.find_duplicates(ini), [])

    def test_collect_tool_output(self):
        from folm_core import wintool
        self.write("game/Fallout3.exe", b"vanilla")
        self.write("game/Data/Same.esm", b"same")
        up = os.path.join(self.tmp, "job", "upper")
        self.write("job/upper/Fallout3.exe", b"patched")                   # changed game exe -> game-root file
        self.write("job/upper/Data/Same.esm", b"same")                     # rewritten unchanged -> skipped
        self.write("job/upper/Data/New.esp", b"new")
        self.write("job/upper/Patcher.exe", b"tool")                       # the tool itself -> skipped
        self.write("job/upper/patch.log", b"log")                          # its log -> skipped
        self.write("job/output/Extra.esp", b"out")                         # drive O: -> data
        dest = os.path.join(self.tmp, "mod")
        res = wintool.collect({"upper": up, "output": os.path.join(self.tmp, "job", "output"),
                               "tool_files": {"Patcher.exe"}}, self.game, dest)
        got = sorted(os.path.relpath(os.path.join(dp, f), dest) for dp, _, fn in os.walk(dest) for f in fn)
        self.assertEqual(got, sorted(["New.esp", "Extra.esp", os.path.join(deploy.ROOT_DIR, "Fallout3.exe")]))
        self.assertEqual(res["unchanged"], 1)

    def test_collect_from_a_flatpak_game_copy(self):
        """In the Flatpak the tool works on a copy of the game: unchanged copies (same size and time) are
        skipped without reading them, changes and new files become the mod, missing files are 'deleted'."""
        from folm_core import wintool
        self.write("game/Fallout3.exe", b"vanilla")
        self.write("game/Data/Big.bsa", b"compressed")
        self.write("game/Data/Gone.esp", b"old")
        copy = os.path.join(self.tmp, "job", "upper")
        shutil.copytree(self.game, copy)                                   # copytree keeps the times, like cp -a
        os.remove(os.path.join(copy, "Data", "Gone.esp"))
        self.write("job/upper/Data/Big.bsa", b"decompressed")
        dest = os.path.join(self.tmp, "mod")
        res = wintool.collect({"upper": copy, "output": os.path.join(self.tmp, "job", "output"),
                               "tool_files": set(), "copy_of": self.game}, self.game, dest)
        got = sorted(os.path.relpath(os.path.join(dp, f), dest) for dp, _, fn in os.walk(dest) for f in fn)
        self.assertEqual(got, ["Big.bsa"])
        self.assertEqual(res["deleted"], [os.path.join("Data", "Gone.esp")])
        self.assertEqual(res["unchanged"], 1)

    def test_find_wine_in_system_compat_tools(self):
        """CachyOS's proton-cachyos (and Arch's proton-ge-custom) install in /usr/share/steam/compatibilitytools.d,
        not in a Steam folder: FOLM finds them there, after the user's own and before Steam's Proton."""
        from folm_core import wintool
        def wine(*parts):
            p = os.path.join(self.tmp, *parts, "files", "bin", "wine")
            os.makedirs(os.path.dirname(p))
            with open(p, "w") as fh:
                fh.write("#!/bin/sh\n")
            os.chmod(p, 0o755)
            return os.path.realpath(p)
        system = os.path.join(self.tmp, "usr-compat")
        valve = wine("lib", "common", "Proton 10.0")
        cachy = wine("usr-compat", "proton-cachyos-slr")
        self.assertEqual(wintool.find_wine([os.path.join(self.tmp, "root")], [os.path.join(self.tmp, "lib")],
                                           (system,))[0], cachy)
        mine = wine("root", "compatibilitytools.d", "GE-Proton10-25")
        self.assertEqual(wintool.find_wine([os.path.join(self.tmp, "root")], [os.path.join(self.tmp, "lib")],
                                           (system,))[0], mine)
        self.assertEqual(wintool.find_wine([], [os.path.join(self.tmp, "lib")], ())[0], valve)

    def test_wine_for_a_tool(self):
        """Proton's wine is 32-bit: without 32-bit support (the Flatpak without its i386 extension), 64-bit
        tools run with wine64 and a 32-bit one gets a message saying what to install."""
        from folm_core import wintool
        hdr = lambda machine: (b"MZ" + b"\0" * 58 + (64).to_bytes(4, "little") + b"PE\0\0"
                               + machine.to_bytes(2, "little") + b"\0" * 64)
        self.write("t/FNVEdit64.exe", hdr(0x8664))
        self.write("t/FNVEdit.exe", hdr(0x14C))
        self.write("proton/bin/wine", b"")
        self.write("proton/bin/wine64", b"")
        for w in ("wine", "wine64"):
            os.chmod(os.path.join(self.tmp, "proton", "bin", w), 0o755)
        x64, x86 = (os.path.join(self.tmp, "t", n) for n in ("FNVEdit64.exe", "FNVEdit.exe"))
        wine = os.path.join(self.tmp, "proton", "bin", "wine")
        self.assertEqual((wintool.pe_bits(x64), wintool.pe_bits(x86), wintool.pe_bits(wine)), (64, 32, None))
        with mock.patch.object(wintool, "has_32bit", return_value=True):
            self.assertEqual(wintool.wine_for(wine, x86), wine)
        with mock.patch.object(wintool, "has_32bit", return_value=False), \
                mock.patch.object(wintool, "in_flatpak", return_value=True):
            self.assertEqual(wintool.wine_for(wine, x64), wine + "64")
            with self.assertRaisesRegex(wintool.ToolError, "Compat.i386"):
                wintool.wine_for(wine, x86)

    def test_shadow_game_for_a_read_only_tool(self):
        # Flatpak, TTW's installer: it writes libvorbisfile.dll next to the exe; the game itself stays untouched
        from folm_core import wintool
        with tempfile.TemporaryDirectory() as t:
            game, job, dest = (os.path.join(t, d) for d in ("game", "job", "mod"))
            os.makedirs(os.path.join(game, "Data"))
            for rel, text in (("FalloutNV.exe", "exe"), ("libvorbisfile.dll", "old"), ("Data/FalloutNV.esm", "esm")):
                with open(os.path.join(game, rel), "w") as fh:
                    fh.write(text)
            upper = os.path.join(job, "upper")
            wintool.shadow_game(game, upper)
            self.assertTrue(os.path.islink(os.path.join(upper, "Data")))
            self.assertFalse(os.path.islink(os.path.join(upper, "FalloutNV.exe")))
            os.remove(os.path.join(upper, "libvorbisfile.dll"))      # the installer replaces it
            with open(os.path.join(upper, "libvorbisfile.dll"), "w") as fh:
                fh.write("ttw's")
            out = os.path.join(job, "output")
            os.makedirs(os.path.join(out, "Data"))
            with open(os.path.join(out, "TaleOfTwoWastelands.esm"), "w") as fh:
                fh.write("ttw")
            res = wintool.collect({"upper": upper, "output": out, "tool_files": set(), "copy_of": game}, game, dest)
            self.assertEqual(res["deleted"], [])
            with open(os.path.join(game, "libvorbisfile.dll")) as fh:
                self.assertEqual(fh.read(), "old")
            found = sorted(os.path.relpath(os.path.join(a, f), dest) for a, _, fs in os.walk(dest) for f in fs)
            self.assertIn(os.path.join("_root", "libvorbisfile.dll"), found)    # as the overlay collects it
            self.assertFalse(any("FalloutNV" in f for f in found))                # unchanged copies, folder links

    def test_wine_mono_compiles_fomm_scripts_without_mono(self):
        # FOLM's Flatpak has no Mono: Proton's wine-mono has mcs.exe, the newest one is used
        from folm_core import legacy
        with tempfile.TemporaryDirectory() as t:
            wine = os.path.join(t, "Proton 10.0", "files", "bin", "wine")
            os.makedirs(os.path.dirname(wine))
            open(wine, "w").close()
            for v in ("9.4.0", "10.4.1"):
                d = os.path.join(t, "Proton 10.0", "files", "share", "wine", "mono", f"wine-mono-{v}", "lib", "mono", "4.5")
                os.makedirs(d)
                open(os.path.join(d, "mcs.exe"), "w").close()
            self.assertIn(os.sep + "wine-mono-10.4.1" + os.sep, legacy.wine_mono_compiler(wine))

    def test_flatpak_sandbox_command(self):
        from folm_core import wintool
        cmd = wintool.flatpak_sandbox_cmd("/j/run.sh", ["/pfx", "/j"], ["/game"], "/j/home")
        self.assertEqual(cmd[:4], ["flatpak-spawn", "--sandbox", "--no-network", "--watch-bus"])
        self.assertIn("--sandbox-expose-path-ro=/game", cmd)
        self.assertIn("--sandbox-expose-path=/pfx", cmd)
        self.assertNotIn("--sandbox-expose-path=/game", cmd)
        self.assertIn("--directory=/j/home", cmd)       # not FOLM's own folder, which the sub-sandbox lacks
        self.assertEqual(cmd[-2:], ["sh", "/j/run.sh"])

    def test_exe_choice(self):
        from folm_core import wintool
        for f in ("Setup.exe", "unins000.exe", "tools/xdelta3.exe", "vcredist_x86.exe", "Readme.exe"):
            self.write("tool/" + f, b"MZ")
        exes = [os.path.relpath(e, os.path.join(self.tmp, "tool")) for e in wintool.find_exes(os.path.join(self.tmp, "tool"))]
        self.assertEqual(exes, ["Setup.exe", "Readme.exe"])
        self.assertTrue(wintool.runs_in_game_folder("/x/Patcher.exe", "exe-installer"))
        self.assertFalse(wintool.runs_in_game_folder("/x/TTW Install.exe", "ttw-installer"))
        self.assertFalse(wintool.runs_in_game_folder("/x/ESM Patcher.exe", "exe-installer"))


class HelpText(unittest.TestCase):
    def test_faq_names_what_the_app_has(self):
        """The FAQ names buttons, tabs and menus in **bold**. Each must still be in FOLM's own text, so renaming
        a button without updating its answer fails here (folm_core/help/faq.md is written by hand)."""
        import glob
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "folm_core", "help", "faq.md"), encoding="utf-8") as fh:
            faq = fh.read()
        src = " ".join(open(p, encoding="utf-8").read() for p in
                       [os.path.join(here, "folm_gui.py")] + glob.glob(os.path.join(here, "folm_core", "*.py"))).lower()
        missing = []
        for bold in set(re.findall(r"\*\*([^*]+)\*\*", faq)):
            for part in re.split(r"\s*→\s*", " ".join(bold.split())):     # "Tools → Check for updates"
                if part.replace("…", "").strip().lower() not in src:
                    missing.append(part)
        self.assertEqual(sorted(missing), [], "the FAQ names things the app no longer has")


class ModLists(Temp):
    """Mod lists: find the downloads, install them in the list's order with the list's settings."""

    def setUp(self):
        super().setUp()
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"
        from folm_core.manager import Manager
        os.makedirs(os.path.join(self.tmp, "game", "Data"))
        self.m = Manager("wanderer")
        self.m.init(game_dir=os.path.join(self.tmp, "game"), prefix=os.path.join(self.tmp, "pfx"))

    def tearDown(self):
        os.environ.pop("FOLM_HOME", None)
        os.environ.pop("FOLM_OFFLINE", None)
        super().tearDown()

    def test_rename_and_delete_profiles(self):
        from folm_core.manager import FolmError
        m = self.m
        saves = os.path.join(m.ini_dir(), "Saves")
        m.create_profile("Test", copy_from="Default")
        self.write(os.path.relpath(os.path.join(saves, "Test", "Save 1.fos"), self.tmp), b"save")
        self.write(os.path.relpath(os.path.join(m.mods_dir, "Overwrite [Test]", "caught.ini"), self.tmp), b"x")
        for bad, why in (("Default", "Default"), ("Test", "already"), ("A [b]", "can't contain")):
            with self.assertRaisesRegex(FolmError, why):
                m.rename_profile("Default" if bad == "Default" else "Test", bad if bad != "Default" else "Other")
        m.switch_profile("Test")
        m.rename_profile("Test", "Run 2")                               # the active one, not deployed
        self.assertEqual(m.active, "Run 2")
        self.assertIn("Run 2", m.profiles())
        self.assertNotIn("Test", m.profiles())
        self.assertTrue(os.path.exists(os.path.join(saves, "Run 2", "Save 1.fos")))      # saves moved along
        self.assertTrue(os.path.exists(os.path.join(m.mods_dir, "Overwrite [Run 2]", "caught.ini")))
        with self.assertRaisesRegex(FolmError, "switch first"):
            m.delete_profile("Run 2")
        m.switch_profile("Default")
        kept_saves, kept = m.delete_profile("Run 2")
        self.assertNotIn("Run 2", m.profiles())
        self.assertEqual(kept_saves, os.path.join(saves, "Run 2"))
        self.assertTrue(os.path.exists(os.path.join(saves, "Run 2", "Save 1.fos")))      # never deleted
        self.assertEqual(kept, "Caught files from Run 2")
        self.assertTrue(os.path.exists(os.path.join(m.mods_dir, kept, "caught.ini")))
        m.create_profile("Empty")
        os.makedirs(os.path.join(m.mods_dir, "Overwrite [Empty]"))
        self.assertEqual(m.delete_profile("Empty"), (None, None))
        self.assertFalse(os.path.exists(os.path.join(m.mods_dir, "Overwrite [Empty]")))

    def test_essentials(self):
        from folm_core import essentials, health
        game = os.path.join(self.tmp, "game")
        by = {e["id"]: e for e in essentials.check(self.m)}
        self.assertEqual(set(by), {"fose", "fap", "bsa"})
        self.assertFalse(by["fose"]["have"])
        self.assertIsNone(by["bsa"]["have"])                                   # no game archives: can't tell
        self.write("game/fose_loader.exe", b"MZ")
        bsa = struct.pack("<4sIIIIIIII", b"BSA\0", 104, 36, 0x83, 0, 0, 0, 0, 0)
        self.write("game/Data/Fallout - Meshes.bsa", bsa)
        by = {e["id"]: e for e in essentials.check(self.m)}
        self.assertTrue(by["fose"]["have"])
        self.assertTrue(by["bsa"]["have"])                                    # stored uncompressed
        self.write("game/Data/Fallout - Meshes.bsa", struct.pack("<4sIIIIIIII", b"BSA\0", 104, 36, 0x87, 0, 0, 0, 0, 0))
        found = {f["text"].split(":")[0]: f for f in health._essentials(self.m)}
        self.assertEqual(found["FO3 BSA Decompressor"]["status"], "info")       # recommended: a note
        self.assertIn("nexusmods.com/fallout3/mods/25720", found["FO3 BSA Decompressor"]["fix"])
        self.assertEqual(found["FOSE (Fallout Script Extender)"]["status"], "ok")
        self.assertTrue(os.path.isdir(game))

    LIST = """
folm_list: 1
name: Test list
edition: wanderer
mods:
  - file: Big Pack
    nexus: 100
  - file: Big Pack
    nexus: 100
    name: Big Pack - Extras
    match: "*Extras*"
  - file: Patch
    nexus: 200
    remove: [Patch.esp, meshes/effects]
    note: only for generating
  - file: Quiet Mod
    nexus: 300
    enabled: false
    plugins_off: [Quiet.esp]
  - file: Not Downloaded
    nexus: 400
"""

    def downloads(self):
        d = os.path.join(self.tmp, "dl")
        os.makedirs(d, exist_ok=True)
        for name, files in {
                "Big Pack-100-1-0-1600000000.zip": {"textures/a.dds": "a"},
                "Big Pack-100-Extras1-0-1600000001.zip": {"textures/b.dds": "b"},
                "Patch 200 1.2 2026-01-01T00-00Z abCD12(1).zip": {"Patch.esp": "p", "meshes/Effects/x.nif": "x",
                                                                  "meshes/keep.nif": "k"},
                "Quiet Mod-300-1-0.zip": {"Quiet.esp": "q"},
                "Unrelated-999-1-0.zip": {"textures/z.dds": "z"}}.items():
            with zipfile.ZipFile(os.path.join(d, name), "w") as zf:
                for rel, data in files.items():
                    zf.writestr(rel, data)
        return d

    def test_download_names(self):
        from folm_core import modlist
        self.assertEqual(modlist.parse_download("Much Needed LOD - NMC Patch-64805-1-2.7z"),
                         ("Much Needed LOD - NMC Patch", 64805))
        self.assertEqual(modlist.parse_download("TTW Fallout 3 LOD 90327 1.7.3 2026-07-21T13-55Z CzdhDYBt(1).7z"),
                         ("TTW Fallout 3 LOD", 90327))
        self.assertEqual(modlist.parse_download("Loose.zip"), ("Loose", None))

    def test_mark_requirement_not_needed(self):
        os.makedirs(os.path.join(self.m.mods_dir, "A"))
        self.m.add_folder("A")
        self.assertEqual(self.m.set_requirement_needed("A", "NVMIM", needed=False), ["NVMIM"])
        self.assertEqual(self.m.set_requirement_needed("A", "nvmim", needed=False), ["nvmim"])   # not twice
        self.assertEqual(self.m.set_requirement_needed("A", "NVMIM", needed=True), [])
        self.assertNotIn("not_needed", self.m.mod("A"))

    def test_move_before(self):
        for n in ("A", "B", "C"):
            os.makedirs(os.path.join(self.m.mods_dir, n))
            self.m.add_folder(n)
        self.m.move_before("C", "A")
        self.assertEqual([x["name"] for x in self.m.mods()], ["C", "A", "B"])
        self.m.move_before("C", "C")
        self.assertEqual([x["name"] for x in self.m.mods()], ["C", "A", "B"])

    def test_browser_second_copy_gives_way_to_the_original(self):
        """'file (1).zip' next to 'file.zip': the list takes the original, even when the copy is newer."""
        from folm_core import modlist
        d = os.path.join(self.tmp, "dl2")
        os.makedirs(d)
        for i, name in enumerate(("Quiet Mod-300-1-0.zip", "Quiet Mod-300-1-0 (1).zip")):
            p = os.path.join(d, name)
            with zipfile.ZipFile(p, "w") as zf:
                zf.writestr("Quiet.esp", "q")
            os.utime(p, (1600000000 + i, 1600000000 + i))
        lst = modlist.parse("mods:\n  - file: Quiet Mod\n    nexus: 300\n")
        self.assertEqual(os.path.basename(modlist.find(lst, d)[0]), "Quiet Mod-300-1-0.zip")
        os.remove(os.path.join(d, "Quiet Mod-300-1-0.zip"))             # only the copy: it's used
        self.assertEqual(os.path.basename(modlist.find(lst, d)[0]), "Quiet Mod-300-1-0 (1).zip")

    def test_list_keeps_fomod_answers_and_searches_several_folders(self):
        """A saved list carries each mod's FOMOD answers and a rebuild replays them (not the defaults);
        the downloads can be spread over several folders."""
        from folm_core import modlist
        d1, d2 = os.path.join(self.tmp, "dl-a"), os.path.join(self.tmp, "usb", "deep")
        os.makedirs(d1)
        os.makedirs(d2)
        arc = os.path.join(d2, "Test Mod-500-1-0.zip")
        with zipfile.ZipFile(arc, "w") as zf:
            zf.writestr("fomod/ModuleConfig.xml", CONFIG)
            zf.writestr("core/Core.esp", "c")
            zf.writestr("tex2k/a.dds", "2k")
            zf.writestr("tex1k/a.dds", "1k")
            zf.writestr("extra/Low.ini", "l")
        with zipfile.ZipFile(os.path.join(d1, "Quiet Mod-300-1-0.zip"), "w") as zf:
            zf.writestr("Quiet.esp", "q")
        self.m.install(arc, "Test Mod", chooser=fomod.replay_chooser({"Main/Textures": ["2K"]}))  # not the default
        self.m.install(os.path.join(d1, "Quiet Mod-300-1-0.zip"), "Quiet Mod")
        self.m.cur["plugin_last"] = ["Quiet.esp"]
        self.m.cur["handled"] = [{"plugin": "Core.esp", "text": "is old", "by": "Quiet Mod"}]
        path, lst, _ = modlist.save(self.m, os.path.join(self.tmp, "mine"))
        again = modlist.load(path)
        self.assertEqual(again["mods"][0]["fomod"], {"Main/Textures": ["2K"]})
        self.m.cur["plugin_last"], self.m.cur["handled"] = [], []
        shutil.rmtree(self.m.mods_dir)                                  # start over, as after a purge
        self.m.cur["mods"] = []
        os.makedirs(self.m.mods_dir)
        done, _, missing, failed = modlist.install(self.m, again, [d1, os.path.join(self.tmp, "usb")],
                                                   log=lambda *a: None)
        self.assertEqual((done, missing, failed), (["Test Mod", "Quiet Mod"], [], []))
        self.assertEqual(self.m.cur["plugin_last"], ["Quiet.esp"])                 # the list's settings too
        self.assertEqual(self.m.cur["handled"][0]["plugin"], "Core.esp")
        with open(os.path.join(self.m.mods_dir, "Test Mod", "textures", "a.dds")) as fh:
            self.assertEqual(fh.read(), "2k")

    def test_list_picks_the_exact_file_by_size(self):
        """One page with two files of the same name (FNV LOD Supplementation: the main file and an Overpass
        file): the saved size picks the one that was installed, not the newer one."""
        from folm_core import modlist
        d = os.path.join(self.tmp, "dl-size")
        os.makedirs(d)
        for i, (name, data) in enumerate((("LOD Supp-72099-0-11a-1.zip", "main" * 50),
                                          ("LOD Supp-72099-Overpass0-01-2.zip", "op"))):
            p = os.path.join(d, name)
            with zipfile.ZipFile(p, "w") as zf:
                zf.writestr("a.esp", data)
            os.utime(p, (1600000000 + i, 1600000000 + i))
        main = os.path.join(d, "LOD Supp-72099-0-11a-1.zip")
        self.m.install(main, "LOD Supp")
        lst, _ = modlist.from_profile(self.m)
        self.assertEqual(lst["mods"][0]["size"], os.path.getsize(main))
        again = modlist.parse(modlist.dump(lst))
        self.assertEqual(modlist.find(again, d), [main])
        again["mods"][0]["size"] = None                                  # without it: the newest
        self.assertNotEqual(modlist.find(again, d), [main])

    def test_bad_lists_say_why(self):
        from folm_core import modlist
        for text, words in (("name: x", "no 'mods:'"), ("mods:\n  - nexus: 5", "needs a 'file:'"),
                            ("mods:\n  - file: A\n    remove: [../../etc]", "inside the mod"),
                            ("mods:\n  - file: A\n  - file: A", "both be called"),
                            ("mods:\n  - file: A\n    colour: red", "doesn't know colour")):
            with self.assertRaises(modlist.ListError) as cm:
                modlist.parse(text)
            self.assertIn(words, str(cm.exception))

    @unittest.skipUnless(shutil.which("7z") or shutil.which("7zz"), "7-Zip not installed")
    def test_check_install_and_save(self):
        from folm_core import modlist
        lst, dl = modlist.parse(self.LIST), self.downloads()
        rows = modlist.status(self.m, lst, dl)
        self.assertEqual([r["state"] for r in rows], ["ready", "ready", "ready", "ready", "missing"])
        self.assertTrue(rows[0]["file"].endswith("1-0-1600000000.zip"))      # the Extras file went to its entry
        self.assertTrue(rows[1]["file"].endswith("Extras1-0-1600000001.zip"))
        self.assertIn("fallout3/mods/400", rows[4]["link"])

        os.makedirs(os.path.join(self.m.mods_dir, "Earlier"))      # a mod already in the profile, at the end
        self.m.add_folder("Earlier")
        done, skipped, missing, failed = modlist.install(self.m, lst, dl, log=lambda *a: None)
        self.assertEqual((done, skipped, missing, failed),
                         (["Big Pack", "Big Pack - Extras", "Patch", "Quiet Mod"], [], ["Not Downloaded"], []))
        self.assertEqual([x["name"] for x in self.m.mods()],
                         ["Earlier", "Big Pack", "Big Pack - Extras", "Patch", "Quiet Mod"])
        patch = os.path.join(self.m.mods_dir, "Patch")
        self.assertFalse(os.path.exists(os.path.join(patch, "Patch.esp")))
        self.assertFalse(os.path.exists(os.path.join(patch, "meshes", "Effects")))   # case didn't matter
        self.assertTrue(os.path.exists(os.path.join(patch, "meshes", "keep.nif")))
        self.assertEqual(self.m.mod("Patch")["notes"], "only for generating")
        self.assertFalse(self.m.mod("Quiet Mod")["enabled"])
        self.assertIn("Quiet.esp", self.m.cur["disabled_plugins"])

        again = modlist.install(self.m, lst, dl, log=lambda *a: None)        # nothing twice
        self.assertEqual(again[0], [])
        self.assertEqual(len(again[1]), 4)

        path, saved, left_out = modlist.save(self.m, os.path.join(self.tmp, "mine"))
        self.assertTrue(path.endswith(".folmlist"))
        self.assertEqual(left_out, ["Earlier"])
        back = modlist.load(path)
        self.assertEqual([e["name"] for e in back["mods"]], ["Big Pack", "Big Pack - Extras", "Patch", "Quiet Mod"])
        self.assertEqual(back["mods"][3]["plugins_off"], ["Quiet.esp"])
        self.assertFalse(back["mods"][3]["enabled"])
        self.assertEqual(back["edition"], "wanderer")

    def test_list_for_the_other_game_is_refused(self):
        from folm_core import modlist
        lst = modlist.parse(self.LIST.replace("edition: wanderer", "edition: courier"))
        with self.assertRaises(modlist.ListError):
            modlist.install(self.m, lst, self.tmp, log=lambda *a: None)

    def test_shipped_lists_load(self):
        from folm_core import modlist
        lists = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lists")
        for f in os.listdir(lists):
            if f.endswith(modlist.EXT):
                self.assertTrue(modlist.load(os.path.join(lists, f))["mods"])


class AppImage(Temp):
    """What changes when FOLM runs from its AppImage: bundled 7-Zip, app-menu entries."""

    def env(self, **kw):
        old = {k: os.environ.get(k) for k in kw}
        os.environ.update({k: v for k, v in kw.items() if v is not None})
        for k, v in kw.items():
            if v is None:
                os.environ.pop(k, None)
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in old.items()])

    def test_bundled_7zip_comes_first(self):
        from folm_core import archive
        fake = self.write("bin/7zz", b"#!/bin/sh\n")
        os.chmod(fake, 0o755)
        self.env(FOLM_7Z=fake)
        self.assertEqual(archive.seven_zip(), fake)
        self.env(FOLM_7Z=os.path.join(self.tmp, "gone"))          # missing: fall back to the system's
        self.assertNotEqual(archive.seven_zip(), os.path.join(self.tmp, "gone"))

    def test_menu_entries_follow_the_appimage(self):
        from folm_core import desktop
        old = self.write("Apps/FOLM-1.0.AppImage", b"")
        new = self.write("Apps/FOLM 1.1 $test.AppImage", b"")
        self.env(XDG_DATA_HOME=os.path.join(self.tmp, "share"), APPIMAGE=old)
        desktop.write_entries()
        self.assertEqual(desktop.recorded_launcher(), old)
        self.assertFalse(os.path.exists(os.path.join(desktop.apps_dir(), desktop.NXM)))   # no Nexus handler any more
        self.assertFalse(desktop.refresh())                       # same file: nothing to do
        self.env(APPIMAGE=new)
        self.assertTrue(desktop.refresh())                        # newer AppImage run: entries move to it
        self.assertEqual(desktop.recorded_launcher(), new)
        with open(os.path.join(desktop.apps_dir(), desktop.MAIN)) as fh:
            self.assertIn('Exec="%s"' % new.replace("$", "\\$"), fh.read())

    def test_folm_1_0_nexus_setup_is_undone(self):
        from folm_core import desktop
        self.env(XDG_DATA_HOME=os.path.join(self.tmp, "share"))
        home = os.path.join(self.tmp, "home")
        key = self.write("home/nexus.json", b'{"key": "secret"}')
        handler = self.write("share/applications/folm-nxm.desktop", b"[Desktop Entry]\n")
        other = self.write("home/profiles.json", b"{}")
        done = desktop.retire_nexus_links(home)
        self.assertFalse(os.path.exists(key))
        self.assertFalse(os.path.exists(handler))
        self.assertTrue(os.path.exists(other))                    # nothing else of FOLM's is touched
        self.assertIn("deleted the stored Nexus API key", done)
        self.assertEqual(desktop.retire_nexus_links(home), [])   # second start: nothing left to do

    def test_source_checkout_entries_are_left_alone(self):
        from folm_core import desktop
        self.env(XDG_DATA_HOME=os.path.join(self.tmp, "share"), APPIMAGE=None)
        desktop.write_entries()                                   # points at run-folm.sh, which exists
        self.env(APPIMAGE=self.write("FOLM.AppImage", b""))
        self.assertFalse(desktop.refresh())
        self.assertTrue(desktop.recorded_launcher().endswith("run-folm.sh"))


class HomeSweetHome(Temp):
    def test_build_writes_menu_scripts_and_zip(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
        import make_home_sweet_home as hsh
        out = os.path.join(self.tmp, "build", "hsh")
        old = sys.argv
        sys.argv = ["x", out]
        try:
            hsh.main()
        finally:
            sys.argv = old
        menu = json.load(open(os.path.join(out, "MCM", "HSH.json")))
        self.assertEqual(menu["modName"], "HSH")
        udf = os.path.join(out, "NVSE", "user_defined_functions", "HSH")
        calls = {o["call"]["value"].split("\\")[1] for s in menu["submenus"].values()
                 for o in s["options"].values() if "call" in o}
        for name in calls | {"Arrive.gek", "SleepClose.gek", "Diag.gek"}:
            self.assertTrue(os.path.exists(os.path.join(udf, name)), name)
        script = open(os.path.join(out, "NVSE", "plugins", "Scripts", hsh.SCRIPT)).read()
        self.assertIn("1007", script)                       # load screens: coming home / leaving
        self.assertTrue(os.path.exists(os.path.join(self.tmp, f"Home-Sweet-Home-{hsh.VERSION}.zip")))


class Journal(Temp):
    """The change journal: each real profile change is one line, and nothing else is."""

    def setUp(self):
        super().setUp()
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"
        from folm_core.manager import Manager
        os.makedirs(os.path.join(self.tmp, "game", "Data"))
        self.m = Manager("wanderer")
        self.m.init(game_dir=os.path.join(self.tmp, "game"), prefix=os.path.join(self.tmp, "pfx"))

    def tearDown(self):
        os.environ.pop("FOLM_HOME", None)
        os.environ.pop("FOLM_OFFLINE", None)
        super().tearDown()

    def kinds(self):
        from folm_core import journal
        return [(e["do"], e.get("mod") or e.get("plugin") or e.get("name")) for e in journal.read(self.m.dir, self.m.active)]

    def test_changes_are_written_down_once(self):
        from folm_core import journal
        m = self.m
        for n in ("A", "B", "C"):
            os.makedirs(os.path.join(m.mods_dir, n))
            m.add_folder(n)
        m.set_enabled("A", False)
        m.set_enabled("A", False)                  # no change: not written again
        m.set_note("B", "why B is here")
        m.set_note("B", "why B is here")           # saving the same note again
        m.set_tags("B", ["patch"])
        m.reorder(["C", "A", "B"])                 # C dragged to the top
        m.reorder(["C", "A", "B"])
        m.set_plugin_active("X.esp", False)
        m.set_plugin_active("X.esp", False)
        m.set_plugin_active("X.esp", True)
        self.assertEqual(self.kinds(), [("add", "A"), ("add", "B"), ("add", "C"), ("disable", "A"),
                                        ("note", "B"), ("tags", "B"), ("move", "C"),
                                        ("plugin_off", "X.esp"), ("plugin_on", "X.esp")])
        last = journal.read(m.dir, m.active, 1)[0]
        self.assertIn("turned on the plugin X.esp", journal.describe(last))

    def test_hand_edits_and_profiles(self):
        from folm_core import journal
        m = self.m
        journal.record(m, "edit", mod="Enhanced Camera", file="NVSE/Plugins/NVSE_EnhancedCamera.ini",
                       key="bUseThirdPersonArms", old="1", value="0", why="hip-fire lines up again")
        self.assertIn("bUseThirdPersonArms 1 -> 0 (hip-fire lines up again)",
                      journal.describe(journal.read(m.dir, m.active)[-1]))
        m.create_profile("Run", copy_from="Default")
        m.switch_profile("Run")
        os.makedirs(os.path.join(m.mods_dir, "D"))
        m.add_folder("D")
        m.rename_profile("Run", "Run 2")           # its journal goes along
        self.assertEqual(self.kinds(), [("profile", "Run"), ("add", "D"), ("profile", "Run -> Run 2")])
        with open(journal.path_for(m.dir, "Run 2"), "a") as fh:
            fh.write("not json\n")                # a broken line is skipped, not fatal
        self.assertEqual(len(journal.read(m.dir, "Run 2")), 3)


def _tes4(*masters, master=False):
    """A plugin file with just a TES4 header (what FOLM reads for load order)."""
    subs = b"".join(b"MAST" + struct.pack("<H", len(m) + 1) + m.encode() + b"\0" for m in masters)
    return b"TES4" + struct.pack("<IIIII", len(subs), 1 if master else 0, 0, 0, 0)[:20] + subs


class NVForever(Temp):
    """The NVForever edition: its own mods and profiles, nothing put into the game, started with each enabled
    mod folder as a --mod-layer and its plugin list written in its own folder."""

    def setUp(self):
        super().setUp()
        self.old = {k: os.environ.get(k) for k in ("FOLM_HOME", "FOLM_OFFLINE", "NVFOREVER_HOME")}
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"
        os.environ["NVFOREVER_HOME"] = os.path.join(self.tmp, "nvf-home")
        from folm_core import nvforever
        no_search = mock.patch.object(nvforever, "candidates", return_value=[])   # never this PC's NVForever
        no_search.start()
        self.addCleanup(no_search.stop)
        from folm_core.manager import Manager
        self.game = os.path.join(self.tmp, "game")
        self.write("game/Data/FalloutNV.esm", _tes4(master=True))
        self.write("game/Data/DeadMoney.esm", _tes4("FalloutNV.esm", master=True))
        self.m = Manager("nvforever")
        self.m.init(game_dir=self.game, prefix=os.path.join(self.tmp, "pfx"))
        for name, files in {"Quest": {"Quest.esp": _tes4("FalloutNV.esm")},
                            "Off Mod": {"Off.esp": _tes4("FalloutNV.esm")},
                            "NVHR": {"NVSE/Plugins/nvhr.dll": b"MZ", "NVSE/Plugins/nvhr.ini": b"x"},
                            "Camera": {"NVSE/Plugins/NVSE_EnhancedCamera.dll": b"MZ",
                                       "Meshes/cam.nif": b"n", "readme.txt": b"r"},
                            "JIP LN": {"NVSE/Plugins/jip_nvse.dll": b"MZ"}}.items():
            for rel, data in files.items():
                self.write(os.path.join("home/nvforever/mods", name, rel), data)
            self.m.add_folder(name)
        self.m.set_plugin_active("Off.esp", False)
        self.sh = self.write("NVForever-0.9/nvforever.sh",
                             f"#!/bin/sh\nprintf '%s\\n' \"$PWD\" \"$@\" > '{self.tmp}/launched'\n")
        os.chmod(self.sh, 0o755)

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        super().tearDown()

    def test_home_follows_nvforever(self):
        from folm_core import nvforever
        self.assertEqual(nvforever.home({"NVFOREVER_HOME": "/x/h"}), "/x/h")
        self.assertEqual(nvforever.home({"XDG_DATA_HOME": "/d"}), "/d/nvforever")
        self.assertEqual(nvforever.home({"HOME": "/h"}), "/h/.local/share/nvforever")
        self.assertEqual(nvforever.home({"HOME": "/h", "FLATPAK_ID": "x", "XDG_DATA_HOME": "/h/.var/app/x/data"}),
                         "/h/.local/share/nvforever")                  # FOLM's Flatpak: the real one

    def test_home_follows_a_home_moved_in_nvforevers_launcher(self):
        """Bug report 2026-12-21: the launcher moved the home (home-location.txt); FOLM kept using the default,
        so NVForever started from Steam showed none of FOLM's mods."""
        from folm_core import nvforever
        d = os.path.join(self.tmp, "xdg")
        default, moved = os.path.join(d, "nvforever"), os.path.join(self.tmp, "Games", "NVF home")
        os.makedirs(default)
        self.assertEqual(nvforever.home({"XDG_DATA_HOME": d}), default)             # no file: the default
        loc = os.path.join(default, "home-location.txt")
        with open(loc, "w", encoding="utf-8") as fh:
            fh.write("\ufeff# NVForever's home folder, chosen on the launcher's Game folder page.\n"
                     "# Delete this file to go back to the default.\n" + moved + "\n")
        self.assertEqual(nvforever.home({"XDG_DATA_HOME": d}), default)             # folder gone: the default
        os.makedirs(moved)
        self.assertEqual(nvforever.home({"XDG_DATA_HOME": d}), moved)               # the launcher's choice
        self.assertEqual(nvforever.home({"XDG_DATA_HOME": d, "NVFOREVER_HOME": "/x/h"}), "/x/h")  # env still wins
        with open(loc, "w", encoding="utf-8") as fh:
            fh.write("relative/path\n")
        self.assertEqual(nvforever.home({"XDG_DATA_HOME": d}), default)             # not absolute: ignored

    def test_own_edition_and_folders(self):
        from folm_core.manager import Manager
        self.assertEqual((self.m.edition, self.m.game), ("nvforever", "courier"))
        self.assertTrue(self.m.dir.endswith(os.path.join("home", "nvforever")))
        self.assertEqual([x["name"] for x in Manager("courier").data.get("profiles", {}).get("Default", {})
                          .get("mods", [])], [])                       # Courier's list is untouched

    def test_deploy_writes_only_the_plugin_list(self):
        from folm_core import nvforever
        before = sorted(os.listdir(os.path.join(self.game, "Data")))
        r = self.m.deploy()
        self.assertEqual(sorted(os.listdir(os.path.join(self.game, "Data"))), before)   # the game isn't touched
        self.assertTrue(self.m.deployed)
        self.assertEqual(self.m.pending_changes(), [])
        rows = nvforever.parse(open(os.path.join(self.tmp, "nvf-home", "plugins.txt")).read())
        self.assertEqual(rows[:2], [("FalloutNV.esm", True), ("DeadMoney.esm", True)])
        self.assertIn(("Quest.esp", True), rows)
        self.assertIn(("Off.esp", False), rows)
        self.assertEqual(r["active"], [n for n, on in rows if on])
        with open(os.path.join(self.tmp, "nvf-home", "NVForever.ini")) as fh:
            self.assertIn(f"Path={self.game}", fh.read())
        self.m.undeploy()
        self.assertFalse(self.m.deployed)

    def test_courier_deploy_is_not_this_editions(self):
        """Plugins the Courier edition deployed into Data aren't NVForever's, and Play says to undeploy them."""
        self.write("game/Data/CourierMod.esp", _tes4("FalloutNV.esm"))
        target = os.path.join(self.game, "Data", "CourierMod.esp")
        self.write("home/courier/deployed.json", json.dumps({"files": [{"target": target}]}))
        rows, _ = self.m.plugin_order()
        self.assertNotIn("CourierMod.esp", [n for n, *_ in rows])
        self.assertTrue(any("Courier edition's mods are deployed" in t for s, t in self.m.preflight()))

    def test_ttw_start_is_read_from_nvforevers_own_ini(self):
        from folm_core import nvforever
        h = os.path.join(self.tmp, "nvf-ttw")
        self.assertFalse(nvforever.ttw_start_set(h))
        self.write("nvf-ttw/NVForever.ini", "[Game]\nPath=/g\n[General]\nsCharGenQuest=00102037\n")
        self.assertFalse(nvforever.ttw_start_set(h))
        self.write("nvf-ttw/NVForever.ini", "[general]\nSCharGenQuest=001FFFF8\nSIntroMovie=\n")
        self.assertTrue(nvforever.ttw_start_set(h))
        self.assertEqual(nvforever.game_path(h), None)

    def test_ttw_on_without_its_start_warns(self):
        self.write("game/Data/TaleOfTwoWastelands.esm", _tes4("FalloutNV.esm"))
        warn = lambda: [t for s, t in self.m.preflight() if "TTW's start" in t]
        self.assertTrue(warn())
        self.write("nvf-home/NVForever.ini", "[Game]\nPath=%s\n[General]\nsCharGenQuest=001FFFF8\n" % self.game)
        self.assertFalse(warn())

    def test_courier_leftovers_in_data_are_named(self):
        src = self.write("home/courier/mods/Grim/NVSE/plugins/Scripts/gr_grim.txt", "; x")
        dst = os.path.join(self.game, "Data", "NVSE", "plugins", "Scripts", "gr_grim.txt")
        os.makedirs(os.path.dirname(dst))
        os.link(src, dst)
        self.write("game/Data/NVSE/plugins/Scripts/gr_own.txt", "; mine")       # not a Courier mod's
        self.assertEqual(self.m._courier_leftovers_in_data(), [os.path.join("NVSE", "plugins", "Scripts", "gr_grim.txt")])
        self.assertTrue(any("still in the game's Data" in t for s, t in self.m.preflight()))

    def test_keeps_nvforevers_own_plugins_and_backs_up_once(self):
        from folm_core import nvforever
        home = os.path.join(self.tmp, "nvf-home")
        own = self.write("nvf-home/plugins.txt", "; NVForever's own\n*FalloutNV.esm\n*OwnPage.esp\nQuest.esp\n")
        nvforever.write_plugins([("FalloutNV.esm", True), ("Quest.esp", True)], home)
        rows = nvforever.parse(open(own).read())
        self.assertEqual(rows, [("FalloutNV.esm", True), ("Quest.esp", True), ("OwnPage.esp", True)])
        self.assertIn("NVForever's own", open(own + ".folm-backup").read())
        nvforever.write_plugins([("FalloutNV.esm", True)], home)    # FOLM's own list: no new backup
        self.assertIn("NVForever's own", open(own + ".folm-backup").read())

    def test_turned_off_mods_plugins_leave_the_list(self):
        from folm_core import nvforever
        home = os.path.join(self.tmp, "nvf-home2")
        own = self.write("nvf-home2/plugins.txt", "*FalloutNV.esm\n*Mine.esp\n*OwnPage.esp\n")
        nvforever.write_plugins([("FalloutNV.esm", True)], home, managed=["mine.ESP"])
        self.assertEqual(nvforever.parse(open(own).read()), [("FalloutNV.esm", True), ("OwnPage.esp", True)])

    def test_removed_mods_plugins_leave_the_list(self):
        from folm_core import nvforever
        home = os.path.join(self.tmp, "nvf-home4")
        own = self.write("nvf-home4/plugins.txt", "*FalloutNV.esm\n*OwnPage.esp\n")
        self.write("nvf-home4/mods/Launcher Mod/Shared.esp", "x")             # a mod of the launcher's own
        nvforever.write_plugins([("FalloutNV.esm", True), ("Backpacks.esp", True), ("Shared.esp", True)], home)
        nvforever.write_plugins([("FalloutNV.esm", True)], home)              # Backpacks' mod left the profile
        self.assertEqual(nvforever.parse(open(own).read()),
                         [("FalloutNV.esm", True), ("Shared.esp", True), ("OwnPage.esp", True)])

    def test_enabled_mods_are_linked_into_nvforevers_mods_folder(self):
        from folm_core import nvforever
        mods = os.path.join(self.tmp, "folm-mods")
        for n in ("On", "Off", "Clash"):
            os.makedirs(os.path.join(mods, n))
        home = os.path.join(self.tmp, "nvf-home3")
        nvf_mods = os.path.join(home, "mods")
        os.makedirs(os.path.join(nvf_mods, "Clash"))                    # a real folder of NVForever's own
        os.makedirs(os.path.join(nvf_mods, "Own"))
        self.assertEqual(nvforever.link_mods(mods, ["On", "Off", "Clash"], home), (["Off", "On"], ["Clash"]))
        self.assertEqual(os.path.realpath(os.path.join(nvf_mods, "On")), os.path.realpath(os.path.join(mods, "On")))
        nvforever.link_mods(mods, ["On"], home)                          # turned off: its link goes
        self.assertEqual(sorted(os.listdir(nvf_mods)), ["Clash", "On", "Own"])
        self.assertFalse(os.path.islink(os.path.join(nvf_mods, "Clash")))

    def test_existing_settings_are_never_changed(self):
        from folm_core import nvforever
        ini = self.write("nvf-home/nvforever.ini", "[Game]\nPath=/elsewhere\n")
        self.assertFalse(nvforever.ensure_game_path(self.game, os.path.join(self.tmp, "nvf-home")))
        self.assertEqual(open(ini).read(), "[Game]\nPath=/elsewhere\n")
        self.assertTrue(any("/elsewhere" in t for s, t in self.m.preflight() if s == "error"))

    def test_dll_mods(self):
        from folm_core import nvforever
        kinds = self.m.nvf_kinds()
        self.assertEqual(kinds, {"NVHR": "dll-only", "Camera": "partly", "JIP LN": "builtin"})
        lines = nvforever.info_lines(nvforever.dll_report(self.m.mods_dir, self.m.enabled()))
        self.assertTrue(any("NVHR: won't do anything" in x for x in lines))
        self.assertTrue(any("Built into NVForever" in x and "JIP LN" in x for x in lines))

    def _fake_fnvtool(self, report, runner, fail=None):
        """A stand-in for NVForever's fnvtool beside the launcher: records its arguments, prints canned JSON."""
        d = os.path.dirname(self.sh)
        self.write(os.path.join(os.path.relpath(d, self.tmp), "schemas/fnv/x.json"), b"{}")
        rj, sj = os.path.join(self.tmp, "report.json"), os.path.join(self.tmp, "runner.json")
        with open(rj, "w") as fh:
            json.dump(report, fh)
        with open(sj, "w") as fh:
            json.dump(runner, fh)
        err = f"echo 'error: {fail}' >&2; exit 1\n" if fail else ""
        tool = os.path.join(d, "fnvtool")
        with open(tool, "w") as fh:
            fh.write(f"#!/bin/sh\nprintf '%s\\n' \"$@\" >> '{self.tmp}/fnvtool-args'\necho ==== >> '{self.tmp}/fnvtool-args'\n"
                     f"{err}case \"$2\" in report) cat '{rj}';; script-runner) cat '{sj}';; esac\n")
        os.chmod(tool, 0o755)
        self.m.set_nvforever_launcher(d)
        return tool

    def test_script_check_runs_nvforevers_fnvtool(self):
        from folm_core import nvforever
        self.write("home/nvforever/mods/Quest/NVSE/plugins/scripts/gr_quest.txt", b"; x")
        self.write("home/nvforever/mods/Quest/NVSE/user_defined_functions/QST/Go.gek", b"; x")
        report = {"format": "fnv.ext.report/1", "per_plugin": [
            {"plugin": "Quest.esp", "units_from_source": 3, "units_kept_bytes": 1,
             "failed": [{"unit": "QuestScript", "line": 7, "kind": "syntax"}],
             "unknown_functions": [{"name": "ySIGetTagTrait", "units": 2}], "unknown_enum_names": []},
            {"plugin": "DeadMoney.esm", "units_from_source": 1, "units_kept_bytes": 0, "failed": [],
             "unknown_functions": [], "unknown_enum_names": []}]}
        runner = {"schema": "fnv.ext.script_runner/1", "files": 1, "compiled": 0, "failed": 1,
                  "compile": [{"file": "gr_quest.txt", "ok": False, "error": "unknown function Foo"}],
                  "udf": {"files": 1, "failed": 0, "rows": [{"file": "QST\\Go.gek", "ok": True, "unknown": ["Bar"]}]}}
        self._fake_fnvtool(report, runner)
        r = self.m.nvf_script_check()
        with open(os.path.join(self.tmp, "fnvtool-args")) as fh:
            args = fh.read().split("====\n")
        rep, run = args[0].split("\n"), args[1].split("\n")
        self.assertEqual(rep[:2], ["ext", "report"])
        self.assertIn(os.path.join(self.m.mods_dir, "Quest", "Quest.esp"), rep)   # a mod's plugin by its path
        self.assertIn("FalloutNV.esm", rep)                                         # the game's by name
        self.assertNotIn(os.path.join(self.m.mods_dir, "Off Mod", "Off.esp"), rep)  # turned off: left out
        self.assertEqual(rep[rep.index("--schema") + 1], os.path.join(os.path.dirname(self.sh), "schemas", "fnv"))
        self.assertIn("--no-data-files", run)
        self.assertIn("--udf", run)
        self.assertIn(os.path.join(self.m.mods_dir, "Quest"), run)
        lines = nvforever.script_lines(r)
        text = "\n".join(lines)
        self.assertIn("Quest (Quest.esp): 1 of 4 script(s) won't compile in NVForever", text)
        self.assertIn("ySIGetTagTrait", text)
        self.assertIn("Quest: Script Runner file gr_quest.txt won't compile (unknown function Foo)", text)
        self.assertIn("Quest: QST\\Go.gek calls functions NVForever doesn't have yet: Bar", text)
        self.assertNotIn("DeadMoney", text)                                          # clean plugins aren't listed
        self.assertEqual(r["problem_mods"], ["Quest"])

    def test_script_check_all_clean_and_errors(self):
        from folm_core import nvforever
        from folm_core.manager import FolmError
        clean = {"per_plugin": [{"plugin": "Quest.esp", "units_from_source": 2, "units_kept_bytes": 0,
                                 "failed": [], "unknown_functions": [], "unknown_enum_names": []}]}
        self._fake_fnvtool(clean, {"files": 0, "compiled": 0, "failed": 0, "compile": [],
                                   "udf": {"files": 0, "failed": 0, "rows": []}})
        r = self.m.nvf_script_check()
        self.assertEqual(r["problem_mods"], [])
        self.assertTrue(any("every script compiles" in x for x in nvforever.script_lines(r)))
        self._fake_fnvtool(clean, {}, fail="Quest.esp requires master DeadMoney.esm, which is not in the load order")
        with self.assertRaises(FolmError) as e:
            self.m.nvf_script_check()
        self.assertIn("requires master DeadMoney.esm", str(e.exception))
        os.remove(os.path.join(os.path.dirname(self.sh), "fnvtool"))
        with self.assertRaises(FolmError) as e:
            self.m.nvf_script_check()
        self.assertIn("fnvtool", str(e.exception))

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_dll_only_mod_installs_turned_off(self):
        z = os.path.join(self.tmp, "Tick Fix.zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("NVSE/Plugins/nvtf.dll", "MZ")
        said = []
        name, _ = self.m.install(z, "Tick Fix", log=said.append)
        self.assertFalse(self.m.mod(name)["enabled"])
        self.assertTrue(any("left off" in x for x in said))

    def test_play_passes_the_mod_folders(self):
        with self.assertRaises(Exception):
            self.m.set_nvforever_launcher(os.path.join(self.tmp, "nothing-here"))
        self.assertTrue(any("doesn't know where NVForever is" in t for s, t in self.m.preflight()))
        self.assertEqual(self.m.set_nvforever_launcher(os.path.dirname(self.sh)), self.sh)
        self.m.deploy()
        r = self.m.play_watched()
        self.assertFalse(r["crashed"])
        out = os.path.join(self.tmp, "launched")
        for _ in range(50):
            if os.path.exists(out) and open(out).read().count("\n") > 1:
                break
            time.sleep(0.05)
        got = open(out).read().split("\n")
        self.assertEqual(got[0], os.path.dirname(self.sh))             # run from its own folder
        layers = [got[i + 1] for i, a in enumerate(got) if a == "--mod-layer"]
        self.assertEqual([os.path.basename(x) for x in layers], [n for n in self.m.enabled()])   # lowest first
        self.assertFalse(any(p[1] for p in self.m.preflight() if "isn't written" in p[1]))

    def test_launcher_mod_order_forms(self):
        from folm_core import nvforever
        mo2 = "+Top\r\n-Mid_separator\r\n-Off\r\n+Bottom\r\n"
        rows = nvforever.read_mod_order(mo2)
        self.assertEqual(rows, [("Bottom", True, False), ("Off", False, False), ("Mid", False, True), ("Top", True, False)])
        self.assertEqual(nvforever.mod_order_text(rows), mo2)                # round trip, winner on top
        old = "; comment\n% Group\n*Low\nHigh\n"
        self.assertEqual(nvforever.read_mod_order(old), [("Group", False, True), ("Low", True, False), ("High", False, False)])

    def test_deploy_writes_the_launchers_mod_list(self):
        from folm_core import nvforever
        h = os.environ["NVFOREVER_HOME"]
        self.write("nvf-home/mods/Their Mod/their.esp", _tes4("FalloutNV.esm"))
        self.write("nvf-home/mod-order.txt", "+Their Mod\r\n-Theirs_separator\r\n")
        self.m.set_enabled("Camera", False)
        self.m.deploy()
        rows = nvforever.read_mod_order_file(h)
        names = [m["name"] for m in self.m.mods()]
        self.assertEqual([r[0] for r in rows[:len(names)]], names)        # FOLM's order, lowest first
        self.assertIn(("Camera", False, False), rows)                     # off mods are listed, unticked
        self.assertTrue(os.path.islink(os.path.join(h, "mods", "Camera")))
        self.assertEqual(rows[len(names):], [("Theirs", False, True), ("Their Mod", True, False)])   # kept, on top
        self.assertEqual(self.m.nvf_import_launcher(), [])                # nothing changed since FOLM wrote it

    def test_changes_in_the_launcher_come_back(self):
        from folm_core import nvforever
        h = os.environ["NVFOREVER_HOME"]
        self.m.deploy()
        rows = nvforever.read_mod_order_file(h)
        rows = [r for r in rows if r[0] != "Quest"] + [("Quest", True, False)]    # Quest moved to the top
        rows = [(n, False if n == "NVHR" else on, s) for n, on, s in rows]       # NVHR unticked
        p = os.path.join(h, "mod-order.txt")
        with open(p, "w", newline="") as fh:
            fh.write(nvforever.mod_order_text(rows))
        os.utime(p, ns=(time.time_ns(), time.time_ns() + 5_000_000))
        pl = os.path.join(h, "plugins.txt")
        with open(pl, "w") as fh:
            fh.write("*FalloutNV.esm\n*DeadMoney.esm\n*Off.esp\nQuest.esp\n")
        os.utime(pl, ns=(time.time_ns(), time.time_ns() + 5_000_000))
        said = self.m.nvf_import_launcher()
        self.assertTrue(any("mod list" in s for s in said), said)
        self.assertTrue(any("plugin list" in s for s in said), said)
        self.assertEqual(self.m.mods()[-1]["name"], "Quest")
        self.assertFalse(self.m.mod("NVHR")["enabled"])
        self.assertIn("Quest.esp", self.m.cur["disabled_plugins"])
        self.assertNotIn("Off.esp", self.m.cur["disabled_plugins"])
        self.assertEqual(self.m.nvf_import_launcher(), [])                # taken once

    def test_play_opens_the_launcher(self):
        app = self.write("NVForever-0.9/nvforever-launcher",
                         f"#!/bin/sh\nprintf '%s\\n' app \"$@\" > '{self.tmp}/launched'\n")
        os.chmod(app, 0o755)
        self.m.set_nvforever_launcher(os.path.dirname(self.sh))
        self.m.deploy()
        self.m.play_watched()
        out = os.path.join(self.tmp, "launched")
        for _ in range(50):
            if os.path.exists(out) and open(out).read():
                break
            time.sleep(0.05)
        self.assertEqual(open(out).read().split(), ["app"])               # the launcher, no --mod-layer


    def test_overwrite_reaches_nvforever_last(self):
        """Overwrite (caught and tool-made files) wins over every mod in NVForever too: linked, and last."""
        from folm_core import nvforever
        h = os.environ["NVFOREVER_HOME"]
        self.write(os.path.join("home/nvforever/mods", self.m.overwrite_name, "Made.esp"), _tes4("FalloutNV.esm"))
        self.m.deploy()
        self.assertTrue(os.path.islink(os.path.join(h, "mods", self.m.overwrite_name)))
        rows = [r for r in nvforever.read_mod_order_file(h) if not r[2]]
        self.assertEqual(rows[len(self.m.mods())], (self.m.overwrite_name, True, False))
        self.assertEqual(self.m._nvf_layers()[-1], self.m.overwrite_dir)    # the --mod-layer way too

    def test_launcher_plugin_list_keeps_turned_off_mods_places(self):
        """NVForever's plugin list only has what it can load: a turned-off mod's plugin keeps its place."""
        h = os.environ["NVFOREVER_HOME"]
        self.m.set_enabled("Off Mod", False)
        self.m.cur["plugin_order"] = ["FalloutNV.esm", "DeadMoney.esm", "Off.esp", "Quest.esp"]
        self.m.save()
        self.m.deploy()
        before = list(self.m.cur["plugin_order"])
        self.assertIn("Off.esp", before)
        pl = os.path.join(h, "plugins.txt")
        with open(pl, "w") as fh:
            fh.write("*FalloutNV.esm\n*Quest.esp\n*DeadMoney.esm\n")              # reordered in the launcher
        os.utime(pl, ns=(time.time_ns(), time.time_ns() + 5_000_000))
        self.assertTrue(self.m.nvf_import_launcher())
        order = self.m.cur["plugin_order"]
        self.assertLess(order.index("Quest.esp"), order.index("DeadMoney.esm"))  # the launcher's order is taken
        self.assertEqual(self.m.cur["plugin_order"].index("Off.esp"), before.index("Off.esp"))

    def test_launcher_installed_mods_are_listed_with_their_ticks(self):
        """Mods installed with NVForever's launcher (real folders there, not FOLM's links) come back with the
        launcher's order and ticks, for FOLM's mod list to show; a folder the list doesn't name is off."""
        from folm_core import nvforever
        h = os.environ["NVFOREVER_HOME"]
        self.m.deploy()
        for n in ("Zed Mod", "Alpha Mod", "Unlisted"):
            self.write(os.path.join("nvf-home/mods", n, "x.esp"), _tes4("FalloutNV.esm"))
        with open(os.path.join(h, "mod-order.txt"), "a") as fh:
            fh.write("-Alpha Mod\n+Zed Mod\n")
        rows = nvforever.launcher_mod_rows(self.m.mods_dir)
        names = [n for n, _ in rows]
        self.assertEqual(set(names), {"Zed Mod", "Alpha Mod", "Unlisted"})
        self.assertNotIn(self.m.mods()[0]["name"], names)                     # FOLM's own links aren't
        self.assertEqual(dict(rows), {"Zed Mod": True, "Alpha Mod": False, "Unlisted": False})
        self.assertEqual(names[-1], "Unlisted")                               # unnamed folders last

    def test_launcher_rows_for_gone_or_clashing_mods(self):
        """A launcher row for a folder that's gone is dropped (an unlinked FOLM mod's row would stay on top
        for good); the launcher's own folder with a FOLM mod's name keeps its row."""
        from folm_core import nvforever
        h = os.environ["NVFOREVER_HOME"]
        self.write("nvf-home/mods/Quest/own.esp", _tes4("FalloutNV.esm"))      # the launcher's own "Quest"
        self.write("nvf-home/mod-order.txt", "+Quest\r\n+Gone\r\n")
        self.m.deploy()
        names = [r[0] for r in nvforever.read_mod_order_file(h)]
        self.assertEqual(names.count("Quest"), 1)                               # the launcher's row stays
        self.assertNotIn("Gone", names)


class SteamLayouts(Temp):
    """Steam installed different ways: FOLM finds the game and starts it with each (distro check, 2026-12-04)."""

    def setUp(self):
        super().setUp()
        self.old = {k: os.environ.get(k) for k in ("HOME", "FOLM_HOME")}
        os.environ["HOME"] = os.path.join(self.tmp, "u")
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "folm")

    def tearDown(self):
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        super().tearDown()

    def test_flatpak_steam_and_its_second_library(self):
        from folm_core import manager, setupcheck
        root = "u/.var/app/com.valvesoftware.Steam/.local/share/Steam"
        lib2 = os.path.join(self.tmp, "games2")
        self.write(f"{root}/steamapps/libraryfolders.vdf",
                   f'"libraryfolders"\n{{\n "0"\n {{\n  "path" "{self.tmp}/{root}"\n }}\n'
                   f' "1"\n {{\n  "path" "{lib2}"\n }}\n}}\n')
        self.write("games2/steamapps/common/Fallout New Vegas/Data/FalloutNV.esm", b"TES4")
        libs = manager.steam_libraries()
        self.assertEqual(len(libs), 2)                           # the root's own library listed once
        self.assertIn(os.path.join(lib2, "steamapps"), libs)
        r = manager.Manager("courier").init()
        self.assertTrue(r["game_dir"].startswith(lib2))
        self.assertEqual(r["prefix"], os.path.join(lib2, "steamapps", "compatdata", "22380"))
        self.assertEqual(setupcheck.steam_kinds(), ["Flatpak Steam"])
        self.assertTrue(setupcheck.steam_present())

    # Bug report 2026-12-22 (Nexus): the Polish/Czech/Russian New Vegas is Steam app 22490, not 22380. FOLM started
    # 22380 ("No licenses") and wrote plugins.txt and the INI changes into 22380's Proton prefix.
    def _regional(self, folder="Fallout New Vegas", app=22490):
        apps = "u/.local/share/Steam/steamapps"
        self.write(f"{apps}/common/{folder}/Data/FalloutNV.esm", b"TES4")
        self.write(f"{apps}/common/{folder}/FalloutNV.exe", b"MZ")
        self.write(f"{apps}/appmanifest_{app}.acf",
                   f'"AppState"\n{{\n\t"appid"\t\t"{app}"\n\t"installdir"\t\t"{folder}"\n}}\n')
        os.makedirs(os.path.join(self.tmp, apps, "compatdata", str(app), "pfx/drive_c/users/steamuser"))
        return os.path.join(self.tmp, apps)

    def _started(self, m):
        from folm_core import manager
        with mock.patch.object(manager, "steam_command", side_effect=lambda a: ["true", str(a)]), \
                mock.patch.object(manager.subprocess, "Popen") as popen, mock.patch.object(m, "steam_fixes"):
            m.launch()
        return popen.call_args[0][0][1]

    def test_a_regional_copy_uses_its_own_steam_id(self):
        from folm_core import manager
        apps = self._regional()
        m = manager.Manager("courier")
        r = m.init()
        self.assertEqual(r["prefix"], os.path.join(apps, "compatdata", "22490"))
        self.assertEqual(m.data["steam_app_id"], 22490)
        self.assertEqual(self._started(m), "22490")

    def test_a_regional_copy_in_its_own_folder_is_found(self):
        from folm_core import manager
        apps = self._regional("Fallout New Vegas enplczru")
        r = manager.Manager("courier").init()
        self.assertEqual(r["game_dir"], os.path.join(apps, "common", "Fallout New Vegas enplczru"))
        self.assertEqual(r["prefix"], os.path.join(apps, "compatdata", "22490"))

    def test_the_usual_id_wins_when_both_copies_name_the_folder(self):
        from folm_core import manager
        self._regional()
        self.write("u/.local/share/Steam/steamapps/appmanifest_22380.acf", '"installdir"\t\t"Fallout New Vegas"\n')
        m = manager.Manager("courier")
        m.init()
        self.assertEqual(m.data["steam_app_id"], 22380)

    def test_a_setup_saved_with_the_wrong_steam_id_is_repaired(self):
        from folm_core import manager
        apps = self._regional()
        m = manager.Manager("courier")
        m.init()
        m.data.update(steam_app_id=22380, prefix=os.path.join(apps, "compatdata", "22380"))    # as FOLM 1.4.4 saved it
        m.save()
        with mock.patch.object(manager.Manager, "_true_app_id", lambda self: 22380):
            m.deploy()                                                                       # mods in, wrong prefix
        self.assertIn("22380", m.plugins_txt)
        self.assertEqual(self._started(m), "22490")                  # Play works even before the next Deploy
        self.assertTrue(any("22490" in p for p in m.pending_changes()), "Play must offer a Deploy")
        m.deploy()
        self.assertIn("/compatdata/22490/", m.plugins_txt)
        self.assertTrue(os.path.exists(m.plugins_txt))
        self.assertTrue(m.deployed)
        self.assertEqual(m.pending_changes(), [])

    def test_a_saved_id_stays_when_steam_does_not_say(self):
        from folm_core import manager
        apps = self._regional()
        m = manager.Manager("courier")
        m.init()
        os.remove(os.path.join(apps, "appmanifest_22490.acf"))
        m.deploy()
        self.assertEqual((m.data["steam_app_id"], self._started(m)), (22490, "22490"))

    def test_a_hand_picked_prefix_is_kept(self):
        from folm_core import manager
        self._regional()
        m = manager.Manager("courier")
        own = os.path.join(self.tmp, "my-prefix")
        m.init(prefix=own)
        m.data["steam_app_id"] = 22380
        m.save()
        m.deploy()
        self.assertEqual((m.data["steam_app_id"], m.data["prefix"]), (22490, own))

    def test_debian_layout_and_link_counted_once(self):
        from folm_core import manager, setupcheck
        self.write("u/.steam/debian-installation/steamapps/common/Fallout New Vegas/Data/x", b"")
        os.symlink(os.path.join(self.tmp, "u/.steam/debian-installation"), os.path.join(self.tmp, "u/.steam/steam"))
        self.assertEqual(len(manager.steam_roots()), 1)
        self.assertEqual(setupcheck.steam_kinds(), ["Steam (Debian/Ubuntu package)"])
        self.assertTrue(manager.Manager("courier").init()["game_dir"].endswith("Fallout New Vegas"))

    def test_launch_command_without_steam_on_path(self):
        from unittest import mock
        from folm_core import manager
        which = lambda tools: (lambda c: f"/usr/bin/{c}" if c in tools else None)
        with mock.patch("shutil.which", which({"steam", "xdg-open"})), \
                mock.patch.object(manager, "in_flatpak", return_value=False):
            self.assertEqual(manager.steam_command(22380), ["/usr/bin/steam", "-applaunch", "22380"])
        with mock.patch("shutil.which", which({"xdg-open"})), \
                mock.patch.object(manager, "in_flatpak", return_value=False):
            self.assertEqual(manager.steam_command(22380), ["/usr/bin/xdg-open", "steam://rungameid/22380"])
        with mock.patch("shutil.which", which({"steam", "flatpak", "xdg-open"})), \
                mock.patch.object(manager, "in_flatpak", return_value=True):     # FOLM's own Flatpak: the portal
            self.assertEqual(manager.steam_command(22380)[1], "steam://rungameid/22380")
        with mock.patch("shutil.which", which(set())):
            self.assertIsNone(manager.steam_command(22380))

    def test_doctor_names_folders_it_cant_open(self):
        from unittest import mock
        from folm_core import setupcheck
        here = self.write("lib/x", b"")
        with mock.patch.object(setupcheck, "in_flatpak", return_value=True):
            (path, fix), = setupcheck.unreachable([os.path.dirname(here), "/no/such/library"])
        self.assertEqual(path, "/no/such/library")
        self.assertIn("flatpak override --user --filesystem=/no/such/library io.github.JuneXenvette.FOLM", fix)
        self.assertTrue(any(t[0] == ("pgrep", "ps") and t[2] for t in setupcheck.TOOLS))   # needed, checked
        a, b = os.path.join(self.tmp, "a"), os.path.join(self.tmp, "b")
        os.makedirs(a), os.makedirs(b)
        self.assertTrue(setupcheck.hardlinks_ok(a, b))
        self.assertEqual(os.listdir(a) + os.listdir(b), [])                # leaves nothing behind
        self.assertIsNone(setupcheck.hardlinks_ok(a, "/no/such"))


WIZARD = r"""; Test Pack wizard (in the style of real FNV BAIN packages)
RequireVersions "1.4.0.525", "", "", "300"
SelectAll
DeSelectAll
SelectSubPackage "00 Core"
SelectEspm "TestPack.esp"
If DataFileExists("DeadMoney.esm")
    SelectSubPackage "30 Dead Money"
EndIf
SelectOne "Texture size?", \
    "|Medium", "Medium textures (for 2 GB of video memory)", "Wizard Images\medium.jpg", \
    "Large", "Large textures", "Wizard Images\large.jpg"
    Case "Medium"
        SelectSubPackage "10 Medium"
        Break
    Case "Large"
        SelectSubPackage "20 Large"
        Break
EndSelect
SelectMany "Extras:", \
    "|TTW patch", "Only with Tale of Two Wastelands", "", \
    "Extra plugin", "One more plugin", ""
    Case "TTW patch"
        SelectSubPackage "40 Patches"
        DeSelectEspm "Extra.esp"
        If GetEspmStatus("TaleOfTwoWastelands.esm") == 2
            Note "TTW found: the patch is on."
        Else
            DeSelectEspm "TTW Patch.esp"
            Note "No TTW: the patch is left out."
        EndIf
        Break
    Case "Extra plugin"
        SelectSubPackage "40 Patches"
        SelectEspm "Extra.esp"
        Break
    Default
        Note "No extras."
        Break
EndSelect
If CompareSEVersion("5.0") < 0
    Note "xNVSE is missing."
EndIf
EditINI "TestPack.ini", "General", "bFoo", 1
"""


class BainWizard(Temp):
    """wizard.txt in BAIN packages (folm_core/bainwizard.py)."""

    PKGS = ["00 Core", "10 Medium", "20 Large", "30 Dead Money", "40 Patches"]
    ESPMS = {"00 Core": ["TestPack.esp"], "40 Patches": ["TTW Patch.esp", "Extra.esp"]}

    def run_wiz(self, text, answers=None, env=None, packages=None, espms=None):
        from folm_core import bainwizard, fomod
        asked = []

        def chooser(step, group):
            asked.append(group)
            want = (answers or {}).get(group["name"])
            if want is None:
                return fomod.default_choice(group)
            return [i for i, p in enumerate(group["plugins"]) if p["name"] in want]
        r = bainwizard.run(text, packages or self.PKGS, espms or self.ESPMS, chooser, env or {}, self.tmp)
        return r, asked

    def test_defaults_and_conditions(self):
        env = {"data_file_exists": lambda p: p.lower() == "deadmoney.esm",
               "espm_status": lambda n: -1, "versions": {"game": "1.4.0.525", "se": "6.4.9", "wb": "314"}}
        img = self.write("Wizard Images/Medium.JPG", b"img")
        r, asked = self.run_wiz(WIZARD, env=env)
        self.assertEqual(r.packages(), ["00 Core", "10 Medium", "30 Dead Money", "40 Patches"])
        self.assertEqual(r.espms_off, {"ttw patch.esp", "extra.esp"})
        self.assertEqual(r.notes, ["No TTW: the patch is left out."])
        self.assertEqual(r.ini_edits, [("TestPack.ini", "General", "bFoo", "1")])
        self.assertEqual(asked[0]["type"], "SelectExactlyOne")
        self.assertEqual(asked[0]["plugins"][0]["image"], img)            # found whatever its case
        self.assertEqual(asked[0]["plugins"][0]["type"], "Recommended")   # "|Medium" = the default
        self.assertEqual(asked[1]["type"], "SelectAny")
        self.assertEqual(r.choices, {"Wizard/Texture size?": ["Medium"], "Wizard/Extras:": ["TTW patch"]})

    def test_other_answers(self):
        env = {"espm_status": lambda n: 2 if n == "TaleOfTwoWastelands.esm" else -1}
        r, _ = self.run_wiz(WIZARD, {"Texture size?": ["Large"], "Extras:": ["TTW patch", "Extra plugin"]}, env)
        self.assertEqual(r.packages(), ["00 Core", "20 Large", "40 Patches"])
        self.assertEqual(r.espms_off, set())                                 # both patches on
        self.assertIn("TTW found: the patch is on.", r.notes)
        self.assertIn("xNVSE is missing.", r.notes)                         # no SE version known
        r, _ = self.run_wiz(WIZARD, {"Texture size?": ["Large"], "Extras:": []}, env)
        self.assertIn("No extras.", r.notes)                                # Default runs when nothing matched

    def test_loops_variables_and_strings(self):
        text = r"""
total = 0
For i from 1 to 10 by 3
    total += i
EndFor
count = 0
For p in SubPackages
    If p ==: "40 PATCHES"
        Continue
    EndIf
    If startswith(p, "3")
        Break
    EndIf
    count++
EndFor
n = 0
While True
    n = n + 1
    If n >= 5
        Break
    EndIf
EndWhile
name = "Wizard Images\big.png"
If GetFilename(name) == "big.png" and len(name) == 21 and lower("ABC") == "abc" and name[0:6] == "Wizard"
    Note "strings " + str(total) + " " + str(count) + " " + str(n) + " " + str(2 ^ 3) + " " + str(7 / 2) + " " + str(6 / 2)
EndIf
If "medium" in: SubPackages | not False
    SelectSubPackage "10 medium"
EndIf
Exec "SelectEspm 'Extra.esp'"
RenameEspm "Extra.esp", "Extra - Renamed"
Return
SelectSubPackage "20 Large"
"""
        r, _ = self.run_wiz(text)
        self.assertEqual(r.notes, ["strings 22 3 5 8 3.5 3"])
        self.assertEqual(r.packages(), ["10 Medium"])
        self.assertEqual(r.renames, {"extra.esp": "Extra - Renamed.esp"})   # Return: nothing after it ran

    def test_cancel_and_errors(self):
        from folm_core import bainwizard
        with self.assertRaises(bainwizard.WizardCancel):
            self.run_wiz('If CompareGameVersion("1.5") < 0\n    Cancel "Needs a newer game"\nEndIf',
                         env={"versions": {"game": "1.4.0.525"}})
        for bad, where in (('SelectSubPackage "99 Nope"', "line 1"), ("If 1\nSelectAll", "line 1"),
                           ("\n\nfoo bar", "line 3"), ("x = (1 + 2", "line 1"), ("While 1\nEndWhile", "looping")):
            with self.assertRaises(bainwizard.WizardError) as cm:
                self.run_wiz(bad)
            self.assertIn(where, str(cm.exception))

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_install_through_the_manager(self):
        old = {k: os.environ.get(k) for k in ("FOLM_HOME", "FOLM_OFFLINE")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in old.items()])
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"
        from folm_core import detect, fomod
        from folm_core.manager import Manager
        self.write("game/Data/FalloutNV.esm", _tes4(master=True))
        self.write("game/Data/DeadMoney.esm", _tes4("FalloutNV.esm", master=True))
        m = Manager("courier")
        m.init(game_dir=os.path.join(self.tmp, "game"), prefix=os.path.join(self.tmp, "pfx"))
        z = os.path.join(self.tmp, "Test Pack-123-1-0.zip")
        files = {"wizard.txt": WIZARD, "00 Core/TestPack.esp": _tes4("FalloutNV.esm"),
                 "00 Core/TestPack.ini": "[General]\nbFoo=0\n", "10 Medium/Textures/a.dds": "medium",
                 "20 Large/Textures/a.dds": "large", "30 Dead Money/Textures/dm.dds": "dm",
                 "40 Patches/TTW Patch.esp": _tes4("FalloutNV.esm"), "40 Patches/Extra.esp": _tes4("FalloutNV.esm"),
                 "Wizard Images/medium.jpg": "img"}
        with zipfile.ZipFile(z, "w") as zf:
            for rel, data in files.items():
                zf.writestr("Test Pack/" + rel, data)
        info = detect.detect(z)
        self.assertEqual((info["type"], info["wizard"]), ("bain", "Test Pack/wizard.txt"))
        name, _ = m.install(z, "Test Pack")                       # no chooser: the wizard's defaults
        d = os.path.join(m.mods_dir, name)
        self.assertEqual(sorted(deploy.walk_rel(d)), ["TestPack.esp", "TestPack.ini", "Textures/a.dds",
                                                      "Textures/dm.dds"])
        self.assertEqual(open(os.path.join(d, "Textures/a.dds")).read(), "medium")
        self.assertIn("bFoo=1", open(os.path.join(d, "TestPack.ini")).read())
        mod = m.mod(name)
        self.assertIn("No TTW", mod["notes"])
        self.assertEqual(mod["bain_choices"]["Wizard/Texture size?"], ["Medium"])
        # A reinstall replays the saved answers (Large this time, as if the player had picked it)
        # Saved answers replay (what a reinstall uses), and a changed answer is followed
        from folm_core import bainwizard
        saved = dict(mod["bain_choices"], **{"Wizard/Texture size?": ["Large"]})
        r = bainwizard.run(WIZARD, self.PKGS, self.ESPMS, fomod.replay_chooser(saved))
        self.assertIn("20 Large", r.packages())

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_broken_wizard_falls_back_to_the_package_list(self):
        old = os.environ.get("FOLM_HOME")
        self.addCleanup(lambda: os.environ.pop("FOLM_HOME", None) if old is None else
                        os.environ.__setitem__("FOLM_HOME", old))
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        from folm_core import fomod
        from folm_core.manager import Manager
        os.makedirs(os.path.join(self.tmp, "game", "Data"))
        m = Manager("wanderer")
        m.init(game_dir=os.path.join(self.tmp, "game"), prefix=os.path.join(self.tmp, "pfx"))
        z = os.path.join(self.tmp, "b.zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("wizard.txt", 'SelectSubPackage "77 Missing"\n')
            zf.writestr("00 Core/A.esp", "a")
            zf.writestr("10 B/B.esp", "b")
        said = []
        name, _ = m.install(z, "B", chooser=fomod.replay_chooser({"BAIN/Packages": ["00 Core", "10 B"]}),
                            log=said.append)
        self.assertTrue(any("wizard couldn't run" in x and "line 1" in x for x in said))
        self.assertEqual(sorted(os.listdir(os.path.join(m.mods_dir, name))), ["A.esp", "B.esp"])

    def test_what_a_real_wizard_needed(self):
        """Found by running Wrye Bash's own BAIN Wizard Demo (Nexus Oblivion 38857) on 2026-12-05."""
        text = "\n".join([
            ';; SelectOne "an old question, commented out",\\',     # a comment ending in \\ isn't continued
            'SelectMany "Test:", "|A", "", "", "Broken", "", ""',
            '    Case "A"',
            "        EditINI('TestPack.ini', 'General', 'bFoo', 1)",   # a command written like a call
            '        v = NeverSet',                                    # an unset name is empty
            '        Note "v=" + str(v) + " i=" + str(int("3.4")) + " f=" + str(float("Barq\'s"))',
            '        If CompareNVSEVersion("6.0") >= 0',              # each game's own name works
            '            Note "nvse ok"',
            '        EndIf',
            '        Break',
            '    Case "Broken"',
            '        If something is wrong. \\n Note "x"',           # unreadable, but only fails if reached
            '        Break',
            'EndSelect'])
        from folm_core import bainwizard
        r, asked = self.run_wiz(text, env={"versions": {"se": "6.4.9"}})
        self.assertEqual([g["name"] for g in asked], ["Test:"])
        self.assertEqual(r.ini_edits, [("TestPack.ini", "General", "bFoo", "1")])
        self.assertEqual(r.notes, ["v= i=3 f=0.0", "nvse ok"])
        with self.assertRaises(bainwizard.WizardError) as cm:
            self.run_wiz(text, {"Test:": ["Broken"]})
        self.assertIn("line 12", str(cm.exception))

    @unittest.skipUnless(shutil.which("7z"), "7z not installed")
    def test_simple_package_with_a_wizard(self):
        """Data files at the top with a wizard.txt beside them (no numbered folders): the wizard picks the
        plugins; the wizard's own files aren't installed."""
        old = {k: os.environ.get(k) for k in ("FOLM_HOME", "FOLM_OFFLINE")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in old.items()])
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"
        from folm_core import detect
        from folm_core.manager import Manager
        self.write("game/Data/FalloutNV.esm", _tes4(master=True))
        m = Manager("courier")
        m.init(game_dir=os.path.join(self.tmp, "game"), prefix=os.path.join(self.tmp, "pfx"))
        z = os.path.join(self.tmp, "Simple-1-0.zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("Wizard.txt", 'DeSelectAllEspms\nSelectEspm "Main.esp"\nNote "Thanks"\n')
            zf.writestr("Main.esp", _tes4("FalloutNV.esm"))
            zf.writestr("Optional.esp", _tes4("FalloutNV.esm"))
            zf.writestr("Textures/a.dds", "a")
            zf.writestr("Wizard Images/pic.png", "img")
        info = detect.detect(z)
        self.assertEqual((info["type"], info.get("simple"), info["options"]), ("bain", True, [""]))
        name, _ = m.install(z, "Simple")
        d = os.path.join(m.mods_dir, name)
        self.assertEqual(sorted(deploy.walk_rel(d)), ["Main.esp", "Textures/a.dds"])
        self.assertIn("Thanks", m.mod(name)["notes"])


class CommandLine(unittest.TestCase):
    def test_help_runs(self):
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        r = subprocess.run([sys.executable, os.path.join(here, "folm.py"), "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("doctor", r.stdout)


class SteamLaunchOptions(Temp):
    VDF = ('"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
           '\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t\t"22380"\n\t\t\t\t\t{\n'
           '\t\t\t\t\t\t"LastPlayed"\t\t"1"\n\t\t\t\t\t\t"cloud"\n\t\t\t\t\t\t{\n\t\t\t\t\t\t}\n'
           '\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n')

    def test_sound_fix(self):
        from folm_core import steamopts as so
        self.assertEqual(so.launch_options(self.VDF, 22380), "")
        self.assertIsNone(so.launch_options(self.VDF, 22370))
        t = so.set_launch_options(self.VDF, 22380, 'A="b c" %command%')
        self.assertEqual(so.launch_options(t, 22380), 'A="b c" %command%')
        self.assertIn('\t\t\t\t\t\t"LaunchOptions"', t)
        self.assertEqual(so.launch_options(so.set_launch_options(t, 22380, "x"), 22380), "x")
        self.assertEqual(so.with_fix("", "V", "60"), "V=60 %command%")
        self.assertEqual(so.with_fix("-nosplash", "V", "60"), "V=60 %command% -nosplash")
        self.assertEqual(so.with_fix("DXVK_HUD=1 %command%", "V", "60"), "V=60 DXVK_HUD=1 %command%")
        self.assertEqual(so.with_fix("V=30 %command%", "V", "60"), "V=30 %command%")
        self.assertEqual(so.without_fix("V=60 %command%", "V"), "")
        self.assertEqual(so.without_fix("V=60 DXVK_HUD=1 %command%", "V"), "DXVK_HUD=1 %command%")

        cfg = os.path.join(self.tmp, "localconfig.vdf")
        open(cfg, "w").write(self.VDF)
        want = {"PULSE_LATENCY_MSEC": "60"}
        ours, note = so.sync(22380, want, set(), files=[cfg], running=True)       # Steam open: wait
        self.assertEqual((ours, note), (set(), None))
        ours, note = so.sync(22380, want, set(), files=[cfg], running=False)
        self.assertEqual(ours, {"PULSE_LATENCY_MSEC"})
        self.assertEqual(so.launch_options(open(cfg).read(), 22380), "PULSE_LATENCY_MSEC=60 %command%")
        self.assertTrue(os.path.exists(cfg + ".folm-backup"))
        self.assertEqual(so.sync(22380, want, ours, files=[cfg], running=False), (ours, None))
        ours, note = so.sync(22380, {}, ours, files=[cfg], running=False)           # turned off
        self.assertEqual(ours, set())
        self.assertEqual(so.launch_options(open(cfg).read(), 22380), "")
        open(cfg, "w").write(so.set_launch_options(self.VDF, 22380, "PULSE_LATENCY_MSEC=30 %command%"))
        ours, _ = so.sync(22380, want, set(), files=[cfg], running=False)           # the player's own: kept
        self.assertEqual(ours, set())
        self.assertEqual(so.launch_options(open(cfg).read(), 22380), "PULSE_LATENCY_MSEC=30 %command%")


    def test_gamemode_word_and_optimize(self):
        from unittest import mock
        from folm_core import optimize, steamopts as so
        self.assertEqual(so.with_fix("", "gamemoderun", None), "gamemoderun %command%")
        self.assertEqual(so.with_fix("V=60 %command% -x", "gamemoderun", None), "V=60 gamemoderun %command% -x")
        self.assertEqual(so.with_fix("gamemoderun %command%", "V", "60"), "V=60 gamemoderun %command%")
        self.assertEqual(so.without_fix("V=60 gamemoderun %command%", "gamemoderun"), "V=60 %command%")
        self.assertTrue(so.has("V=60 gamemoderun %command%", "gamemoderun"))
        self.assertFalse(so.has("V=60 %command%", "gamemoderun"))

        class Fake:
            edition, data = "courier", {"steam_fixes": []}
            SETTINGS = {k: (v if not isinstance(v, bool) else False, "") for k, _n, _w, v, _r in optimize.FIXES}
            vals = {}
            def setting(self, k):
                return self.vals.get(k, self.SETTINGS[k][0])
            def set_setting(self, k, v):
                self.vals[k] = v
        m = Fake()
        m.SETTINGS["fps_cap"] = (0, "")
        cfg = os.path.join(self.tmp, "localconfig.vdf")
        open(cfg, "w").write(self.VDF)
        with mock.patch.object(so, "config_files", lambda: [cfg]), \
                mock.patch.object(so, "gamemode_installed", lambda: False):
            rows = {r["key"]: r for r in optimize.check(m)}
            self.assertFalse(rows["gamemode"]["available"])
            self.assertEqual(rows["sound_fix"]["state"], "off")
            changed = optimize.apply(m, {"sound_fix": True, "fps_cap": True, "borderless": False})
            self.assertEqual(sorted(changed), ["fps_cap", "sound_fix"])
            self.assertEqual(m.setting("fps_cap"), 120)
            rows = {r["key"]: r for r in optimize.check(m)}
            self.assertIn("next time Steam is closed", rows["sound_fix"]["state"])
            self.assertTrue(rows["fps_cap"]["state"].startswith("on (120 FPS)"))
            optimize.apply(m, {"fps_cap": False})
            self.assertEqual(m.setting("fps_cap"), 0)
        # GameMode installed, but the account isn't in the "gamemode" group: it can't work, so not offered
        import grp
        fake_grp = type("G", (), {"gr_gid": 4242})()
        with mock.patch.object(so, "gamemode_installed", lambda: True), \
                mock.patch.object(grp, "getgrnam", lambda _n: fake_grp), \
                mock.patch.object(os, "getgroups", lambda: [1000]), mock.patch.object(os, "getgid", lambda: 1000):
            self.assertIn("gamemode", so.gamemode_why_not())
        with mock.patch.object(so, "gamemode_installed", lambda: True), \
                mock.patch.object(grp, "getgrnam", lambda _n: fake_grp), \
                mock.patch.object(os, "getgroups", lambda: [1000, 4242]):
            self.assertIsNone(so.gamemode_why_not())


class LookToolsHelp(Temp):
    def test_tool_versions(self):
        from folm_core import tools
        self.assertEqual(tools.version_in_name("xLODGen_beta_128.7z"), "beta 128")
        self.assertEqual(tools.version_in_name("FNVEdit 4.1.5f-34703-4-1-5f-1700000000.7z"), "4.1.5f")
        self.assertIsNone(tools.version_in_name("xLODGen.7z"))
        self.assertEqual(tools.version_in_name("xLODGen.132.7z"), "beta 132")
        d = os.path.join(self.tmp, "xlodgen", "xLODGen")
        os.makedirs(d)
        exe = os.path.join(d, "xLODGenx64.exe")
        open(exe, "wb").write(b"MZ")
        self.assertIsNone(tools.tool_version(os.path.dirname(d), exe))
        with open(os.path.join(d, "FNVLODGen_log.txt"), "w") as fh:
            fh.write("FNVLODGen 4.1.5o EXTREMELY EXPERIMENTAL Terrain LOD Beta x64 starting\n")
        self.assertEqual(tools.tool_version(os.path.dirname(d), exe), "4.1.5o")
        tools.save_version(os.path.dirname(d), "/dl/xLODGen beta 130.7z")       # the download's name wins
        self.assertEqual(tools.tool_version(os.path.dirname(d), exe), "beta 130")

    def test_game_colors_and_look(self):
        from folm_core import look
        ini = os.path.join(self.tmp, "FalloutPrefs.ini")
        with open(ini, "w") as fh:
            fh.write("[Interface]\niSystemColorPipboyRed=26\niSystemColorPipboyGreen=255\n"
                     "iSystemColorPipboyBlue=128\niSystemColorHUDMainRed=26\niSystemColorHUDMainGreen=255\n"
                     "iSystemColorHUDMainBlue=128\nuPipboyColor=452952319\nuHUDColor=785383423\n")
        c = look.game_colors(ini)
        self.assertEqual(c["Pip-Boy"], "#1aff80")
        self.assertEqual(c["HUD"], "#2ecfff")                          # the packed setting differs: both offered
        self.assertEqual(c["HUD (second setting)"], "#1aff80")
        self.assertNotIn("Pip-Boy (second setting)", c)                  # same color twice: offered once
        self.assertEqual(look.game_colors(os.path.join(self.tmp, "nope.ini")), {})
        self.assertEqual(look.resolve("game:HUD", c), "#2ecfff")
        self.assertEqual(look.resolve("game:Terminal", c), "")
        self.assertEqual(look.resolve("#C9A227", c), "#C9A227")
        self.assertEqual(look.load(self.tmp), look.DEFAULTS)
        look.save(self.tmp, dict(look.PRESETS["Pip-Boy"], junk=1))
        self.assertEqual(look.load(self.tmp)["tab"], "game:Pip-Boy")

    def test_low_memory_save(self):
        from folm_core import lowmemsave
        game = os.path.join(self.tmp, "game")
        data = os.path.join(game, "Data")
        saves = os.path.join(self.tmp, "Saves")
        os.makedirs(saves)
        self.assertIn("New Vegas", lowmemsave.why_not("wanderer", game, data))
        self.write("game/Data/NVSE/Plugins/jip_nvse.dll", b"MZ")
        self.assertEqual(lowmemsave.why_not("courier", game, data), "needs xNVSE")
        ver = ("VS_VERSION_INFO".encode("utf-16-le") + b"\0\0").ljust(36, b"\0")
        def dll(a, b, c):
            return b"MZ" + b"\0\0" + ver + struct.pack("<IIII", 0xFEEF04BD, 0x10000, a, (b << 16) | c)
        self.write("game/nvse_1_4.dll", dll(6, 1, 0))                      # 0.6.1.0
        self.assertIn("6.2.1 or newer", lowmemsave.why_not("courier", game, data))
        self.write("game/nvse_1_4.dll", dll(6, 4, 9))
        self.assertIsNone(lowmemsave.why_not("courier", game, data))
        script = lowmemsave.install(data)
        self.assertEqual(os.path.dirname(script), os.path.join(data, "NVSE", "Plugins", "scripts"))
        self.assertIn('con_Save "FOLM_LowMemory"', open(script).read())
        self.assertIn('MessageEx "FOLM: memory nearly full', open(script).read())
        self.assertNotIn("%", lowmemsave.MESSAGE)
        self.assertTrue(lowmemsave.installed(data))

        def game_saves():                                   # what the game does when it sees the request
            req = os.path.join(data, "FOLM", "save-now.txt")
            for _ in range(100):
                if os.path.exists(req):
                    break
                time.sleep(0.05)
            for ext in (".fos", ".nvse"):
                with open(os.path.join(saves, "FOLM_LowMemory" + ext), "wb") as fh:
                    fh.write(b"save")
        done = []
        sv = lowmemsave.Saver(data, saves, on_done=done.append, quiet=0.3)
        sv.start()
        threading.Thread(target=game_saves).start()
        for _ in range(100):
            if done:
                break
            time.sleep(0.1)
        self.assertTrue(done and sv.result and sv.result.startswith("FOLM_LowMemory_"), sv.problem)
        self.assertEqual(sorted(os.listdir(saves)), [sv.result + ".fos", sv.result + ".nvse"])
        self.assertFalse(os.path.exists(os.path.join(data, "FOLM")))     # the request is gone

    def test_help_files(self):
        from folm_core import helpdocs
        for name in ("faq", "resources"):
            cats = helpdocs.read(name)
            self.assertGreater(len(cats), 3, name)
            for cat, topics in cats:
                self.assertTrue(topics, f"{name}: {cat} has no topics")
                for title, body in topics:
                    self.assertTrue(body, f"{name}: {title} is empty")
        self.assertEqual(helpdocs.read("missing"), [])


if __name__ == "__main__":
    unittest.main()


class SettingsUndoAfterPurge(Temp):
    """2026-12-09: FOLM's NVTF.ini backup pointed into Data/NVSE/Plugins after a purge had removed that folder;
    moving it back crashed every deploy, which left the game folder purged."""

    def setUp(self):
        super().setUp()
        os.environ["FOLM_HOME"] = os.path.join(self.tmp, "home")
        os.environ["FOLM_OFFLINE"] = "1"
        from folm_core.manager import Manager
        self.game = os.path.join(self.tmp, "game")
        os.makedirs(os.path.join(self.game, "Data"))
        self.m = Manager("wanderer")
        self.m.init(game_dir=self.game, prefix=os.path.join(self.tmp, "pfx"))

    def tearDown(self):
        os.environ.pop("FOLM_HOME", None)
        os.environ.pop("FOLM_OFFLINE", None)
        super().tearDown()

    def test_backup_into_missing_folder(self):
        import json
        bak = os.path.join(self.m.dir, "backups", "NVTF.ini.folm-backup")
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        with open(bak, "w") as fh:
            fh.write("[DirectX]\n")
        gone = os.path.join(self.game, "Data", "NVSE", "Plugins", "NVTF.ini")
        with open(self.m.ini_state, "w") as fh:
            json.dump({"ini": [], "files": [{"path": gone, "backup": bak}]}, fh)
        self.m._game_settings(apply=False)                 # used to raise FileNotFoundError
        self.assertFalse(os.path.exists(bak))
        self.assertFalse(os.path.exists(gone))
        self.assertFalse(os.path.exists(self.m.ini_state))


class PlayWatchStop(unittest.TestCase):
    """Bug report 2026-12-21: after Play, FOLM stayed locked (and couldn't be closed) while its crash watch waited
    for a game it never saw. Stopping the watch must end play_watched at once, without a misleading report."""

    def test_stopping_the_watch_ends_play_without_a_report(self):
        from unittest import mock
        from folm_core import crash, manager
        fake = mock.Mock(nvf=False, data={"game_dir": "/nowhere"})
        fake.setting.return_value = False
        stopped = threading.Event()

        def watch(session, stop=None):
            while not stop():                      # a game FOLM never sees: only Stop ends this
                time.sleep(0.01)
            return False
        with mock.patch.object(manager, "in_flatpak", return_value=False), \
                mock.patch.object(crash, "start", return_value="/tmp/x"), \
                mock.patch.object(crash, "watch", side_effect=watch), \
                mock.patch.object(crash, "write_report") as report:
            threading.Timer(0.2, stopped.set).start()
            said = []
            r = manager.Manager.play_watched(fake, log=said.append, stop=stopped.is_set)
        report.assert_not_called()
        self.assertFalse(r["crashed"])
        self.assertIsNone(r["report"])
        self.assertTrue(any("Stopped watching" in s for s in said))
