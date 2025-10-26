#!/usr/bin/env python3
"""
Script de test de détection matérielle.
Peut être exécuté indépendamment pour diagnostiquer les problèmes.
"""

from core.hardware_detector import HardwareDetector
import sys


def main():
    print("\n" + "╔" + "═" * 78 + "╗")
    print("║" + " " * 20 + "TEST DE DÉTECTION MATÉRIELLE" + " " * 30 + "║")
    print("╚" + "═" * 78 + "╝\n")

    print("Analyse en cours...\n")

    is_prod, hw_info = HardwareDetector.detect_hardware()

    # Affichage du résumé
    print(HardwareDetector.get_hardware_summary(hw_info))

    # Sauvegarde du rapport
    print("\n" + "─" * 80)
    if HardwareDetector.save_detection_report(hw_info):
        print("✓ Rapport détaillé sauvegardé dans: logs/hardware_detection.txt")
    else:
        print("✗ Impossible de sauvegarder le rapport")

    print("─" * 80 + "\n")

    # Code de sortie
    if is_prod:
        print("✓ Le système est prêt pour le mode PRODUCTION")
        return 0
    else:
        print("⚠ Le système fonctionnera en mode SIMULATION")
        print("  Pour activer le mode production, assurez-vous que:")
        print("  - Le script s'exécute sur un Raspberry Pi")
        print("  - Les GPIO sont accessibles (permissions, modules kernel)")
        print("  - Le module RPi.GPIO est installé (pip install RPi.GPIO)")
        print("  - Le moteur est correctement câblé")
        return 1


if __name__ == "__main__":
    sys.exit(main())