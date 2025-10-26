#!/usr/bin/env python3
"""
Point d'entrée principal du système de suivi de coupole.
"""

import time
from core.hardware_detector import HardwareDetector
from core.ui.main_screen import DriftApp


def main():
    """Lance l'application après affichage du résumé matériel."""
    print("\n" + "=" * 60)
    print("OBSERVATOIRE - SUIVI COUPOLE")
    print("=" * 60)

    is_prod, hw_info = HardwareDetector.detect_hardware()

    if is_prod:
        print("✓ PRODUCTION")
        print(f"  {hw_info.get('rpi_model', 'RPi')}")
    else:
        print("⚠ SIMULATION")
        print(f"  {hw_info['system']}/{hw_info['machine']}")

    print("\n" + "=" * 60 + "\n")

    time.sleep(0.5)

    # Lancer l'application
    app = DriftApp()
    app.run()


if __name__ == "__main__":
    main()