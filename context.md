def calculer_coords_horizontales(ra_deg, dec_deg, date_heure):
    # 1. Angle horaire
    LST = calculer_temps_sideral(date_heure)
    HA = LST - ra_deg
    
    # 2. Altitude
    sin_alt = sin(lat) * sin(dec) + cos(lat) * cos(dec) * cos(HA)
    alt = asin(sin_alt)
    
    # 3. Azimut
    numerator = sin(HA)
    denominator = cos(HA) * sin(lat) - tan(dec) * cos(lat)
    az = atan2(numerator, denominator) + 180°
    
    # 4. Réfraction atmosphérique
    if alt > -0.5°:
        refraction = 1.02 / 60 / tan(alt + 10.3/60 / (alt + 5.11))
        alt += refraction
    
    return az % 360, alt
```

---

## 🎨 Interface Utilisateur (Textual)

### Layout Optimisé (1024x768)
```
┌──────────────────────────────────────────────────┐
│ Header (1 ligne)                                 │
├──────────────────────────────────────────────────┤
│ 🤖 PRODUCTION | RPi 5 | Enc:✓          (3 lignes)│
├──────────────────────────────────────────────────┤
│ Objet: [M13____________]               (5 lignes)│
├──────────────────────────────────────────────────┤
│ [▶ Démarrer] [⏹ Arrêter] [⚙ Config]   (3 lignes)│
├──────────────────────────────────────────────────┤
│ État : ⏳285s [PROD] Az=123° ...       (3 lignes)│
├──────────────────────────────────────────────────┤
│ Correction parallaxe : 📐 Δ=+1.67° ... (3 lignes)│
├──────────────────────────────────────────────────┤
│ Logs :                                           │
│ ┌──────────────────────────────────────────────┐ │
│ │ [11:30:15] ✓ Objet 'M13' trouvé              │ │
│ │ [11:30:20] Suivi démarré                     │ │
│ │ [11:35:20] CHECK Az=123.4° ...               │ │
│ │ ...                               (20 lignes) │ │
│ └──────────────────────────────────────────────┘ │
├──────────────────────────────────────────────────┤
│ Footer (1 ligne)                                 │
└──────────────────────────────────────────────────┘
Total: ~40 lignes (confortable pour 768px hauteur)
```

### Workflow Utilisateur

1. **Saisir objet** : Tape "Jupiter" + Entrée
2. **Validation** : "✓ Jupiter trouvé (RA=74.43° DEC=22.15°)"
3. **Démarrer** : Clic ▶ Démarrer (vert)
4. **Suivi actif** : Zones État + Parallaxe se remplissent, mises à jour chaque seconde
5. **Corrections auto** : Toutes les 5 minutes (configurable)
6. **Configuration** : Clic ⚙ Config → Modale seuil/intervalle
7. **Arrêt** : Clic ⏹ Arrêter (rouge) → Confirmation → Exit

---

## 🚀 Points d'Amélioration Futurs

### Fonctionnalités identifiées mais non implémentées

1. **Gestion du zénith (>85°)** :
   - Fonction `handle_zenith()` existe mais vide
   - À implémenter : Arrêt du suivi ou stratégie spécifique

2. **Historique des corrections** :
   - Logs JSON existent (`drift_corrections.json`)
   - Manque : Interface d'analyse/visualisation

3. **Calibration assistée de l'encodeur** :
   - Mode manuel : Pointer Nord, noter position, calculer offset
   - À ajouter : Procédure guidée dans l'UI

4. **Support INDI/ASCOM** :
   - Demandé par utilisateurs
   - Nécessite : Serveur INDI ou driver ASCOM
   - Refactorisation interface contrôle

5. **Graphiques de suivi** :
   - Courbe de dérive dans le temps
   - Heatmap des corrections par zone du ciel
   - Utiliser `matplotlib` ou `plotext` (TUI)

6. **Mode multi-objets** :
   - File d'attente d'objets à suivre
   - Transitions automatiques

7. **Alerte météo** :
   - Intégration API météo
   - Fermeture automatique si pluie/vent

---

## 📝 Instructions pour Nouvelle Session Claude

### À faire au début de la nouvelle conversation

**1. Commencez par :**
```
Bonjour Claude, je reprends un projet de développement d'un système de suivi 
de coupole d'observatoire astronomique. Voici le document de contexte complet 
du projet : [COLLEZ CE DOCUMENT]

