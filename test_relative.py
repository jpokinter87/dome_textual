def diagnostic_mode_relatif():
    """
    Script de diagnostic pour identifier où est le problème.
    À exécuter sur le Raspberry Pi.
    """
    print("=== DIAGNOSTIC MODE RELATIF ===\n")

    # 1. Vérifier la config
    import json
    with open("data/config.json") as f:
        config = json.load(f)

    mode = config["site"].get("encoder_mode", "relative")
    print(f"1. Configuration encoder_mode: {mode}")
    print(f"   ✓ OK" if mode == "relative" else f"   ✗ ERREUR: devrait être 'relative'")

    # 2. Vérifier dome_control
    from core.tracking.dome_control import DomePositionTracker

    # Créer un mock encoder
    class MockEncoder:
        def get_position(self):
            return 230.6

    tracker = DomePositionTracker(MockEncoder(), encoder_mode="relative")
    tracker.initialize(47.4)

    print(f"\n2. Test DomePositionTracker:")
    print(f"   Encodeur à 230.6°, initialize(47.4°)")
    print(f"   encoder_offset = {tracker.encoder_offset:.1f}°")

    if tracker.encoder_mode == "relative" and abs(tracker.encoder_offset) < 0.1:
        print(f"   ✓ OK: Offset = 0 en mode relatif")
    else:
        print(f"   ✗ ERREUR: Offset devrait être 0 en mode relatif !")

    # 3. Vérifier la position retournée
    pos = tracker.get_current_azimuth()
    print(f"\n3. Position retournée: {pos:.1f}°")

    if abs(pos - 47.4) < 1.0:
        print(f"   ✓ OK: Position = azimut initial")
    else:
        print(f"   ✗ ERREUR: Devrait retourner 47.4°, pas {pos:.1f}°")

    # 4. Vérifier après mouvement
    tracker.encoder.position = 240.6  # +10°
    pos2 = tracker.get_current_azimuth()
    print(f"\n4. Après mouvement +10°: {pos2:.1f}°")

    if abs(pos2 - 57.4) < 1.0:
        print(f"   ✓ OK: Position = 47.4 + 10 = 57.4°")
    else:
        print(f"   ✗ ERREUR: Devrait être 57.4°, pas {pos2:.1f}°")

    print("\n" + "=" * 50)
    print("RÉSUMÉ:")
    print("Si des erreurs apparaissent, le mode relatif n'est pas correctement implémenté")


if __name__ == "__main__":
    diagnostic_mode_relatif()