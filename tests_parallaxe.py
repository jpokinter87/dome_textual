import math
from datetime import datetime


def correction_azimut_simple(azimut, altitude, latitude_obs):
    """
    Calcule la correction d'azimut par projection vectorielle

    Args:
        azimut: azimut de l'objet en degrés (0° = Nord, 90° = Est)
        altitude: altitude de l'objet en degrés
        latitude_obs: latitude de l'observatoire en degrés

    Returns:
        correction en degrés à ajouter à l'azimut
    """
    Az = math.radians(azimut)
    h = math.radians(altitude)
    phi = math.radians(latitude_obs)

    d = 0.40  # déport en mètres
    R = 1.20  # rayon coupole en mètres

    # Direction de pointage (vecteur unitaire vers l'objet)
    x_obj = math.cos(h) * math.sin(Az)
    y_obj = math.cos(h) * math.cos(Az)
    z_obj = math.sin(h)

    # Direction de l'axe polaire (vers le pôle nord céleste)
    x_pole = 0
    y_pole = math.sin(phi)
    z_pole = math.cos(phi)

    # Produit vectoriel pour obtenir la direction du déport
    dx = y_pole * z_obj - z_pole * y_obj
    dy = z_pole * x_obj - x_pole * z_obj
    dz = x_pole * y_obj - y_pole * x_obj

    # Normalisation
    norm = math.sqrt(dx ** 2 + dy ** 2 + dz ** 2)
    if norm > 0:
        dx, dy, dz = dx / norm, dy / norm, dz / norm

    # Position du centre du tube
    x_tube = x_obj + d * dx
    y_tube = y_obj + d * dy

    # Azimut du tube
    azimut_tube = math.atan2(x_tube, y_tube)

    # Correction
    correction = math.degrees(azimut_tube - Az)

    # Normalisation entre -180 et +180
    if correction > 180:
        correction -= 360
    elif correction < -180:
        correction += 360

    return correction


def generer_tests_validation(latitude_obs):
    """
    Génère une batterie de tests pour validation terrain

    Args:
        latitude_obs: latitude de votre observatoire en degrés

    Returns:
        Liste de cas de test
    """
    tests = []

    # CAS 1: Objet au zénith (devrait donner correction proche de 0)
    tests.append({
        'nom': 'Zénith',
        'azimut': 180,
        'altitude': 90,
        'attendu': 'Correction ≈ 0° (objet au-dessus)',
        'critique': False
    })

    # CAS 2: Objet au méridien, altitude moyenne
    tests.append({
        'nom': 'Méridien Sud, h=45°',
        'azimut': 180,
        'altitude': 45,
        'attendu': 'Correction ≈ 0° (symétrie)',
        'critique': True
    })

    # CAS 3: Objet à l'Est, bas sur l'horizon
    tests.append({
        'nom': 'Est, h=30°',
        'azimut': 90,
        'altitude': 30,
        'attendu': 'Correction négative (tube décalé vers le Sud)',
        'critique': True
    })

    # CAS 4: Objet à l'Ouest, bas sur l'horizon
    tests.append({
        'nom': 'Ouest, h=30°',
        'azimut': 270,
        'altitude': 30,
        'attendu': 'Correction positive (tube décalé vers le Sud)',
        'critique': True
    })

    # CAS 5: Objet à l'Est, haut
    tests.append({
        'nom': 'Est, h=60°',
        'azimut': 90,
        'altitude': 60,
        'attendu': 'Correction négative mais < cas à h=30°',
        'critique': True
    })

    # CAS 6: Objet à l'Ouest, haut
    tests.append({
        'nom': 'Ouest, h=60°',
        'azimut': 270,
        'altitude': 60,
        'attendu': 'Correction positive mais < cas à h=30°',
        'critique': True
    })

    # CAS 7: Nord-Est
    tests.append({
        'nom': 'Nord-Est, h=40°',
        'azimut': 45,
        'altitude': 40,
        'attendu': 'Correction négative modérée',
        'critique': False
    })

    # CAS 8: Nord-Ouest
    tests.append({
        'nom': 'Nord-Ouest, h=40°',
        'azimut': 315,
        'altitude': 40,
        'attendu': 'Correction positive modérée',
        'critique': False
    })

    # CAS 9: Sud-Est
    tests.append({
        'nom': 'Sud-Est, h=40°',
        'azimut': 135,
        'altitude': 40,
        'attendu': 'Correction négative modérée',
        'critique': False
    })

    # CAS 10: Sud-Ouest
    tests.append({
        'nom': 'Sud-Ouest, h=40°',
        'azimut': 225,
        'altitude': 40,
        'attendu': 'Correction positive modérée',
        'critique': False
    })

    # CAS 11: Horizon Est
    tests.append({
        'nom': 'Horizon Est, h=15°',
        'azimut': 90,
        'altitude': 15,
        'attendu': 'Correction négative MAXIMALE',
        'critique': True
    })

    # CAS 12: Horizon Ouest
    tests.append({
        'nom': 'Horizon Ouest, h=15°',
        'azimut': 270,
        'altitude': 15,
        'attendu': 'Correction positive MAXIMALE',
        'critique': True
    })

    return tests


