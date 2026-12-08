import csv
import json
import random
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from src.dataset import DATA_DIR, SignaturePairs, ResampledPairs, make_augmentation
from src.model import SignatureNet, contrastive_loss
from src.metrics import eer, far_frr

# Foldery i pliki projektu
ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
RESULTS_FILE = ROOT / "results" / "experiments.csv"
FOLDS_FILE = DATA_DIR / "cv_folds.json"
# Stałe ziarno par walidacyjnych i testowych
EVAL_PAIRS_SEED = 123

# Ustawienia domyślne modelu końcowego
DEFAULTS = {
    "resample": True,
    "epochs": 30,
    "batch_size": 32,
    "lr": 1e-3,
    "weight_decay": 1e-4,
    "margin": 1.0,
    "dropout": 0.3,
    "embedding_dim": 128,
    "augment": True,
    "thickness": False,
    "background": True,
    "ink": True,
    "skilled_train": True,
    "skilled_val": True,
    "crop": "none",
    "size": (128, 256),
    "fold": None,
    "lr_schedule": None,
}

# Karta graficzna jeśli jest
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Pamięć gotowych zbiorów
_datasets = {}


# Zbiór tworzony tylko raz
def get_dataset(key, factory):
    if key not in _datasets:
        _datasets[key] = factory()
    return _datasets[key]


# Czyszczenie pamięci zbiorów
def clear_cache():
    _datasets.clear()


# To samo ziarno dla powtarzalnych wyników
def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


# Jedna epoka treningu
def train_one_epoch(model, loader, optimizer, margin):
    # Tryb treningu z porzucaniem
    model.train()
    total = 0.0
    for a, b, y in loader:
        a, b, y = a.to(DEVICE), b.to(DEVICE), y.to(DEVICE)
        # Zerowanie starych gradientów
        optimizer.zero_grad()
        # Odległości i strata dla porcji
        loss = contrastive_loss(model(a, b), y, margin)
        # Obliczenie gradientów
        loss.backward()
        # Zmiana wag
        optimizer.step()
        total += loss.item() * len(y)
    # Średnia strata z epoki
    return total / len(loader.dataset)


# Odległości dla całego zbioru bez gradientów
@torch.no_grad()
def scores(model, dataset, batch_size=64):
    # Tryb oceny bez porzucania
    model.eval()
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False)
    distances, labels = [], []
    for a, b, y in loader:
        distances.append(model(a.to(DEVICE), b.to(DEVICE)).cpu())
        labels.append(y)
    # Wynik jako minus odległość
    s = -torch.cat(distances).numpy()
    lab = torch.cat(labels).numpy()
    return s[lab == 1], s[lab == 0]


# Zbiory dla stałego podziału osób
def fixed_split_datasets(config, prep, suffix):
    # Zbiór treningowy
    if config["resample"] and config["skilled_train"]:
        train_set = get_dataset("train_resampled" + suffix, lambda: ResampledPairs("train", **prep))
    elif config["resample"]:
        train_set = get_dataset("train_bez_wykw" + suffix,
                                lambda: ResampledPairs("train", **prep, skilled_per_writer=0, random_per_writer=48))
    else:
        train_set = get_dataset("train_fixed" + suffix, lambda: SignaturePairs("train", **prep))

    # Zbiory walidacyjne do wyboru epoki i progu
    if config["skilled_val"]:
        val_types, threshold_types = ("genuine", "skilled", "random"), ("genuine", "skilled")
    else:
        val_types, threshold_types = ("genuine", "random"), ("genuine", "random")
    val_select = get_dataset("val_" + "_".join(val_types) + suffix,
                             lambda: SignaturePairs("val", val_types, **prep))
    val_threshold = get_dataset("val_" + "_".join(threshold_types) + suffix,
                                lambda: SignaturePairs("val", threshold_types, **prep))
    # Osobne zbiory testowe dla obu rodzajów fałszerstw
    test_skilled = get_dataset("test_skilled" + suffix,
                               lambda: SignaturePairs("test", ("genuine", "skilled"), **prep))
    test_random = get_dataset("test_random" + suffix,
                              lambda: SignaturePairs("test", ("genuine", "random"), **prep))
    return train_set, val_select, val_threshold, test_skilled, test_random


