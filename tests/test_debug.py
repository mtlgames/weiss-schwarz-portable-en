import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.append(str(Path(__file__).resolve().parents[1] / "tools/debug"))
import brp  # noqa: E402
import warp  # noqa: E402

NEWGAME_CHUNK = 1421  # bytes of LUA/NEWGAME.LUA, which the warp source overwrites


def test_name_hash_of_paths_the_game_loads():
    assert brp.name_hash("LUA/LOGO.LUA") == 0x3811122F
    assert brp.name_hash("lua/corestart.lua") == 0x884C7C39


def test_every_scene_source_fits_the_hooked_chunk():
    for name, (target, variables, route, want) in warp.scenes().items():
        if target != "-":
            assert len(warp.source(target, variables)) <= NEWGAME_CHUNK, name
        assert want == "-" or want.startswith("LUA/"), name
