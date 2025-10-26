# test_deplacement_manuel.py

import time


def init_encoder():
    """Initialise l'encodeur et retourne l'instance."""
    try:
        from core.encoder_singleton import EncoderSingleton
        encoder = EncoderSingleton.get_instance()
        print("   ✓ Encodeur magnétique connecté")
        return encoder
    except:
        print("   ⚠ Encodeur non disponible - mesures manuelles uniquement")
        return None


def measure_with_encoder(encoder, start_position):
    """Mesure le déplacement avec l'encodeur."""
    if not encoder:
        return None

    try:
        current_position = encoder.get_position()
        delta = current_position - start_position

        # Gérer le passage par 0°
        if delta > 180:
            delta -= 360
        elif delta < -180:
            delta += 360

        return delta
    except:
        return None


def test_deplacement_directionnel():
    """Test de déplacement avec choix de direction et degrés."""

    print("=" * 60)
    print("TEST DE DÉPLACEMENT MANUEL DE LA COUPOLE")
    print("=" * 60)

    # Import du moteur
    from core.moteur import MoteurCoupole
    from core.config import MOTOR_GEAR_RATIO

    print(f"\n1. CONFIGURATION ACTUELLE:")
    print(f"   - Gear ratio config: {MOTOR_GEAR_RATIO}")

    # Initialiser l'encodeur
    encoder = init_encoder()

    # Initialiser le moteur
    moteur = MoteurCoupole()
    print(f"   - Gear ratio moteur: {moteur.gear_ratio}")
    print(f"   - Steps par tour complet: {moteur.steps_per_dome_revolution}")

    # Calcul théorique
    degrees_per_step = 360 / moteur.steps_per_dome_revolution
    print(f"   - Degrés par pas: {degrees_per_step:.6f}°")

    # Choix de la direction
    print("\n2. CHOIX DE LA DIRECTION:")
    print("   1. Horaire (CW)")
    print("   2. Anti-horaire (CCW)")
    dir_choice = input("   Direction (1/2): ")

    if dir_choice == "2":
        direction = -1
        dir_name = "ANTI-HORAIRE"
    else:
        direction = 1
        dir_name = "HORAIRE"

    # Choix du nombre de degrés
    print("\n3. CHOIX DU DÉPLACEMENT:")
    print("   1. 3 degrés")
    print("   2. 5 degrés")
    print("   3. 10 degrés")
    print("   4. Valeur personnalisée")
    deg_choice = input("   Choix (1/2/3/4): ")

    if deg_choice == "1":
        target_degrees = 3
    elif deg_choice == "2":
        target_degrees = 5
    elif deg_choice == "3":
        target_degrees = 10
    elif deg_choice == "4":
        try:
            target_degrees = float(input("   Nombre de degrés: "))
        except:
            target_degrees = 5
    else:
        target_degrees = 5

    # TEST DÉPLACEMENT
    print(f"\n4. TEST DÉPLACEMENT {target_degrees}° ({dir_name}):")
    steps_needed = int(target_degrees / degrees_per_step)
    print(f"   - Pas calculés pour {target_degrees}°: {steps_needed}")

    # Estimation du temps
    time_estimate = steps_needed * 0.004
    print(f"   - Durée estimée: {time_estimate:.1f} secondes")

    # Position initiale encodeur
    start_encoder_pos = None
    if encoder:
        start_encoder_pos = encoder.get_position()
        print(f"   - Position encodeur initiale: {start_encoder_pos:.2f}°")

    input(f"\n   MARQUEZ LA POSITION ACTUELLE!")
    input(f"   Appuyez sur ENTRÉE pour démarrer le déplacement de {target_degrees}°...")

    moteur.definir_direction(direction)
    start = time.time()

    # Exécution avec feedback
    for i in range(steps_needed):
        moteur.faire_un_pas(0.002)

        # Affichage progression tous les 10%
        if steps_needed > 100 and i % (steps_needed // 10) == 0:
            progress = (i / steps_needed) * 100
            print(f"   - Progression: {progress:.0f}%", end="")

            # Afficher position encodeur en temps réel si disponible
            if encoder and start_encoder_pos is not None:
                current_delta = measure_with_encoder(encoder, start_encoder_pos)
                if current_delta is not None:
                    print(f" | Encodeur: {current_delta:+.2f}°", end="")
            print()  # Nouvelle ligne

    duration = time.time() - start
    print(f"\n   - Déplacement terminé en {duration:.1f}s")
    print(f"   - Vitesse moyenne: {target_degrees / duration:.2f}°/s")

    # Mesure finale avec encodeur
    encoder_delta = None
    if encoder and start_encoder_pos is not None:
        encoder_delta = measure_with_encoder(encoder, start_encoder_pos)
        if encoder_delta is not None:
            print(f"   - Déplacement mesuré par ENCODEUR: {encoder_delta:+.2f}°")

    # Analyse du résultat
    print(f"\n5. MESURE DU DÉPLACEMENT RÉEL:")
    print(f"   Déplacement théorique: {target_degrees}° {dir_name}")

    if encoder_delta is not None:
        print(f"   Déplacement encodeur: {encoder_delta:+.2f}°")

    response = input("   Déplacement réel mesuré visuellement (en degrés, ou ENTRÉE pour utiliser encodeur): ")

    try:
        if response.strip() == "" and encoder_delta is not None:
            actual_movement = encoder_delta
            print(f"   Utilisation de la mesure encodeur: {actual_movement:+.2f}°")
        else:
            actual_movement = float(response)

            # Comparer avec encodeur si disponible
            if encoder_delta is not None:
                diff_encoder = abs(actual_movement - encoder_delta)
                if diff_encoder > 0.5:
                    print(f"   ⚠ Écart avec encodeur: {diff_encoder:.2f}°")

        # Vérifier le sens
        if (direction > 0 > actual_movement) or (direction < 0 < actual_movement):
            print("   ⚠️ ATTENTION: Le sens de rotation est inversé!")

        # Calculer l'erreur
        ratio_error = abs(actual_movement) / target_degrees
        print(f"\n   - Ratio mouvement: {ratio_error:.3f}x")

        if ratio_error < 0.5:
            print("   ⚠️ PROBLÈME: Mouvement insuffisant!")
            suggested_gear = moteur.gear_ratio / ratio_error
            print(f"   → Le gear ratio devrait être ~{suggested_gear:.0f}")
            print(f"   → Modifier MOTOR_GEAR_RATIO dans config.py")
        elif ratio_error > 1.5:
            print("   ⚠️ PROBLÈME: Mouvement excessif!")
            suggested_gear = moteur.gear_ratio / ratio_error
            print(f"   → Le gear ratio devrait être ~{suggested_gear:.0f}")
            print(f"   → Modifier MOTOR_GEAR_RATIO dans config.py")
        else:
            print("   ✓ Le gear ratio semble correct")

    except ValueError:
        print("   Valeur non reconnue")

    moteur.nettoyer()


def test_nombre_pas():
    """Test avec nombre de pas fixe."""

    print("\n" + "=" * 60)
    print("TEST AVEC NOMBRE DE PAS FIXE")
    print("=" * 60)

    from core.moteur import MoteurCoupole

    # Initialiser l'encodeur
    encoder = init_encoder()

    moteur = MoteurCoupole()
    degrees_per_step = 360 / moteur.steps_per_dome_revolution

    print(f"\nConfiguration:")
    print(f"- Gear ratio: {moteur.gear_ratio}")
    print(f"- Degrés par pas: {degrees_per_step:.6f}°")

    # Choix de la direction
    print("\nDirection:")
    print("1. Horaire")
    print("2. Anti-horaire")
    dir_choice = input("Choix (1/2): ")

    direction = -1 if dir_choice == "2" else 1
    dir_name = "ANTI-HORAIRE" if direction < 0 else "HORAIRE"

    # Nombre de pas
    print("\nNombre de pas:")
    print("1. 5 000 pas")
    print("2. 10 000 pas")
    print("3. 20 000 pas")
    print("4. Valeur personnalisée")
    step_choice = input("Choix (1/2/3/4): ")

    if step_choice == "1":
        num_steps = 5000
    elif step_choice == "2":
        num_steps = 10000
    elif step_choice == "3":
        num_steps = 20000
    elif step_choice == "4":
        try:
            num_steps = int(input("Nombre de pas: "))
        except:
            num_steps = 10000
    else:
        num_steps = 10000

    theoretical_degrees = num_steps * degrees_per_step
    time_estimate = num_steps * 0.004

    print(f"\nTest avec {num_steps} pas {dir_name}")
    print(f"Mouvement théorique: {theoretical_degrees:.2f}°")
    print(f"Durée estimée: {time_estimate:.0f}s ({time_estimate / 60:.1f} min)")

    # Position initiale encodeur
    start_encoder_pos = None
    if encoder:
        start_encoder_pos = encoder.get_position()
        print(f"Position encodeur initiale: {start_encoder_pos:.2f}°")

    input("\nMARQUEZ LA POSITION! Puis ENTRÉE pour démarrer...")

    moteur.definir_direction(direction)
    start = time.time()

    # Exécution avec progression
    for i in range(num_steps):
        moteur.faire_un_pas(0.002)

        # Affichage tous les 500 pas
        if i % 500 == 0:
            elapsed = time.time() - start
            if i > 0:
                rate = i / elapsed
                remaining = (num_steps - i) / rate
                print(f"  {i:6d}/{num_steps} pas - {elapsed:.1f}s écoulées", end="")

                # Afficher progression encodeur
                if encoder and start_encoder_pos is not None:
                    current_delta = measure_with_encoder(encoder, start_encoder_pos)
                    if current_delta is not None:
                        print(f" - Encodeur: {current_delta:+.2f}°", end="")

                print(f" - {remaining:.1f}s restantes")

    duration = time.time() - start
    print(f"\nTerminé en {duration:.1f}s")
    print(f"Mouvement théorique: {theoretical_degrees:.2f}°")

    # Mesure finale encodeur
    encoder_delta = None
    if encoder and start_encoder_pos is not None:
        encoder_delta = measure_with_encoder(encoder, start_encoder_pos)
        if encoder_delta is not None:
            print(f"Mouvement encodeur: {encoder_delta:+.2f}°")

    response = input("Mouvement réel observé visuellement (en degrés, ou ENTRÉE pour valider valeur encodeur): ")

    try:
        if response.strip() == "" and encoder_delta is not None:
            actual = encoder_delta
            print(f"Utilisation mesure encodeur: {actual:+.2f}°")
        else:
            actual = float(response)

            if encoder_delta is not None:
                diff = abs(actual - encoder_delta)
                if diff > 0.5:
                    print(f"⚠ Écart avec encodeur: {diff:.2f}°")

        correction_factor = actual / theoretical_degrees

        print(f"\nAnalyse:")
        print(f"- Facteur de correction: {correction_factor:.3f}")

        if correction_factor < 0.5 or correction_factor > 2.0:
            new_gear = moteur.gear_ratio / correction_factor
            print(f"- ⚠️ Gear ratio corrigé suggéré: {new_gear:.0f}")
            print(f"- Modifier MOTOR_GEAR_RATIO = {new_gear:.0f} dans config.py")
        else:
            print("- Gear ratio semble correct")

    except:
        pass

    moteur.nettoyer()


def test_vitesse_siderale():
    """Test la vitesse de suivi sidéral avec encodeur."""

    print("\n" + "=" * 60)
    print("TEST VITESSE SIDÉRALE")
    print("=" * 60)

    from core.moteur import MoteurCoupole

    # Initialiser l'encodeur
    encoder = init_encoder()

    moteur = MoteurCoupole()

    # Vitesse sidérale : 15°/heure
    vitesse_deg_par_sec = 15.0 / 3600  # 0.00417°/s

    print(f"\nVitesse sidérale: {vitesse_deg_par_sec:.5f}°/s")
    print(f"Soit {vitesse_deg_par_sec * 60:.3f}°/min")

    # Durée du test
    print("\nDurée du test:")
    print("1. 2 minutes")
    print("2. 5 minutes")
    print("3. 10 minutes")
    dur_choice = input("Choix (1/2/3): ")

    if dur_choice == "1":
        test_duration = 120
    elif dur_choice == "2":
        test_duration = 300
    elif dur_choice == "3":
        test_duration = 600
    else:
        test_duration = 120

    theoretical_movement = vitesse_deg_par_sec * test_duration
    print(f"\nMouvement théorique attendu: {theoretical_movement:.2f}° en {test_duration}s")

    # Calculer le délai entre pas
    deg_per_step = 360 / moteur.steps_per_dome_revolution
    steps_per_sec = vitesse_deg_par_sec / deg_per_step
    delay = 1.0 / steps_per_sec if steps_per_sec > 0 else 1.0

    print(f"Pas par seconde: {steps_per_sec:.4f}")
    print(f"Délai entre pas: {delay * 1000:.1f}ms")

    # Position initiale encodeur
    start_encoder_pos = None
    if encoder:
        start_encoder_pos = encoder.get_position()
        print(f"Position encodeur initiale: {start_encoder_pos:.2f}°")

    input("\nMARQUEZ LA POSITION! ENTRÉE pour démarrer...")

    moteur.definir_direction(1)  # Toujours horaire pour sidéral
    start = time.time()
    steps_done = 0

    print("Suivi en cours...")
    last_report = start

    while time.time() - start < test_duration:
        moteur.faire_un_pas(delay)
        steps_done += 1

        # Rapport toutes les 30 secondes
        if time.time() - last_report > 30:
            elapsed = time.time() - start
            progress = (elapsed / test_duration) * 100
            print(f"  {progress:.0f}% - {elapsed:.0f}s/{test_duration}s", end="")

            # Afficher progression encodeur
            if encoder and start_encoder_pos is not None:
                current_delta = measure_with_encoder(encoder, start_encoder_pos)
                if current_delta is not None:
                    expected = vitesse_deg_par_sec * elapsed
                    print(f" | Encodeur: {current_delta:+.2f}° (attendu: {expected:.2f}°)", end="")
            print()

            last_report = time.time()

    duration = time.time() - start

    print(f"\nTest terminé après {duration:.1f}s")
    print(f"Pas effectués: {steps_done}")
    print(f"Mouvement théorique: {theoretical_movement:.3f}°")

    # Mesure finale encodeur
    encoder_delta = None
    if encoder and start_encoder_pos is not None:
        encoder_delta = measure_with_encoder(encoder, start_encoder_pos)
        if encoder_delta is not None:
            print(f"Mouvement encodeur: {encoder_delta:+.3f}°")

    response = input("Mouvement réel observé visuellement (en degrés, ou ENTRÉE pour valider valeur encodeur): ")

    try:
        if response.strip() == "" and encoder_delta is not None:
            actual = encoder_delta
            print(f"Utilisation mesure encodeur: {actual:+.3f}°")
        else:
            actual = float(response)

            if encoder_delta is not None:
                diff = abs(actual - encoder_delta)
                if diff > 0.5:
                    print(f"⚠ Écart avec encodeur: {diff:.3f}°")

        error = actual / theoretical_movement

        print(f"\nRatio d'erreur: {error:.3f}x")

        if error < 0.5:
            print("⚠️ La coupole va trop lentement!")
            new_gear = moteur.gear_ratio / error
            print(f"Gear ratio suggéré: {new_gear:.0f}")
        elif error > 1.5:
            print("⚠️ La coupole va trop vite!")
            new_gear = moteur.gear_ratio / error
            print(f"Gear ratio suggéré: {new_gear:.0f}")
        else:
            print("✓ Vitesse correcte")
    except:
        pass

    moteur.nettoyer()


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print(" DIAGNOSTIC MOTEUR COUPOLE AVEC ENCODEUR")
    print("=" * 60)
    print("\n1. Test déplacement par degrés (3/5/10° ou custom)")
    print("2. Test par nombre de pas (5k/10k/20k)")
    print("3. Test vitesse sidérale")
    print("4. Tous les tests")

    choice = input("\nChoix (1/2/3/4): ")

    if choice == "1":
        test_deplacement_directionnel()
    elif choice == "2":
        test_nombre_pas()
    elif choice == "3":
        test_vitesse_siderale()
    elif choice == "4":
        test_deplacement_directionnel()
        test_nombre_pas()
        test_vitesse_siderale()