# Zbiory dla jednej części walidacji krzyżowej
def fold_datasets(config, prep, suffix):
    if not config["resample"]:
        raise ValueError("walidacja krzyżowa działa tylko z resample=True")
    with open(FOLDS_FILE) as f:
        fold = json.load(f)[config["fold"]]
    key = f"_fold{config['fold']}" + suffix

    if config["skilled_train"]:
        train_set = get_dataset("train" + key, lambda: ResampledPairs(writers=fold["train"], **prep))
    else:
        train_set = get_dataset("train_bez_wykw" + key,
                                lambda: ResampledPairs(writers=fold["train"], **prep,
                                                       skilled_per_writer=0, random_per_writer=48))
    # Pary walidacyjne i testowe losowane raz
    val_all = get_dataset("val" + key, lambda: ResampledPairs(writers=fold["val"], seed=EVAL_PAIRS_SEED, **prep))
    test_all = get_dataset("test" + key, lambda: ResampledPairs(writers=fold["test"], seed=EVAL_PAIRS_SEED, **prep))

    if config["skilled_val"]:
        val_select, val_threshold = val_all, val_all.only(("genuine", "skilled"))
    else:
        val_select = val_threshold = val_all.only(("genuine", "random"))
    return train_set, val_select, val_threshold, test_all.only(("genuine", "skilled")), test_all.only(("genuine", "random"))


# Cały eksperyment od treningu do zapisu wyników
def run_experiment(name, seed, **overrides):
    # Ustawienia domyślne nadpisane podanymi
    config = {**DEFAULTS, **overrides}
    if not config["resample"] and not config["skilled_train"]:
        raise ValueError("trening bez fałszerstw działa tylko z resample=True")
    set_seed(seed)

    # Ustawienia przygotowania obrazów
    prep = {"background": config["background"], "ink": config["ink"], "crop": config["crop"], "size": config["size"]}
    suffix = "_" + "_".join(f"{key}={value}" for key, value in prep.items())

    if config["fold"] is None:
        datasets = fixed_split_datasets(config, prep, suffix)
    else:
        datasets = fold_datasets(config, prep, suffix)
    train_set, val_select, val_threshold, test_skilled, test_random = datasets
    # Augmentacja tylko dla treningu
    train_set.transform = make_augmentation(config["thickness"]) if config["augment"] else None

    # Porcje po 32 pary w losowej kolejności
    train_loader = DataLoader(train_set, batch_size=config["batch_size"], shuffle=True)
    # Sieć z losowymi wagami i optymalizator Adam
    model = SignatureNet(config["embedding_dim"], config["dropout"]).to(DEVICE)
    optimizer = torch.optim.Adam(model.parameters(), lr=config["lr"], weight_decay=config["weight_decay"])
    
    # Opcjonalne zmniejszanie kroku uczenia
    if config["lr_schedule"] is None:
        scheduler = None
    elif config["lr_schedule"] == "cosine":
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=config["epochs"])
    else:
        raise ValueError(f"nieznany lr_schedule: {config['lr_schedule']}")

    # Plik modelu i historia treningu
    MODELS_DIR.mkdir(exist_ok=True)
    model_path = MODELS_DIR / f"{name}_seed{seed}.pt"
    history = {"train_loss": [], "val_eer": []}
    best_eer, best_epoch = 1.0, 0

    # Pętla epok
    for epoch in range(1, config["epochs"] + 1):
        # Nowe pary w każdej epoce
        if config["resample"]:
            train_set.resample(seed * 1000 + epoch)
        train_loss = train_one_epoch(model, train_loader, optimizer, config["margin"])
        if scheduler is not None:
            scheduler.step()
        # Błąd na walidacji po epoce
        val_eer, _ = eer(*scores(model, val_select))
        history["train_loss"].append(train_loss)
        history["val_eer"].append(val_eer)
        # Zapis modelu z najlepszej epoki
        if val_eer < best_eer:
            best_eer, best_epoch = val_eer, epoch
            torch.save(model.state_dict(), model_path)

    # Najlepszy model i próg z walidacji
    model.load_state_dict(torch.load(model_path, map_location=DEVICE))
    _, threshold = eer(*scores(model, val_threshold))

    # Wiersz z wynikami
    result = {
        "data": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "nazwa": name,
        "seed": seed,
        "najlepsza_epoka": best_epoch,
        "eer_walidacja": round(best_eer, 4),
    }
    # Ocena na obu zbiorach testowych
    for label, dataset in [("wykwalifikowane", test_skilled), ("losowe", test_random)]:
        pos, neg = scores(model, dataset)
        test_eer, _ = eer(pos, neg)
        far, frr = far_frr(pos, neg, threshold)
        result[f"eer_{label}"] = round(test_eer, 4)
        result[f"far_{label}"] = round(far, 4)
        result[f"frr_{label}"] = round(frr, 4)
    result["konfiguracja"] = json.dumps(config)

    # Dopisanie wyników do pliku CSV
    RESULTS_FILE.parent.mkdir(exist_ok=True)
    new_file = not RESULTS_FILE.exists()
    with open(RESULTS_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(result.keys()))
        if new_file:
            writer.writeheader()
        writer.writerow(result)

    # Krótkie podsumowanie na ekranie
    print(f"{name}, seed {seed}: najlepsza epoka {best_epoch}, EER test: "
          f"wykwalifikowane {result['eer_wykwalifikowane']:.1%}, losowe {result['eer_losowe']:.1%}")
    return result, history