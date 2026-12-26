"""The two retail editions. Their discs hold the same data; the EBOOTs differ in one edition constant."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITIONS = {
    "weiss": {"rom": ROOT / "rom/Weiss Schwarz Portable - Boost Weiss.iso", "id": "ULJS00422",
              "out": ROOT / "build/wsp_boost_weiss_en.iso"},
    "schwarz": {"rom": ROOT / "rom/Weiss Schwarz Portable - Boost Schwarz.iso", "id": "ULJS00420",
                "out": ROOT / "build/wsp_boost_schwarz_en.iso"},
}
