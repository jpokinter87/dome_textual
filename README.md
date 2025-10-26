# 🌟 Système de Suivi Automatique de Coupole d'Observatoire

## 📋 Table des matières

1. [Vue d'ensemble](#vue-densemble)
2. [Caractéristiques](#caractéristiques)
3. [Prérequis](#prérequis)
4. [Installation](#installation)
5. [Configuration](#configuration)
6. [Utilisation](#utilisation)
7. [Architecture](#architecture)
8. [Matériel supporté](#matériel-supporté)
9. [Dépannage](#dépannage)
10. [Développement](#développement)
11. [FAQ](#faq)
12. [Licence](#licence)

---

## 🔭 Vue d'ensemble

Ce système permet le **suivi automatique** d'objets célestes en pilotant une coupole d'observatoire astronomique. Il synchronise la position de la trappe de la coupole avec le télescope monté sur une **monture équatoriale allemande** (Skywatcher EQ8), en tenant compte de la **parallaxe** due au déport du tube.

### Points clés

- ✅ **Correction automatique** de la parallaxe (déport de 40cm du tube)
- ✅ **Suivi d'étoiles, objets du ciel profond (Messier, NGC) et planètes**
- ✅ **Détection automatique** du matériel (Raspberry Pi / mode simulation)
- ✅ **Interface TUI moderne** avec Textual
- ✅ **Logs complets** pour analyse et débogage
- ✅ **Mode développement** fonctionnant sans matériel

---

## ⭐ Caractéristiques

### Suivi astronomique
- Calculs astronomiques précis (temps sidéral, coordonnées horizontales)
- Correction de la réfraction atmosphérique
- Support des éphémérides planétaires (Jupiter, Mars, Venus, etc.)
- Mise à jour en temps réel des positions des planètes

### Correction de parallaxe
- Calcul vectoriel de la parallaxe due à la monture équatoriale allemande
- Paramètres configurables : déport du tube (40cm), rayon de la coupole (120cm)
- Affichage en temps réel de la correction appliquée

### Interface utilisateur
- **Interface Textual** moderne et compacte (optimisée pour écran 1024x768)
- Validation d'objets à la volée (touche Entrée)
- Configuration ajustable (seuil, intervalle) via fenêtre modale
- Boutons colorés (vert/rouge) pour une meilleure ergonomie
- Zones d'information distinctes : statut, parallaxe, logs

### Matériel
- **Détection automatique** du Raspberry Pi
- Support encodeur magnétique **EMS22A** (SPI, 10 bits)
- Pilotage moteur pas-à-pas via GPIO
- **Mode simulation complet** pour développement à distance

### Logging
- Double journalisation (fichier + interface)
- Historique détaillé des corrections
- Horodatage précis
- Export JSON pour analyse

---

## 🔧 Prérequis

### Matériel (mode production)

- **Raspberry Pi** (3B+ ou supérieur recommandé)
- **Encodeur magnétique EMS22A** (10 bits, SPI)
- **Moteur pas-à-pas** pour la coupole
- **Driver moteur** compatible GPIO
- Coupole d'observatoire avec trappe motorisée

### Logiciel

#### Python
\`\`\`bash
Python 3.8 ou supérieur
\`\`\`

#### Dépendances Python
\`\`\`
textual>=0.47.0
spidev>=3.6
astropy>=5.0 (optionnel, pour calculs planétaires précis)
\`\`\`

#### Système (Raspberry Pi)
\`\`\`bash
### Activer SPI
sudo raspi-config
### Interface Options > SPI > Enable

### Vérifier que SPI est activé
ls /dev/spi*
### Devrait afficher: 
/dev/spidev0.0  /dev/spidev0.1
\`\`\`

---

### 4. Configurer le site

Éditez \`data/config.json\` avec les coordonnées de votre observatoire :

\`\`\`json
{
  "site": {
    "latitude": 45.764043,
    "longitude": 4.835659,
    "tz_offset": 1,
    "encoder_mode": "relative",
    "simulation": false,
    "deport_tube": 0.40,
    "rayon_coupole": 1.20
  }
}
\`\`\`

**Paramètres** :
- \`latitude\` : Latitude en degrés (N positif, S négatif)
- \`longitude\` : Longitude en degrés (E positif, O négatif)
- \`tz_offset\` : Décalage horaire par rapport à UTC (1 pour CET, 2 pour CEST)
- \`encoder_mode\` : \`"relative"\` (recommandé) ou \`"absolute"\`
- \`simulation\` : \`false\` pour production, \`true\` pour forcer la simulation
- \`deport_tube\` : Distance entre axe AD et centre du tube (mètres)
- \`rayon_coupole\` : Rayon de la coupole (mètres)

---

## 🚀 Utilisation

### Démarrage

\`\`\`bash
python main.py
\`\`\`

### Interface principale

\`\`\`
╔══════════════════════════════════════════════════════════════════════════╗
║                    OBSERVATOIRE - SUIVI COUPOLE                          ║
╚══════════════════════════════════════════════════════════════════════════╝

💻 Mode SIMULATION | x86_64

┌────────────────────────────────────────────────────────────────────────┐
│ Objet: [M13                                              ]             │
└────────────────────────────────────────────────────────────────────────┘

  ▶ Démarrer       ⏹ Arrêter       ⚙ Config

État : ⏳285s [SIM] Az=123.4° Alt=42.3° Dome=125.1°

Correction parallaxe : 📐 Δ=+1.67° | 123.4°→125.1°

Logs :
┌────────────────────────────────────────────────────────────────────────┐
│ === MODE SIMULATION ===                                                │
│ Plateforme: Linux/x86_64                                               │
│                                                                         │
│ ✓ Objet 'M13' trouvé (RA=250.42° DEC=36.46°)                          │
│   → Cliquez sur '▶ Démarrer' pour lancer le suivi                     │
└────────────────────────────────────────────────────────────────────────┘
\`\`\`

### Workflow typique

#### 1. **Recherche d'un objet**

\`\`\`
Objet: [Jupiter_]
\`\`\`

Appuyez sur **Entrée** pour valider. Le système affiche :

\`\`\`
✓ Objet 'Jupiter' trouvé (RA=74.43° DEC=22.15°)
  → Cliquez sur '▶ Démarrer' pour lancer le suivi
\`\`\`

#### 2. **Démarrage du suivi**

Cliquez sur **▶ Démarrer**. Le système affiche :

\`\`\`
==================================================
✓ Suivi démarré : Jupiter
  RA=74.43° DEC=22.15°
  Parallaxe initiale=-1.23°
  Position coupole : offset=127.45°
  ℹ️ Planète : position mise à jour en temps réel
Mode: SIM | Seuil=0.50° | Intervalle=300s
Déport=40cm | Rayon=120cm
==================================================
\`\`\`

#### 3. **Suivi en cours**

L'interface se met à jour chaque seconde :

\`\`\`
État : ⏳285s [SIM] Az=74.4° Alt=22.2° Dome=73.2°
Correction parallaxe : 📐 Δ=-1.23° | 74.4°→73.2°
\`\`\`

Toutes les 5 minutes (intervalle configurable), le système vérifie :

\`\`\`
[11:31:42] CHECK [SIM] Az=74.5° Δpar=-1.23° Az_corr=73.3°
  Alt=22.2° Dome=73.2° Δ=+0.13° Off=127.5°
  ✓ Correction: +0.13° (par=-1.23°) [SIM]
\`\`\`

#### 4. **Configuration**

Cliquez sur **⚙ Config** pour modifier :
- **Seuil de correction** : Écart minimal déclenchant une correction (degrés)
- **Intervalle** : Temps entre deux vérifications (secondes)

#### 5. **Arrêt du suivi**

Cliquez sur **⏹ Arrêter**. Une confirmation apparaît :

\`\`\`
⚠️ Voulez-vous vraiment arrêter le suivi ?
   [Oui]  [Non]
\`\`\`

---

## 🏗️ Architecture

### Structure du projet

\`\`\`
dome-tracking/
├── main.py                          # Point d'entrée
├── data/
│   ├── config.json                  # Configuration du site
│   └── messier_catalog.json         # Catalogue Messier
├── logs/                            # Logs générés
│   ├── textual_YYYYMMDD_HHMMSS.log
│   └── tracking_YYYYMMDD_HHMMSS.log
├── core/
│   ├── catalogue.py                 # Gestion catalogues (étoiles, Messier, NGC)
│   ├── moteur.py                    # Pilotage moteur pas-à-pas
│   ├── encoder_manager.py           # Gestion encodeur EMS22A
│   ├── encoder_singleton.py         # Singleton pour l'encodeur
│   ├── hardware_detector.py         # Détection automatique matériel
│   ├── tracking_logger.py           # Journalisation avancée
│   ├── observatoire/
│   │   ├── calculations.py          # Calculs astronomiques
│   │   └── ephemerides.py           # Éphémérides planétaires
│   ├── tracking/
│   │   ├── tracker.py               # Logique de suivi
│   │   └── dome_control.py          # Contrôle position coupole
│   ├── ui/
│   │   ├── main_screen.py           # Interface principale
│   │   ├── modals.py                # Fenêtres modales
│   │   └── styles.py                # Styles CSS
│   └── utils/
│       └── helpers.py               # Fonctions utilitaires
\`\`\`

### Modules principaux

#### \`core/observatoire/calculations.py\`
Calculs astronomiques de base :
- Temps sidéral local
- Conversion équatoriales → horizontales
- Correction de réfraction
- **Correction de parallaxe** (monture équatoriale)

#### \`core/observatoire/ephemerides.py\`
Calcul des positions planétaires :
- Utilise **Astropy** si disponible (précis)
- Fallback sur calculs simplifiés (approximatif)

#### \`core/tracking/tracker.py\`
Gestion d'une session de suivi :
- Initialisation position
- Vérifications périodiques
- Application des corrections
- Gestion des planètes (mise à jour temps réel)

#### \`core/tracking/dome_control.py\`
Gestion de la position de la coupole :
- Mode encodeur (relatif/absolu)
- Position logicielle de fallback
- Offset pour synchronisation

#### \`core/ui/main_screen.py\`
Interface utilisateur Textual :
- Gestion des événements
- Affichage temps réel
- Timers de mise à jour

---

## 🔌 Matériel supporté

### Encodeur : EMS22A

**Caractéristiques** :
- Type : Magnétique absolu
- Résolution : 10 bits (1024 positions)
- Interface : SPI
- Adresse : Bus 0, Device 0
- Vitesse : 1 MHz

**Connexions Raspberry Pi** :
\`\`\`
EMS22A          Raspberry Pi
------          ------------
VCC      →      3.3V (pin 1)
GND      →      GND (pin 6)
MISO     →      GPIO 9 (pin 21)
MOSI     →      GPIO 10 (pin 19)
SCK      →      GPIO 11 (pin 23)
CS       →      GPIO 8 (pin 24)
\`\`\`

**Configuration** :
\`\`\`python
# core/encoder_manager.py
SPI_BUS = 0
SPI_DEVICE = 0
SPI_SPEED_HZ = 1_000_000
SPI_MODE = 0b00
\`\`\`

### Moteur : Pas-à-pas

**Paramètres** :
- Pas par révolution coupole : 2230
- Direction : GPIO configurable
- Step : GPIO configurable
- Délai entre pas : 1.5ms

**Configuration** :
\`\`\`python
# core/moteur.py
steps_per_dome_revolution = 2230
\`\`\`

### Monture : Skywatcher EQ8

**Configuration optique** :
- Type : Équatoriale allemande
- Déport tube / axe AD : 40 cm
- Diamètre tube télescope : 40 cm

### Coupole

**Dimensions** :
- Diamètre : 240 cm
- Largeur trappe : 65 cm

---


## ❓ FAQ

### Puis-je utiliser ce système avec une monture azimutale ?

Non, la correction de parallaxe est spécifique aux **montures équatoriales allemandes**. Pour une monture azimutale, il faut :
1. Supprimer la correction de parallaxe
2. Utiliser directement \`calculer_coords_horizontales()\` au lieu de \`calculer_coords_horizontales_coupole()\`

### Le système fonctionne-t-il près du pôle céleste ?

Oui, mais les corrections seront plus fréquentes près du zénith. Un warning \`⚠️ZENITH\` s'affiche au-delà de 85° d'altitude.

### Puis-je suivre plusieurs objets simultanément ?

Non, une seule session de suivi à la fois. Pour changer d'objet :
1. Arrêter le suivi en cours
2. Entrer le nouvel objet
3. Redémarrer

### Quelle est la précision du suivi ?

- **Calculs astronomiques** : ~0.01° (36 secondes d'arc)
- **Encodeur EMS22A** : ~0.35° (résolution 10 bits)
- **Correction moteur** : Seuil configurable (par défaut 0.5°)
- **Parallaxe** : Précision ~0.05° (calcul vectoriel)

### Puis-je utiliser un autre encodeur ?

Oui, créez un nouveau \`EncoderManager\` avec votre protocole (I2C, SPI, etc.) en implémentant :
\`\`\`python
def start(self): ...
def stop(self): ...
def get_position(self) -> float: ...  # Retourne 0-360°
\`\`\`

### Comment calibrer l'encodeur ?

Méthode manuelle :
1. Positionner la coupole à un azimut connu (ex: Nord = 0°)
2. Lire la position encodeur
3. Calculer l'offset
4. Utiliser \`encoder.set_offset(offset_deg)\`

Le système utilise par défaut le **mode relatif** qui évite ce problème.

### Le système est-il compatible avec INDI/ASCOM ?

Pas directement. C'est un système **standalone** qui pilote directement le matériel. Une intégration INDI/ASCOM nécessiterait :
- Un serveur INDI pour la coupole
- Un driver ASCOM
- Une refactorisation de l'interface de contrôle

### Que faire si la coupole dérive pendant la nuit ?

Le système corrige automatiquement toutes les 5 minutes (configurable). Si la dérive persiste :
1. Vérifier la mécanique (friction, charge)
2. Réduire l'intervalle de correction
3. Vérifier l'encodeur (aimant, câblage)
4. Activer les logs détaillés pour analyse

---

## 🔄 Mises à jour

### Version 2.0.0 (Octobre 2025)
- ✨ Refactorisation complète de l'architecture
- ✨ Ajout correction de parallaxe pour monture équatoriale
- ✨ Support des planètes avec éphémérides
- ✨ Détection automatique du matériel
- ✨ Interface Textual modernisée
- ✨ Mode simulation complet
- 🐛 Corrections diverses

### Version 1.0.0
- Version initiale

---

**Bon suivi astronomique ! 🌠**