J'aimerais discuter de [VOTRE SUJET SPÉCIFIQUE].
```

**2. Fournissez les fichiers pertinents selon votre besoin :**

Pour problèmes **calculs astronomiques** :
- `core/observatoire/calculations.py`
- `core/observatoire/ephemerides.py`

Pour problèmes **matériel/GPIO** :
- `core/moteur.py`
- `core/encoder_manager.py`
- `core/hardware_detector.py`

Pour problèmes **interface** :
- `core/ui/main_screen.py`
- `core/ui/modals.py`
- `core/ui/styles.py`

Pour problèmes **logique de suivi** :
- `core/tracking/tracker.py`
- `core/tracking/dome_control.py`

Pour problèmes **architecture globale** :
- `main.py`
- `README.md`

**3. Précisez le contexte d'utilisation :**
```
Configuration actuelle :
- Raspberry Pi : [5 Model B / 4 / 3B+ / autre]
- Encodeur : [EMS22A SPI / autre]
- Mode : [Production sur site / Développement à distance]
- Problème rencontré : [DESCRIPTION]
```

### Phrases clés pour réactiver le contexte

- "Je travaille sur le système de suivi de coupole avec correction de parallaxe"
- "Le projet refactorisé avec Textual pour Raspberry Pi 5"
- "Monture équatoriale allemande avec déport de 40cm"
- "Encodeur EMS22A en SPI et moteur pas-à-pas via lgpio"

---

## 📊 Métriques du Projet

### Taille du code
- **Lignes totales** : ~3000 lignes
- **Modules** : 15 fichiers Python
- **Plus gros fichier** : `main_screen.py` (~350 lignes)
- **Plus petit** : `helpers.py` (~15 lignes)

### Complexité
- **Calculs critiques** : 3 (temps sidéral, coords horizontales, parallaxe)
- **Dépendances externes** : 4 (textual, spidev, astropy, lgpio)
- **Modes de fonctionnement** : 2 (Production, Simulation)

### Tests
- Test hardware : `test_hardware.py` (détection matériel)
- Tests manuels fournis dans README
- Tests unitaires : À implémenter

---

## 🔗 Références Externes

### Bibliothèques utilisées
- **Textual** : https://textual.textualize.io/
- **Astropy** : https://www.astropy.org/
- **lgpio** : https://abyz.me.uk/lg/lgpio.html
- **spidev** : https://pypi.org/project/spidev/

### Documentation Raspberry Pi
- GPIO Pi 5 : https://www.raspberrypi.com/documentation/computers/raspberry-pi-5.html#gpio
- SPI : https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#spi-overview

### Ressources astronomiques
- Calculs de temps sidéral : USNO (US Naval Observatory)
- Formules de coordonnées : Jean Meeus "Astronomical Algorithms"
- Éphémérides : JPL Horizons / Astropy

---

## ✅ Checklist de Vérification

Avant de poser une question dans la nouvelle session, vérifiez :

- [ ] J'ai fourni le document de contexte complet
- [ ] J'ai précisé ma configuration matérielle (Pi 5/4/3, encodeur, etc.)
- [ ] J'ai indiqué si je suis en mode Production ou Simulation
- [ ] J'ai joint les fichiers source pertinents
- [ ] J'ai copié les messages d'erreur exacts (si applicable)
- [ ] J'ai décrit ce que j'ai déjà essayé

---

## 🎓 Glossaire Technique

| Terme | Définition |
|-------|-----------|
| **AD** | Ascension Droite (coordonnée équatoriale) |
| **DEC** | Déclinaison (coordonnée équatoriale) |
| **Az** | Azimut (coordonnée horizontale, 0°=Nord) |
| **Alt** | Altitude (coordonnée horizontale, 0°=horizon) |
| **Parallaxe** | Décalage apparent dû au déport du tube |
| **LST** | Local Sidereal Time (temps sidéral local) |
| **GMST** | Greenwich Mean Sidereal Time |
| **HA** | Hour Angle (angle horaire) |
| **JD** | Julian Date (jour julien) |
| **SPI** | Serial Peripheral Interface (bus série) |
| **GPIO** | General Purpose Input/Output |
| **TUI** | Text User Interface |
| **BCM** | Broadcom GPIO numbering (Pi) |

---

## 📞 Contact & Support (Template)

Pour les futures discussions :

**Format de question recommandé** :
```
Sujet : [Catégorie: Calculs/Matériel/UI/Architecture] - Titre court

Contexte :
- Raspberry Pi : [modèle]
- Mode : [Production/Simulation]
- Version code : [si plusieurs branches]

Problème :
[Description détaillée]

Ce que j'ai essayé :
1. ...
2. ...

Logs/Erreurs :
```
[Code ou message d'erreur]
```

Question spécifique :
[Votre question précise]