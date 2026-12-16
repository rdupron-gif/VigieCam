# VigieCam pour Android

Application Android de **visualisation** de caméras IP en RTSP, écrite en Kotlin et
construite sur **libVLC for Android** — le même moteur que la version Windows, donc
les mêmes flux Hikvision, Dahua, TP-Link Tapo passent sans réglage.

- Mosaïque jusqu'à 4 flux simultanés, plein écran sur une caméra.
- **Zoom** : pincer (1× à 6×), double-tap (1× / 2,5×), et appui sur « 2,5× » en haut pour
  revenir à l'image entière. Le zoom passe par libVLC (`setScale`), donc le décodage reste
  matériel ; il est centré sur l'image (pas de déplacement libre).
- 21 marques pré-réglées + URL personnalisée (`{user} {password} {host} {port} {channel}`).
- Mots de passe chiffrés par le **Keystore Android** (AES-GCM) : le fichier de
  configuration ne contient jamais un mot de passe en clair.
- Reconnexion automatique, mémoire tampon réglable (150 / 400 / 1000 ms),
  décodage matériel activable.
- Aucune donnée envoyée sur Internet : les flux restent sur le réseau local.

## Transférer la configuration vers un autre téléphone

Menu **⋮ → Exporter la configuration** : l'application écrit un fichier
`vigiecam-AAAA-MM-JJ.vigiecam` (JSON) à l'endroit choisi (Téléchargements, Drive…).

- Les mots de passe ne peuvent pas être recopiés tels quels : ils sont chiffrés par le
  Keystore, propre à chaque appareil. À l'export, tu choisis une **phrase secrète**
  (6 caractères minimum) qui les re-chiffre en AES-GCM (clé dérivée par PBKDF2-SHA256,
  120 000 itérations).
- Sans protection, le fichier ne contient **aucun mot de passe** : il faudra les ressaisir.

Sur le second téléphone : **⋮ → Importer une configuration**, choisir le fichier, saisir la
phrase secrète, puis choisir **Remplacer** ou **Ajouter** (les caméras déjà présentes sont
mises à jour au lieu d'être dupliquées).

Un fichier protégé reste lisible par n'importe qui : garde la phrase secrète à part du fichier
(pas dans le même e-mail, par exemple).

## Construire l'APK

Prérequis (une fois) : JDK 17, SDK Android (platform 35 + build-tools 35), Gradle 8.14.

```bat
android\creer-apk.cmd
```

Le script prend le premier JDK trouvé dans `%LOCALAPPDATA%\AndroidToolchain`,
compile, signe et copie le résultat dans `dist\VigieCam-Android.apk`.

Emplacement du SDK : `android\local.properties` (`sdk.dir=…`) ; il est propre à la
machine et n'est pas versionné. Le dossier du projet contient « Caméra », d'où
`android.overridePathCheck=true` dans `gradle.properties` (chemin non ASCII).

## Signature

L'APK de production est signé avec `android\keystore\vigiecam.jks` et les mots de
passe de `android\keystore.properties` (tous deux ignorés par git).

> **Sauvegarde la clé** (`keystore\vigiecam.jks` + `keystore.properties`). Android
> refuse d'installer une mise à jour signée par une autre clé : sans ce fichier, il
> faut désinstaller l'application pour installer la suivante.

## Installation sur le téléphone

1. Copier `VigieCam-Android.apk` sur le téléphone (câble, partage, Drive…).
2. Ouvrir le fichier, accepter « Installer des applications inconnues » pour
   l'application source (navigateur ou gestionnaire de fichiers).
3. Lancer **VigieCam**, ajouter une caméra, saisir « Tester le flux ».

L'APK n'est pas publié sur le Play Store : Android affiche un avertissement
Play Protect, c'est normal pour une application hors magasin.

## Organisation du code

| Fichier | Rôle |
| --- | --- |
| `MainActivity.kt` | mosaïque, menu, ajout/suppression |
| `PlayerActivity.kt` | plein écran + commandes |
| `CameraEditActivity.kt` | formulaire caméra, test du flux |
| `SettingsActivity.kt` | latence, décodage matériel, à propos |
| `CameraTile.kt` | vignette libVLC + reconnexion |
| `PlayerDialog.kt` | fenêtre « Tester le flux » |
| `Vlc.kt` | instance libVLC partagée, options RTSP |
| `Brands.kt` | catalogue des 21 marques (identique au PC) |
| `Rtsp.kt` | fabrication et validation des URL |
| `CameraStore.kt` / `Secrets.kt` | stockage JSON + chiffrement Keystore |

## Vérifications faites

- Compilation `assembleDebug` et `assembleRelease` sans erreur (AGP 8.7.3, Kotlin 2.0.21).
- APK signé vérifié avec `apksigner` (certificat CN=VigieCam).
- Installé et lancé sur un émulateur **Android 15 (x86_64)** : mosaïque, lecture d'un flux
  **RTSP H.264 720p** en TCP, plein écran, formulaire caméra, fenêtre « Tester le flux »,
  réglages, chiffrement Keystore opérationnel.

L'APK de production ne contient que les architectures des téléphones (`arm64-v8a`,
`armeabi-v7a`) : il ne s'installe pas sur un émulateur x86_64, c'est normal.

## Limites connues

- Pas d'enregistrement ni de détection : c'est Frigate qui s'en charge.
- Pas de PTZ pour l'instant.
- Un flux H.265 nécessite un téléphone capable de le décoder (la majorité depuis
  Android 7, mais les modèles d'entrée de gamme peuvent basculer en logiciel).