def executer_tests(latitude_obs):
    """
    Exécute la batterie de tests et affiche les résultats

    Args:
        latitude_obs: latitude de votre observatoire en degrés
    """
    tests = generer_tests_validation(latitude_obs)

    print(f"\n{'=' * 80}")
    print(f"BATTERIE DE TESTS - CORRECTION AZIMUT COUPOLE")
    print(f"Latitude observatoire: {latitude_obs}°")
    print(f"Déport télescope: 40 cm")
    print(f"Rayon coupole: 120 cm")
    print(f"{'=' * 80}\n")

    for i, test in enumerate(tests, 1):
        correction = correction_azimut_simple(
            test['azimut'],
            test['altitude'],
            latitude_obs
        )

        azimut_corrige = test['azimut'] + correction

        # Normalisation 0-360
        if azimut_corrige < 0:
            azimut_corrige += 360
        elif azimut_corrige >= 360:
            azimut_corrige -= 360

        critique_marker = " ⚠️ CRITIQUE" if test['critique'] else ""

        print(f"Test {i:2d}: {test['nom']}{critique_marker}")
        print(f"  Azimut objet:     {test['azimut']:6.1f}°")
        print(f"  Altitude objet:   {test['altitude']:6.1f}°")
        print(f"  Correction:       {correction:+6.2f}°")
        print(f"  Azimut coupole:   {azimut_corrige:6.1f}°")
        print(f"  Attendu:          {test['attendu']}")
        print()

    return tests


def generer_protocole_terrain(latitude_obs):
    """
    Génère un protocole de validation terrain étape par étape

    Args:
        latitude_obs: latitude de votre observatoire en degrés
    """
    print(f"\n{'=' * 80}")
    print(f"PROTOCOLE DE VALIDATION TERRAIN")
    print(f"{'=' * 80}\n")

    print("PRÉPARATION:")
    print("1. Assurez-vous que la monture est correctement alignée (mise en station)")
    print("2. Vérifiez que le télescope est bien équilibré")
    print("3. Ayez une lampe frontale à lumière rouge")
    print("4. Préparez un carnet pour noter les observations")
    print()

    print("TESTS PRIORITAIRES (à effectuer dans l'ordre):")
    print()

    # Tests critiques à faire en premier
    tests_critiques = [
        ("Méridien Sud, h=45°", 180, 45, "Pointez une étoile au méridien sud à 45° de hauteur"),
        ("Est, h=30°", 90, 30, "Pointez une étoile se levant à l'est à 30° de hauteur"),
        ("Ouest, h=30°", 270, 30, "Pointez une étoile se couchant à l'ouest à 30° de hauteur"),
    ]

    for i, (nom, az, alt, instruction) in enumerate(tests_critiques, 1):
        correction = correction_azimut_simple(az, alt, latitude_obs)
        az_corrige = az + correction
        if az_corrige < 0:
            az_corrige += 360
        elif az_corrige >= 360:
            az_corrige -= 360

        print(f"TEST CRITIQUE {i}: {nom}")
        print(f"  Instructions: {instruction}")
        print(f"  Azimut objet calculé: {az:.1f}°")
        print(f"  Altitude: {alt:.1f}°")
        print(f"  Correction théorique: {correction:+.2f}°")
        print(f"  Azimut coupole: {az_corrige:.1f}°")
        print(f"  Vérification:")
        print(f"    - Positionnez la coupole à {az_corrige:.1f}°")
        print(f"    - Vérifiez visuellement que le tube est bien centré dans la trappe")
        print(f"    - Notez si un ajustement manuel est nécessaire et de combien")
        print()

    print("\nTESTS COMPLÉMENTAIRES:")
    print("Une fois les tests critiques validés, testez d'autres positions")
    print("pour affiner le modèle si nécessaire.")
    print()

    print("\nVALIDATION EN SESSION RÉELLE:")
    print("1. Lancez une session de suivi sur un objet de plusieurs heures")
    print("2. Vérifiez régulièrement (toutes les 30 min) l'alignement du tube")
    print("3. Notez toute dérive ou désalignement")
    print("4. Comparez les corrections calculées vs réelles")
    print()


