# VigieCam — visualisation de caméras RTSP
ATTENTION A KASPERSKY IL SUPPRIME L'INSTALLEUR !! 
Application Windows légère pour **regarder** tes caméras IP sans passer par un site web ni saisir
d'identifiants à chaque fois : tu l'ouvres, tes flux s'affichent. Aucun enregistrement, aucune
détection : Frigate garde ce rôle.

![Mosaïque 2×2 de VigieCam](docs/apercu-mosaique.png)

| Mode solo plein écran | Réglages |
| --- | --- |
| ![Plein écran](docs/apercu-solo.png) | ![Réglages](docs/apercu-reglages.png) |

- Moteur **libVLC** (le même que VLC) : décodage matériel, RTSP natif, latence de l'ordre de 200 à 400 ms.
- Pensé pour **Hikvision, Dahua, TP-Link Tapo** et une vingtaine d'autres marques.
- Mosaïques 1×1 à 4×4 **et dispositions à une grande vue** (1 + 2, 1 + 3, 1 + 4…),
  séparateurs à faire glisser à la souris, pagination, rotation automatique, mode solo
  plein écran, zone de notification.
- Mots de passe chiffrés (DPAPI Windows), jamais stockés en clair dans le fichier de configuration.

---

## 1. Installation

Deux façons, toutes deux **sans droits administrateur** :

| Méthode | Comment | Où c'est installé |
| --- | --- | --- |
| **`VigieCam-Setup.exe`** (recommandé) | Double-clic : un assistant s'ouvre (dossier d'installation, raccourci bureau, lancement à l'ouverture de session). Il pose les fichiers, un raccourci dans le menu Démarrer et une entrée de désinstallation. | `%LOCALAPPDATA%\Programs\VigieCam` |
| **Portable** | Décompresser `VigieCam-portable.zip` où tu veux et lancer `VigieCam.exe`. | dossier choisi |

En cas de blocage de l'exécutable, `Installer-VigieCam.cmd` fait la même installation par script
(secours).

L'installateur s'utilise aussi en ligne de commande :

```text
VigieCam-Setup.exe --silent             installation sans interaction
VigieCam-Setup.exe --target <dossier>   autre dossier d'installation
VigieCam-Setup.exe --uninstall          désinstallation (--silent pour ne rien demander)
```

Ensuite : clic droit sur `VigieCam.exe` (ou sur le raccourci) → **Épingler à la barre des tâches**.

> **Antivirus et SmartScreen.** Les binaires ne sont pas signés : certains antivirus (Kaspersky,
> Defender) mettent en quarantaine un `Setup.exe` qui embarque une archive de 220 Mo et se copie
> lui-même — c'est un faux positif connu. Dans ce cas : ajoute une exclusion sur le dossier de
> téléchargement (ou restaure le fichier depuis le journal de l'antivirus), puis relance. Si
> SmartScreen affiche un avertissement au premier lancement (binaire non signé), clique sur
> *Informations complémentaires* → *Exécuter quand même*.

**Prérequis :** Windows 10 ou 11 (64 bits). Rien d'autre : VLC n'a pas besoin d'être installé, le
moteur est livré avec l'application (dossier `vlc/` à côté de l'exécutable, ~220 Mo au total).

**Désinstallation :** Paramètres → Applications → *VigieCam*, ou `Desinstaller VigieCam.exe` du
dossier d'installation. La configuration dans `%APPDATA%\VigieCam` est conservée sauf demande
contraire.

## 2. Ajouter une caméra

1. Clique sur **+ Caméra** (ou `Ctrl+N`).
2. Choisis la **marque** : le chemin du flux est rempli automatiquement.
3. Renseigne l'**adresse IP**, l'**utilisateur** et le **mot de passe** de la caméra.
4. Clique sur **Tester le flux** : l'image doit apparaître à droite. Si elle s'affiche, c'est bon.
5. **Enregistrer**. La vignette apparaît dans la mosaïque.

