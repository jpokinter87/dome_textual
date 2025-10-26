# 📝 Modifications de main_screen.py - Guide Ligne par Ligne

## Résumé des Changements

Le fichier `main_screen_fixed.py` contient toutes les modifications. Voici les changements principaux à reporter dans votre `main_screen.py` :

---

## 🔧 Modifications à Apporter

### 1. Dans la méthode `compose()` (lignes ~100-115)

**AJOUTER** après la ligne avec `Input(placeholder="Ex: M13, Vega, Jupiter", id="input_obj"),` :

```python
# NOUVEAU: Champ pour l'azimut monture
Static("Azimut monture (optionnel):", id="prompt_azimut"),
Input(placeholder="Ex: 317.0 (laisser vide = calculé auto)", id="input_azimut"),
```

**MODIFIER** la section des boutons pour ajouter le bouton recalibrer :

```python
yield Horizontal(
    Button("▶ Démarrer", id="btn_start", variant="success"),
    Button("⏹ Arrêter", id="btn_stop", variant="error"),
    Button("⚙ Config", id="btn_config", variant="primary"),
    Button("🔧 Recalibrer", id="btn_recalibrate", variant="warning"),  # NOUVEAU
    id="button_row"
)
```

**AJOUTER** après `yield Static("", id="parallax_info")` :

```python
yield Static("", id="sync_info")  # NOUVEAU: Info de synchronisation
```

---

### 2. Dans la méthode `on_mount()` (lignes ~125-140)

**AJOUTER** après les logs d'initialisation :

```python
# Message d'information sur la nouvelle fonctionnalité
self._append_log("ℹ️ NOUVEAU: Vous pouvez entrer l'azimut réel de la monture")
self._append_log("  pour une synchronisation précise au démarrage")
self._append_log("")
```

---

### 3. Dans la méthode `on_input_submitted()` (lignes ~180-195)

**AJOUTER** à la fin de la méthode (après le else final) :

```python
# NOUVEAU: Validation de l'azimut
elif event.input.id == "input_azimut":
    azimut_str = event.input.value.strip()
    if azimut_str:
        try:
            azimut = float(azimut_str)
            if 0 <= azimut < 360:
                self._append_log(f"✓ Azimut monture: {azimut:.1f}°")
            else:
                self._append_log("✗ Azimut doit être entre 0° et 360°")
        except ValueError:
            self._append_log("✗ Azimut invalide (entrez un nombre)")
```

---

### 4. Dans la méthode `on_button_pressed()` (lignes ~200-210)

**AJOUTER** après `elif event.button.id == "btn_config":` :

```python
elif event.button.id == "btn_recalibrate":  # NOUVEAU
    await self._handle_recalibrate()
```

---

### 5. Modifier la méthode `_handle_start()` (lignes ~212-250)

**AJOUTER** après la récupération de l'objet :

```python
# NOUVEAU: Récupérer l'azimut monture si fourni
azimut_str = self.query_one("#input_azimut", Input).value.strip()
azimut_monture = None

if azimut_str:
    try:
        azimut_monture = float(azimut_str)
        if not (0 <= azimut_monture < 360):
            self._append_log("⚠️ Azimut doit être entre 0° et 360°")
            return
        self._append_log(f"📐 Utilisation azimut monture: {azimut_monture:.1f}°")
    except ValueError:
        self._append_log("⚠️ Azimut invalide, utilisation du mode auto")
        azimut_monture = None
else:
    self._append_log("🤖 Mode automatique (azimut calculé)")
```

**MODIFIER** l'appel à `start()` :

```python
# Ancien:
success, msg = self.tracking_session.start(objet)

# Nouveau:
success, msg = self.tracking_session.start(objet, azimut_monture)
```

---

### 6. Ajouter la nouvelle méthode `_handle_recalibrate()` (après `_handle_start()`)

**AJOUTER** cette nouvelle méthode complète :