def generer_tableau_reference(latitude_obs):
    """
    Génère un tableau de référence rapide pour différentes positions

    Args:
        latitude_obs: latitude de votre observatoire en degrés
    """
    print(f"\n{'=' * 80}")
    print(f"TABLEAU DE RÉFÉRENCE RAPIDE")
    print(f"{'=' * 80}\n")

    print(f"{'Azimut':>8} | {'Altitude':>8} | {'Correction':>10} | {'Az Coupole':>11} | Position")
    print(f"{'-' * 8}-+-{'-' * 8}-+-{'-' * 10}-+-{'-' * 11}-+-{'-' * 20}")

    # Grille de positions
    azimuts = [0, 45, 90, 135, 180, 225, 270, 315]
    altitudes = [15, 30, 45, 60, 75]

    for alt in altitudes:
        for az in azimuts:
            correction = correction_azimut_simple(az, alt, latitude_obs)
            az_corrige = az + correction
            if az_corrige < 0:
                az_corrige += 360
            elif az_corrige >= 360:
                az_corrige -= 360

            # Position cardinale
            positions = {
                0: "N", 45: "NE", 90: "E", 135: "SE",
                180: "S", 225: "SW", 270: "W", 315: "NW"
            }
            pos = positions.get(az, "")

            print(f"{az:7.0f}° | {alt:7.0f}° | {correction:+9.2f}° | {az_corrige:10.1f}° | {pos}")
        print()


def analyser_symetrie(latitude_obs):
    """
    Analyse la symétrie des corrections pour validation

    Args:
        latitude_obs: latitude de votre observatoire en degrés
    """
    print(f"\n{'=' * 80}")
    print(f"ANALYSE DE SYMÉTRIE (validation du modèle)")
    print(f"{'=' * 80}\n")

    print("Les corrections doivent être symétriques autour du méridien:")
    print()

    altitudes_test = [30, 45, 60]

    for alt in altitudes_test:
        print(f"Altitude {alt}°:")

        # Est vs Ouest
        corr_est = correction_azimut_simple(90, alt, latitude_obs)
        corr_ouest = correction_azimut_simple(270, alt, latitude_obs)

        print(f"  Est (90°):   {corr_est:+7.2f}°")
        print(f"  Ouest (270°): {corr_ouest:+7.2f}°")
        print(f"  Symétrie: {abs(corr_est + corr_ouest) < 0.01} " +
              f"(différence: {abs(corr_est + corr_ouest):.4f}°)")

        # NE vs NO
        corr_ne = correction_azimut_simple(45, alt, latitude_obs)
        corr_no = correction_azimut_simple(315, alt, latitude_obs)

        print(f"  NE (45°):    {corr_ne:+7.2f}°")
        print(f"  NO (315°):   {corr_no:+7.2f}°")
        print(f"  Symétrie: {abs(corr_ne + corr_no) < 0.01} " +
              f"(différence: {abs(corr_ne + corr_no):.4f}°)")
        print()


# PROGRAMME PRINCIPAL D'EXÉCUTION
if __name__ == "__main__":
    # MODIFIEZ ICI AVEC VOTRE LATITUDE
    LATITUDE_OBSERVATOIRE = 44.25  # Exemple: 45°N (à adapter)

    print("\n" + "=" * 80)
    print("PROGRAMME DE VALIDATION - CORRECTION AZIMUT COUPOLE")
    print("=" * 80)

    # 1. Tests théoriques
    executer_tests(LATITUDE_OBSERVATOIRE)

    # 2. Analyse de symétrie
    analyser_symetrie(LATITUDE_OBSERVATOIRE)

    # 3. Tableau de référence
    generer_tableau_reference(LATITUDE_OBSERVATOIRE)

    # 4. Protocole terrain
    generer_protocole_terrain(LATITUDE_OBSERVATOIRE)

    print("\n" + "=" * 80)
    print("FIN DU PROGRAMME DE VALIDATION")
    print("=" * 80 + "\n")