Pour un NVR/DVR, indique le **canal** de la caméra (1 pour la première) et garde l'IP du NVR.

L'URL RTSP calculée est affichée en bas de la fenêtre, avec un bouton pour la copier : pratique pour
la reporter dans Frigate, go2rtc ou un autre outil.

### Marques et modèles pris en charge

| Marque / famille | Flux principal | Sous-flux | Remarques |
| --- | --- | --- | --- |
| Hikvision (IP, NVR, DVR) | `/Streaming/Channels/101` | `…102` | Canal 1 = « 101 », canal 2 = « 201 ». |
| Dahua (IP, NVR, XVR) | `/cam/realmonitor?channel=1&subtype=0` | `subtype=1` | |
| Amcrest, Lorex, Imou | idem Dahua | idem | |
| Annke, Swann, EZVIZ | idem Hikvision | idem | EZVIZ : mot de passe = code de vérification à 6 lettres. |
| TP-Link Tapo | `/stream1` | `/stream2` | RTSP à activer dans l'app Tapo (compte « caméra »). |
| TP-Link VIGI | `/stream1` | `/stream2` | |
| Reolink | `/h264Preview_01_main` | `…_sub` | Anciens firmwares : `/Preview_01_main`. |
| Uniview / UNV | `/media/video1` | `/media/video2` | |
| Axis | `/axis-media/media.amp` | variante 640×480 | |
| Hanwha / Wisenet / Samsung | `/profile2/media.smp` | `/profile3/media.smp` | |
| Vivotek | `/live.sdp` | `/live2.sdp` | |
| Foscam | `/videoMain` | `/videoSub` | |
| INSTAR | `/12` | `/11` | |
| Panasonic | `/MediaInput/h264/stream_1` | `…_2` | |
| Bosch | `/rtsp_tunnel?h26x=4&…` | — | |
| GeoVision | `/CH001.sdp` (port 8554) | — | |
| Toute autre caméra | **Autre / URL personnalisée** | — | Coller l'URL complète, avec les variables `{user}` `{password}` `{host}` `{port}` `{channel}` si utile. |

**Presque tous les modèles** parlent l'un de ces dialectes (beaucoup de marques sont des OEM
Hikvision ou Dahua). En cas de doute : marque « Autre » + URL complète fournie par le fabricant.

### Points de vigilance côté caméra

