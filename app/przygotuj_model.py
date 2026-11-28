"""Wybór modelu do aplikacji i zapis progu decyzji.

Uruchamiać z głównego folderu projektu:
    python app/przygotuj_model.py
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.dataset import ResampledPairs
from src.metrics import eer, far_frr
from src.model import SignatureNet
from src.train import DEVICE, EVAL_PAIRS_SEED, FOLDS_FILE, MODELS_DIR, RESULTS_FILE, scores

SERIES = "cv50"
OUTPUT_FILE = ROOT / "app" / "model_aplikacji.json"
PAIR_TYPES = ("genuine", "skilled")

# 1. Wyniki 15 treningów końcowej serii
with open(RESULTS_FILE, encoding="utf-8") as f:
    rows = [r for r in csv.DictReader(f) if r["nazwa"].startswith(SERIES + "_fold")]
print(f"Znaleziono {len(rows)} treningów serii {SERIES}")

mean_skilled = np.mean([float(r["eer_wykwalifikowane"]) for r in rows])
mean_random = np.mean([float(r["eer_losowe"]) for r in rows])
print(f"Średni EER: wykwalifikowane {mean_skilled:.1%}, losowe {mean_random:.1%}")


# 2. Model, którego wynik jest najbliżej średniej
def distance_to_mean(row):
    return np.hypot(float(row["eer_wykwalifikowane"]) - mean_skilled,
                    float(row["eer_losowe"]) - mean_random)


best = min(rows, key=distance_to_mean)
fold = int(best["nazwa"].removeprefix(SERIES + "_fold"))
seed = int(best["seed"])
model_file = f"{best['nazwa']}_seed{seed}.pt"
config = json.loads(best["konfiguracja"])
prep = {"background": config["background"], "ink": config["ink"],
        "crop": config["crop"], "size": tuple(config["size"])}
print(f"Wybrany model: {model_file} (część {fold}, ziarno {seed}), EER test: "
      f"wykwalifikowane {float(best['eer_wykwalifikowane']):.1%}, losowe {float(best['eer_losowe']):.1%}")

# 3. Wczytanie modelu
model = SignatureNet(config["embedding_dim"], config["dropout"]).to(DEVICE)
model.load_state_dict(torch.load(MODELS_DIR / model_file, map_location=DEVICE))
model.eval()

# 4. Próg liczony tak jak w treningu: EER na walidacji (prawdziwe + wykwalifikowane)
with open(FOLDS_FILE) as f:
    fold_writers = json.load(f)[fold]
val_pairs = ResampledPairs(writers=fold_writers["val"], seed=EVAL_PAIRS_SEED, **prep).only(PAIR_TYPES)
val_eer, score_threshold = eer(*scores(model, val_pairs))
distance_threshold = float(-score_threshold)
print(f"Próg odległości: {distance_threshold:.4f} (EER walidacja {val_eer:.1%})")

# 5. Kontrola: FAR i FRR na teście z tym progiem mają się zgadzać z experiments.csv
test_pairs = ResampledPairs(writers=fold_writers["test"], seed=EVAL_PAIRS_SEED, **prep).only(PAIR_TYPES)
far, frr = far_frr(*scores(model, test_pairs), score_threshold)
print(f"Test teraz:          FAR {far:.4f}, FRR {frr:.4f}")
print(f"Test experiments.csv: FAR {float(best['far_wykwalifikowane']):.4f}, "
      f"FRR {float(best['frr_wykwalifikowane']):.4f}")

# 6. Zapis dla aplikacji
info = {
    "model": model_file,
    "seria": SERIES,
    "czesc": fold,
    "ziarno": seed,
    "prog_odleglosci": distance_threshold,
    "przygotowanie": prep,
    "embedding_dim": config["embedding_dim"],
    "dropout": config["dropout"],
    "eer_walidacja": round(float(val_eer), 4),
    "test": {key: float(best[key]) for key in
             ("eer_wykwalifikowane", "far_wykwalifikowane", "frr_wykwalifikowane",
              "eer_losowe", "far_losowe", "frr_losowe")},
}
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2, ensure_ascii=False)
print(f"Zapisano {OUTPUT_FILE}")