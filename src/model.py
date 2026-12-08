import torch.nn as nn
import torch.nn.functional as F


# Blok splotowy z normalizacją, ReLU i zmniejszeniem
def conv_block(in_channels, out_channels, kernel_size):
    return nn.Sequential(
        # Splot z ramką zer, rozmiar mapy bez zmian
        nn.Conv2d(in_channels, out_channels, kernel_size,
                  padding=kernel_size // 2),
        # Wyrównanie skali wartości map
        nn.BatchNorm2d(out_channels),
        # Ujemne wartości na zero
        nn.ReLU(),
        # Zmniejszenie mapy o połowę
        nn.MaxPool2d(2),
    )


# Gałąź sieci syjamskiej
class SignatureNet(nn.Module):
    def __init__(self, embedding_dim=128, dropout=0.3):
        super().__init__()
        # Cztery bloki splotowe
        self.features = nn.Sequential(
            conv_block(1, 32, 5),
            conv_block(32, 64, 3),
            conv_block(64, 128, 3),
            conv_block(128, 128, 3),
        )
        # Uśrednienie każdej mapy do siatki 2 na 4
        self.pool = nn.AdaptiveAvgPool2d((2, 4))
        # Porzucanie części wartości w treningu
        self.dropout = nn.Dropout(dropout)
        # Warstwa liniowa 1024 na 128
        self.fc = nn.Linear(128 * 2 * 4, embedding_dim)

    # Obraz na wektor cech
    def embed(self, x):
        x = self.features(x)
        x = self.pool(x).flatten(1)
        x = self.fc(self.dropout(x))
        # Wektor o długości 1
        return F.normalize(x, dim=1)

    # Odległość między wektorami dwóch podpisów
    def forward(self, a, b):
        return F.pairwise_distance(self.embed(a), self.embed(b))


# Funkcja straty kontrastowej
def contrastive_loss(distance, label, margin=1.0):
    # Kara dla par tej samej osoby
    positive = label * distance.pow(2)
    # Kara dla par różnych bliżej niż margines
    negative = (1 - label) * F.relu(margin - distance).pow(2)
    # Średnia z porcji
    return (positive + negative).mean()