- **Hikvision / Annke / Swann** : le compte `admin` doit avoir un mot de passe défini
  (l'activation se fait dans le navigateur, une seule fois). Le RTSP est actif par défaut (port 554).
- **Dahua / Lorex / Amcrest** : vérifier que le port RTSP est 554 et que l'utilisateur a les droits.
- **TP-Link Tapo** : dans l'app Tapo → *Paramètres de la caméra* → *Avancé* → **Compte caméra**.
  C'est ce compte (pas ton compte TP-Link) qui sert au RTSP.
- **Reolink** : activer « RTSP » et « ONVIF » dans les réglages réseau ; parfois port 443/8443.
- Si un mot de passe contient des caractères spéciaux et que la connexion échoue, essaie une URL
  personnalisée avec les identifiants écrits directement.

---

## 3. Utilisation

| Action | Comment |
| --- | --- |
| Changer de disposition | Bouton de l'en-tête (par exemple **1 + 2**) ; `Ctrl+1` à `Ctrl+5` pour les grilles. |
| Redimensionner les vignettes | Fais glisser le trait entre deux vignettes : les proportions sont mémorisées. |
| Autres caméras | Flèches `‹` `›` ou `Page préc.` / `Page suiv.`. |
| Rotation automatique | Bouton ▶ de l'en-tête (intervalle réglable dans les paramètres). |
| Plein écran sur une caméra | Double-clic sur la vignette, ou bouton ⛶ puis `Échap` pour revenir. |
| Vue plein écran globale | `F11`. |
| Capture d'écran | Bouton appareil photo de la vignette → `Images\VigieCam`. |
| Son | Bouton micro par vignette ; coupure globale par le bouton micro de l'en-tête. |
| Gérer les caméras | **Caméras** (`Ctrl+E`) : modifier, dupliquer, réordonner, masquer, importer/exporter. |
| Reconnecter | Clic droit sur une vignette → *Reconnecter*, ou `Ctrl+R` pour toute la page. |
| Réduire en arrière-plan | Fermeture de la fenêtre → icône près de l'horloge (désactivable dans les réglages). |
| Démarrage automatique | Réglages → *Lancer VigieCam à l'ouverture de session*. |

Les flux des pages non affichées sont **coupés** : pas de bande passante ni de CPU gaspillés.

### Dispositions et tailles sur mesure

![Disposition 1 grande à gauche, 2 petites à droite](docs/apercu-dispositions.png)

Le bouton de disposition de l'en-tête propose deux familles :

| Famille | Dispositions | Caméras par page |
| --- | --- | --- |
| **Mosaïques égales** | 1 × 1, 2 × 2, 3 × 2, 3 × 3, 4 × 4 | 1, 4, 6, 9 ou 16 |
| **Une grande vue** | 1 à gauche + 2, 3 ou 4 à droite ; 2 à gauche + 1 à droite ; 1 en haut + 2 ou 3 en bas | 3 à 5 |

**Toutes les tailles se règlent à la main** : attrape le trait entre deux vignettes et fais-le
glisser. Chaque disposition garde ses proportions (enregistrées dans la configuration), et
*Tailles égales* dans le même menu remet les valeurs d'usine.

Changer de disposition ne coupe pas les flux : les vignettes changent simplement de place, la
lecture continue. Seules celles qui quittent l'écran sont arrêtées, une par une en arrière-plan,
pour ne jamais figer la fenêtre.

Pour choisir la caméra qui occupe la grande vue, réordonne-la en premier dans **Caméras**
(`Ctrl+E`) : les vignettes suivent l'ordre de la liste.

### Importer depuis Frigate

**Caméras → Importer depuis Frigate…** lit un `config.yml` et propose tous les flux trouvés
(caméras `ffmpeg.inputs` et flux `go2rtc`). Idéal pour récupérer d'un coup la liste déjà écrite
pour Frigate, en profitant du sous-flux go2rtc pour les mosaïques.

---

## 4. Réglages utiles

- **Réactivité** : *Ultra-réactive* (~150 ms, réseau filaire), *Équilibrée* (~400 ms, par défaut),
  *Très stable* (~1 s, Wi-Fi faible).
- **Décodage matériel** : activé par défaut (GPU). À désactiver seulement en cas d'artefacts.
- **Moteur d'affichage** : à changer **uniquement si les vignettes restent noires** (session distante
  type RDP, pilote graphique ancien, machine virtuelle). VigieCam détecte d'elle-même les sessions
  distantes et, en l'absence d'image après 12 puis 24 secondes, bascule automatiquement sur
  DirectDraw puis GDI.

---

## 5. Données et confidentialité

| Élément | Emplacement |
| --- | --- |
| Configuration et caméras | `%APPDATA%\VigieCam\config.json` |
| Journal | `%APPDATA%\VigieCam\vigiecam.log` |
| Captures | `Images\VigieCam` (modifiable) |

Les mots de passe sont chiffrés par **DPAPI** (clé de ton compte Windows) : le fichier est
inutilisable sur un autre PC ou par un autre utilisateur. Aucune donnée ne quitte la machine :
l'application ne contacte que tes caméras.

---

## 6. Dépannage

