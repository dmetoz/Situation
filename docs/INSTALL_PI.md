# Installer Situation financière sur un Raspberry Pi 3

Objectif : l'app tourne chez toi sur le Pi, tu l'ouvres depuis l'iPad (ou n'importe où) via **Tailscale**,
un réseau privé chiffré. Aucun port n'est ouvert sur Internet, et tes relevés ne quittent jamais le Pi.

Durée : environ 45 min, dont 20 min d'installation automatique.

## 0. Ce qu'il te faut

- Raspberry Pi 3 avec son alimentation officielle (2,5 A) et une carte microSD de 16 Go minimum, de préférence A1 ou A2.
- **Un ordinateur pendant 10 minutes** (Mac ou PC, même emprunté) pour préparer la carte SD. Un iPad ne sait pas écrire une image système sur une carte SD.
  Si tu n'as aucun ordinateur sous la main, il te faut à la place un écran HDMI et un clavier USB pour le premier démarrage.
- Sur l'iPad :
  - **Termius** (App Store, gratuit) pour se connecter au Pi en SSH ;
  - **Tailscale** (App Store, gratuit).
- Un câble Ethernet entre le Pi et ta box, conseillé : c'est plus stable que le Wi-Fi 2,4 GHz du Pi 3.

## 1. Préparer la carte SD (sur l'ordinateur)

1. Installe **Raspberry Pi Imager** depuis raspberrypi.com/software.
2. Choisis l'appareil **Raspberry Pi 3**, puis l'OS **Raspberry Pi OS (other) → Raspberry Pi OS Lite (64-bit)**, puis ta carte.
3. À la question « personnaliser les réglages », clique sur **Modifier** et renseigne :
   - nom d'hôte : `situation`
   - nom d'utilisateur et mot de passe : par exemple `david` et un mot de passe solide
   - Wi-Fi (si pas d'Ethernet) : SSID, mot de passe, pays **FR**
   - fuseau horaire **Europe/Paris**, clavier **fr**
   - onglet Services : **activer SSH** avec authentification par mot de passe
4. Écris la carte, puis éjecte-la.

## 2. Premier démarrage

Insère la carte dans le Pi, branche l'Ethernet puis l'alimentation. Attends 3 à 5 minutes : le premier démarrage est long.

## 3. Se connecter au Pi depuis l'iPad

1. L'iPad doit être sur le même réseau que le Pi.
2. Dans Termius, crée un nouvel hôte : adresse `situation.local`, avec l'utilisateur et le mot de passe choisis à l'étape 1.
3. Si `situation.local` ne répond pas, cherche l'adresse IP du Pi dans l'interface de ta box (appareils connectés, nom « situation ») et utilise-la à la place.

## 4. Lancer l'installation

Dans Termius, colle cette commande :

```bash
curl -fsSL https://raw.githubusercontent.com/dmetoz/Situation/main/deploy/pi/install.sh | sudo bash
```

Le script :
- installe Python et les dépendances (compte 10 à 20 min sur un Pi 3) ;
- te demande le **mot de passe d'accès à l'app** ;
- crée un service qui redémarre tout seul ;
- installe Tailscale et affiche **un lien de connexion** : copie-le, ouvre-le dans Safari, puis crée un compte Tailscale gratuit (connexion Apple ou Google) ou connecte-toi.

Si Tailscale indique que HTTPS n'est pas activé, ouvre le lien affiché, ou va dans la console Tailscale :
**DNS → activer MagicDNS** puis **HTTPS Certificates → Enable**. Relance ensuite `sudo tailscale serve --bg 8501`.

À la fin, le script affiche l'adresse de l'app, du type `https://situation.xxxx.ts.net`.

## 5. Ouvrir l'app sur l'iPad

1. Ouvre l'app Tailscale, connecte-toi avec le même compte et active le VPN.
2. Dans Safari, ouvre l'adresse `https://situation.xxxx.ts.net`.
3. Ajoute-la à l'écran d'accueil (Partager → Sur l'écran d'accueil).
4. Au premier accès, saisis :
   - le **mot de passe** de l'étape 4 ;
   - une **clé de chiffrement**, qui crée ta base. **Note-la dans ton gestionnaire de mots de passe : elle est irrécupérable.** Sans elle, la base est illisible, même pour toi.

Ça fonctionne aussi en 4G, depuis le cabinet : il suffit que Tailscale soit actif.

## 6. Sauvegarde vers le NAS Synology (optionnel)

La base est déjà chiffrée, on peut donc la copier telle quelle sur le NAS.

1. Sur le NAS (DSM) : **Panneau de configuration → Services de sauvegarde réseau → activer le service rsync**, puis note le dossier partagé de destination (souvent `NetBackup`).
2. Sur le Pi, dans Termius :

```bash
sudo tee /etc/situation-backup.env <<< 'NAS_TARGET=rsync://UTILISATEUR@IP_DU_NAS/NetBackup/situation'
sudo sh -c 'read -s -p "Mot de passe rsync du NAS : " p; echo "$p" > /etc/situation-backup.pass'; echo
sudo chmod 600 /etc/situation-backup.pass
sudo /opt/situation/deploy/pi/backup-nas.sh          # test immédiat
sudo cp /opt/situation/deploy/pi/situation-backup.{service,timer} /etc/systemd/system/
sudo systemctl enable --now situation-backup.timer   # chaque dimanche à 3 h
```

Sur un DS207 ou DS209 (DSM ancien), le service peut s'appeler « Network Backup ». Si rsync refuse la connexion, envoie-moi le message d'erreur.

## Entretien

| Besoin | Commande (dans Termius) |
|---|---|
| Mettre à jour l'app | `sudo /opt/situation/deploy/pi/update.sh` |
| Voir les journaux | `journalctl -u situation -f` |
| Redémarrer l'app | `sudo systemctl restart situation` |
| Mémoire libre | `free -h` |
| Adresse Tailscale | `tailscale serve status` |

## Sécurité, en bref

- L'app n'écoute que sur le Pi lui-même (127.0.0.1). Seul Tailscale la publie, et uniquement aux appareils de ton compte.
- Il y a deux verrous : le mot de passe d'accès, puis la clé de chiffrement de la base (SQLCipher, AES-256).
- Le service tourne sous un utilisateur dédié, sans droits d'écriture en dehors de `data/`.
- Pense aux mises à jour du système : `sudo apt update && sudo apt full-upgrade` une fois par mois.