```python
async def _handle_recalibrate(self):
    """NOUVEAU: Recalibration de la synchronisation pendant le suivi."""
    if not self.tracking_session or not self.tracking_session.running:
        self._append_log("⚠️ Aucun suivi en cours à recalibrer.")
        return
    
    # Vérifier si la méthode recalibrer existe (nouvelle version du tracker)
    if not hasattr(self.tracking_session, 'recalibrer'):
        self._append_log("⚠️ Recalibration non supportée (mettre à jour tracker.py)")
        return
    
    # Demander le nouvel azimut
    azimut_str = self.query_one("#input_azimut", Input).value.strip()
    
    if not azimut_str:
        self._append_log("⚠️ Entrez l'azimut actuel de la monture pour recalibrer")
        return
    
    try:
        azimut_actuel = float(azimut_str)
        if not (0 <= azimut_actuel < 360):
            self._append_log("⚠️ Azimut doit être entre 0° et 360°")
            return
        
        # Effectuer la recalibration
        self._append_log(f"🔧 Recalibration avec azimut={azimut_actuel:.1f}°...")
        success, msg = self.tracking_session.recalibrer(azimut_actuel)
        
        if success:
            self._append_log(msg)
            self._append_log("✅ Recalibration effectuée avec succès")
        else:
            self._append_log(f"✗ Échec recalibration: {msg}")
            
    except ValueError:
        self._append_log("✗ Azimut invalide")
    except Exception as e:
        self._append_log(f"✗ Erreur recalibration: {str(e)}")
```

---

### 7. Dans la méthode `_stop_tracking()` (lignes ~320-340)

**AJOUTER** à la fin, avec les autres `.update("")` :

```python
self.query_one("#sync_info", Static).update("")  # NOUVEAU
```

---

### 8. Modifier la méthode `_update_status()` (lignes ~342-365)

**AJOUTER** après la définition de `parallax_text` :

```python
# NOUVEAU: Ligne de synchronisation
sync_text = ""
if hasattr(self.tracking_session, 'sync_manager'):
    # Version avec sync_manager
    if status.get('encoder_offset') is not None:
        sync_text = f"🔄 Offset enc={status['encoder_offset']:+.1f}°"
    if status.get('azimut_offset') is not None:
        sync_text += f" | Offset az={status['azimut_offset']:+.1f}°"
else:
    # Ancienne version
    if status.get('encoder_offset', 0) != 0:
        sync_text = f"🔄 Offset={status['encoder_offset']:.1f}°"
```

**AJOUTER** après les autres `.update()` :

```python
if sync_text:
    self.query_one("#sync_info", Static).update(sync_text)
```

---

## ✅ Vérification

Pour vérifier que les modifications sont correctes :

1. **Vérifier les nouveaux widgets** :
   - Le champ "Azimut monture" apparaît
   - Le bouton "🔧 Recalibrer" est visible
   - La ligne d'info sync s'affiche

2. **Tester la fonctionnalité** :
   - Entrer un objet (ex: "Jupiter")
   - Entrer un azimut (ex: "150.5")
   - Démarrer le suivi
   - Observer les logs de synchronisation

3. **Vérifier les logs** :
   ```
   📐 Utilisation azimut monture: 150.5°
   ✓ Suivi démarré : Jupiter
     Azimut calculé: 145.2°
     Azimut monture réel: 150.5°
     Offset encodeur: +xxx.x°
     Offset azimut: +5.3°
   ```

---

## 🎯 Points d'Attention

1. **Compatibilité** : Le code détecte automatiquement si le tracker a la nouvelle méthode `recalibrer()`
2. **Validation** : L'azimut est validé pour être entre 0° et 360°
3. **Interface** : Les nouveaux éléments s'intègrent dans le layout existant
4. **Logs** : Messages clairs pour guider l'utilisateur

---

## 📝 Résumé des Lignes Modifiées

| Section | Lignes Approx. | Type de Modification |
|---------|---------------|---------------------|
| compose() | 100-115 | Ajout champs et bouton |
| on_mount() | 125-140 | Ajout message info |
| on_input_submitted() | 180-195 | Ajout validation azimut |
| on_button_pressed() | 200-210 | Ajout handler recalibrer |
| _handle_start() | 212-250 | Ajout gestion azimut |
| _handle_recalibrate() | Nouvelle | Nouvelle méthode |
| _stop_tracking() | 320-340 | Ajout reset sync_info |
| _update_status() | 342-365 | Ajout affichage sync |

Total : ~100 lignes ajoutées/modifiées
