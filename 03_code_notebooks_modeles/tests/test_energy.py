"""Test de la mesure d'energie (src/energy.py) : a lancer depuis Jupyter ou `python tests/test_energy.py`.

Verifie que `track` ecrit une ligne exploitable dans un journal temporaire, sans toucher aux vrais resultats,
et que la mesure n'interrompt jamais le code mesure.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config, energy  # noqa: E402


def main():
    old = config.RESULTS
    with tempfile.TemporaryDirectory() as tmp:
        config.RESULTS = Path(tmp)
        try:
            with energy.track("test etape"):
                sum(i * i for i in range(200000))
            d = energy.load()
            assert len(d) == 1, "une ligne attendue"
            r = d.iloc[0]
            assert r.stage == "test etape" and r.duration_s > 0
            assert float(r.energy_kwh) >= 0 and float(r.emissions_kg) >= 0
            assert r.source in ("codecarbon", "estimation")
            s = energy.summary()
            assert list(s.columns) == ["stage", "duration_s", "energie_Wh", "CO2e_g", "source"]
            # une erreur dans le bloc mesure est propagee, et la ligne est quand meme ecrite
            try:
                with energy.track("test erreur"):
                    raise ValueError("voulu")
            except ValueError:
                pass
            assert len(energy.load()) == 2
        finally:
            config.RESULTS = old
    print("OK : test_energy")


if __name__ == "__main__":
    main()
