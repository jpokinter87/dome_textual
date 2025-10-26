"""
Fonctions utilitaires génériques.
"""


def wrap_deg(angle: float) -> float:
    """Normalise un angle entre 0 et 360 degrés."""
    a = angle % 360.0
    return a if a >= 0 else a + 360.0


def shortest_delta_deg(target: float, current: float) -> float:
    """
    Calcule le plus court déplacement angulaire pour aller de current à target.

    Returns:
        Angle entre -180 et +180 degrés
    """
    return (target - current + 540.0) % 360.0 - 180.0