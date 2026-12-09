import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch

# Folder projektu, żeby działały importy z src
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.dataset import ResampledPairs
from src.metrics import eer, far_frr
from src.model import SignatureNet
from src.train import DEVICE, EVAL_PAIRS_SEED, FOLDS_FILE, MODELS_DIR, RESULTS_FILE, scores

# Seria treningów 50 epok z walidacji krzyżowej
SERIES = "cv50"
# Plik z ustawieniami dla aplikacji
OUTPUT_FILE = ROOT / "app" / "model_aplikacji.json"
# Próg liczony na parach z fałszerstwami wykwalifikowanymi
PAIR_TYPES = ("genuine", "skilled")
# Docelowy błąd dla czułości łagodnej i ostrożnej
TARGET_ERROR = 0.05


# Jak daleko wynik treningu jest od średniej
def distance_to_mean(row, mean_skilled, mean_random):
    return np.hypot(float(row["eer_wykwalifikowane"]) - mean_skilled,
                    float(row["eer_losowe"]) - mean_random)


# Wyniki 15 treningów z pliku CSV
with open(RESULTS_FILE, encoding="utf-8") as f:
    rows = [r for r in csv.DictReader(f) if r["nazwa"].startswith(SERIES + "_fold")]
print(f"Znaleziono {len(rows)} treningów serii {SERIES}")

# Średni EER ze wszystkich treningów
mean_skilled = np.mean([float(r["eer_wykwalifikowane"]) for r in rows])
mean_random = np.mean([float(r["eer_losowe"]) for r in rows])
print(f"Średni EER: wykwalifikowane {mean_skilled:.1%}, losowe {mean_random:.1%}")

# Model z wynikiem najbliższym średniej
best = min(rows, key=lambda row: distance_to_mean(row, mean_skilled, mean_random))
fold = int(best["nazwa"].removeprefix(SERIES + "_fold"))
seed = int(best["seed"])
model_file = f"{best['nazwa']}_seed{seed}.pt"
# Ustawienia przygotowania obrazów tego modelu
config = json.loads(best["konfiguracja"])
prep = {"background": config["background"], "ink": config["ink"],
        "crop": config["crop"], "size": tuple(config["size"])}
print(f"Wybrany model: {model_file} (część {fold}, ziarno {seed}), EER test: "
      f"wykwalifikowane {float(best['eer_wykwalifikowane']):.1%}, losowe {float(best['eer_losowe']):.1%}")

# Wczytanie wybranego modelu
model = SignatureNet(config["embedding_dim"], config["dropout"]).to(DEVICE)
model.load_state_dict(torch.load(MODELS_DIR / model_file, map_location=DEVICE))
model.eval()

# Osoby walidacyjne z części tego modelu
with open(FOLDS_FILE) as f:
    fold_writers = json.load(f)[fold]
val_pairs = ResampledPairs(writers=fold_writers["val"], seed=EVAL_PAIRS_SEED, **prep).only(PAIR_TYPES)
# Próg w punkcie EER na walidacji
val_pos, val_neg = scores(model, val_pairs)
val_eer, score_threshold = eer(val_pos, val_neg)
# Zamiana wyniku na odległość
distance_threshold = float(-score_threshold)
print(f"Próg odległości: {distance_threshold:.4f} (EER walidacja {val_eer:.1%})")

# Kontrola na teście, wynik ma się zgadzać z plikiem CSV
test_all = ResampledPairs(writers=fold_writers["test"], seed=EVAL_PAIRS_SEED, **prep)
test_pos, test_neg = scores(model, test_all.only(PAIR_TYPES))
_, test_random = scores(model, test_all.only(("genuine", "random")))
far, frr = far_frr(test_pos, test_neg, score_threshold)
print(f"Test teraz:           FAR {far:.4f}, FRR {frr:.4f}")
print(f"Test experiments.csv: FAR {float(best['far_wykwalifikowane']):.4f}, "
      f"FRR {float(best['frr_wykwalifikowane']):.4f}")

# Progi trzech czułości
level_thresholds = {
    # Łagodna odrzuca 5% prawdziwych par z walidacji
    "lagodny": float(np.quantile(-val_pos, 1 - TARGET_ERROR)),
    "zrownowazony": distance_threshold,
    # Ostrożna przepuszcza 5% fałszerstw z walidacji
    "ostrozny": float(np.quantile(-val_neg, TARGET_ERROR)),
}
# Błędy każdej czułości na teście
levels = {}
for name, threshold in level_thresholds.items():
    level_far, level_frr = far_frr(test_pos, test_neg, -threshold)
    random_far, _ = far_frr(test_pos, test_random, -threshold)
    levels[name] = {"prog": threshold, "far_wykwalifikowane": round(float(level_far), 4),
                    "frr": round(float(level_frr), 4), "far_losowe": round(float(random_far), 4)}
    print(f"Poziom {name}: próg {threshold:.4f}, test FAR {level_far:.4f}, FRR {level_frr:.4f}, "
          f"FAR losowe {random_far:.4f}")

# Wszystko, czego potrzebuje aplikacja
info = {
    "model": model_file,
    "seria": SERIES,
    "czesc": fold,
    "ziarno": seed,
    "prog_odleglosci": distance_threshold,
    "poziomy": levels,
    "przygotowanie": prep,
    "embedding_dim": config["embedding_dim"],
    "dropout": config["dropout"],
    "eer_walidacja": round(float(val_eer), 4),
    "test": {key: float(best[key]) for key in
             ("eer_wykwalifikowane", "far_wykwalifikowane", "frr_wykwalifikowane",
              "eer_losowe", "far_losowe", "frr_losowe")},
}
# Zapis do pliku JSON
with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2, ensure_ascii=False)
print(f"Zapisano {OUTPUT_FILE}")