| Symptôme | Piste |
| --- | --- |
| « Hors ligne » en boucle | Vérifie l'IP/le port (554 par défaut), que le RTSP est activé, et le couple utilisateur/mot de passe. Le bouton **Tester le flux** du dialogue donne le même verdict qu'un client RTSP classique. |
| Image saccadée | Passe la caméra en **sous-flux** (vignette secondaire) et choisis la réactivité *Très stable*. |
| Vignettes noires alors que « Tester le flux » fonctionne | Réglages → **Moteur d'affichage** → DirectDraw, puis redémarre l'application. |
| Erreur « Moteur vidéo introuvable » | Le dossier `vlc` doit se trouver à côté de `VigieCam.exe`. |
| Connexion refusée sur un NVR | Le nombre de flux simultanés est limité par la caméra/NVR : préfère les sous-flux. |

Le journal `%APPDATA%\VigieCam\vigiecam.log` contient les erreurs détaillées.

---

## Version Android (APK)

La même visualisation sur téléphone, en Kotlin + **libVLC for Android** (moteur identique au PC).

- Mosaïque jusqu'à 4 flux, plein écran, 21 marques pré-réglées, URL libre.
- **Pincer pour zoomer** (jusqu'à 6×), double-tap pour 1× / 2,5×, appui sur le facteur affiché
  pour revenir à l'image entière.
- **Export / import de la configuration** (menu ⋮) : un fichier `.vigiecam` reprend les caméras
  et leurs réglages sur un autre téléphone, mots de passe compris s'ils sont protégés par une
  phrase secrète.
- Mots de passe chiffrés par le **Keystore Android**.
- Aucune donnée ne sort du téléphone : les caméras doivent être joignables depuis le mobile
  (même Wi-Fi, ou VPN vers la maison).

| Mosaïque | Plein écran |
| --- | --- |
| ![Mosaïque Android](docs/android-mosaique.png) | ![Plein écran Android](docs/android-plein-ecran.png) |

| Fiche caméra | Réglages |
| --- | --- |
| ![Fiche caméra](docs/android-camera.png) | ![Réglages](docs/android-reglages.png) |

![Zoom dans un flux](docs/android-zoom.png)

![Export de la configuration](docs/android-export.png)


L'APK signé se construit avec :

```bat
android\creer-apk.cmd
```

Résultat : `dist\VigieCam-Android.apk`. Détails (chaîne Android, signature, limites) :
[android/README.md](android/README.md).

> La clé de signature `android\keystore\vigiecam.jks` est indispensable pour publier une mise à
> jour : sans elle, Android refuse d'installer par-dessus l'ancienne version.

---

## 7. Développement

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python vigiecam.py                      # lancement en développement
.venv\Scripts\python -m unittest discover -s tests -v # tests du cœur métier
.venv\Scripts\python packaging/build.py               # dist/VigieCam/VigieCam.exe + moteur VLC
.venv\Scripts\python packaging/make_installer.py      # installateur + archive portable
```

Variables d'environnement utiles pour les tests : `VIGIECAM_CONFIG` (fichier de configuration
alternatif) et `VIGIECAM_VLC_DIR` (moteur VLC alternatif).

```
src/vigiecam/
├─ app.py            amorçage Qt / libVLC
├─ config.py         persistance JSON atomique
├─ models.py         Camera / Settings
├─ brands.py         catalogue RTSP par marque
├─ rtsp.py           construction et validation d'URL
├─ secrets.py        chiffrement DPAPI
├─ frigate.py        import d'un config.yml Frigate
├─ autostart.py      démarrage avec Windows
├─ vlc_backend.py    moteur libVLC, lecteur, reconnexion, garde-fou
└─ ui/               fenêtre, mosaïque, vignettes, dialogues, thème, icônes
```

Outils de développement dans `tools/` : rendu d'aperçu hors écran (`preview.py`), sonde de flux
RTSP avec capture d'image (`probe_stream.py`), capture de fenêtre (`capture_window.ps1`) et
serveur RTSP de test `serve_rtsp.sh` — ce dernier attend `mediamtx` dans `build/tools/`
(à télécharger depuis github.com/bluenviron/mediamtx, non livré).

Licence MIT — voir `LICENSE`.
