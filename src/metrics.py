import numpy as np


# Równy współczynnik błędów i jego próg
def eer(pos_scores, neg_scores):
    # Każdy wynik jako kandydat na próg
    thresholds = np.sort(np.concatenate([pos_scores, neg_scores]))
    best_diff, best_eer, best_t = None, None, None
    for t in thresholds:
        # Odrzucone pary prawdziwe
        frr = np.mean(pos_scores < t)
        # Przyjęte pary różne
        far = np.mean(neg_scores >= t)
        # Próg gdzie FAR i FRR są najbliżej
        if best_diff is None or abs(far - frr) < best_diff:
            best_diff, best_eer, best_t = abs(far - frr), (far + frr) / 2, t
    return best_eer, best_t


# Błędy przy z góry ustalonym progu
def far_frr(pos_scores, neg_scores, threshold):
    frr = np.mean(pos_scores < threshold)
    far = np.mean(neg_scores >= threshold)
    return far, frr