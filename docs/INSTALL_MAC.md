# Situation financière sur Mac

Fonctionne sur Apple Silicon (M1 à M4) et Intel, macOS 11 ou plus récent.

1. Décompresse `Situation-mac.zip`, puis glisse **Situation.app** dans **Applications**.
2. Double-clique dessus. L'app n'est pas signée par Apple, donc la 1re fois macOS la bloque :
   **Réglages Système → Confidentialité et sécurité → « Ouvrir quand même »**, puis relance-la.
3. 1er lancement : une notification indique l'installation (Python privé et composants), qui prend 2 à 5 min avec Internet.
   Le navigateur s'ouvre ensuite tout seul sur http://localhost:8501.
4. Les lancements suivants prennent quelques secondes. Si l'app tourne déjà, le double-clic rouvre simplement l'onglet.
5. Pour arrêter : bouton **« Arrêter l'application »** dans la barre latérale.

Où sont les choses :
- Base chiffrée : `~/Library/Application Support/Situation/data/situation.db` (à sauvegarder, elle est illisible sans ta clé)
- Journal : `~/Library/Logs/Situation.log`
- Rien n'écoute en dehors du Mac (127.0.0.1). Les seuls téléchargements concernent Python et les bibliothèques, au 1er lancement.

Si macOS refuse toujours d'ouvrir l'app : `xattr -dr com.apple.quarantine /Applications/Situation.app` dans le Terminal.
Mise à jour : remplace Situation.app par la nouvelle version. Tes données ne bougent pas.
