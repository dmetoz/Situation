# Situation financière

App web personnelle (Streamlit) : bilan patrimonial consolidé, analyse et optimisation des dépenses,
diagnostic d'allocation fondé sur des principes publics sourcés.

> Analyse **informative** : pas un conseil en investissement réglementé (CIF / AMF).

## Confidentialité
- Les relevés sont lus en mémoire et stockés **uniquement** dans `data/situation.db`, chiffrée avec SQLCipher (AES-256).
  La clé est saisie à l'ouverture et n'est jamais écrite sur disque.
- `data/`, `*.csv`, `*.ofx`, `*.pdf`, `*.db` sont exclus de Git ; le hook `.githooks/pre-commit` bloque tout commit de ce type
  (activer : `git config core.hooksPath .githooks`).
- Aucun appel réseau sortant : catégorisation par règles locales.

## Lancer en local
```bash
pip install -r requirements.txt   # tests : requirements-dev.txt
python scripts/demo_data.py demo      # base 100 % fictive, clé "demo" (optionnel)
streamlit run app.py
```

## Mac (double-clic)
`packaging/macos/build_app.sh` produit `dist/Situation-mac.zip`. Mode d'emploi : [docs/INSTALL_MAC.md](docs/INSTALL_MAC.md).

## Raspberry Pi (recommandé pour un usage perso)
Guide pas à pas : [docs/INSTALL_PI.md](docs/INSTALL_PI.md) (installation native, Tailscale, sauvegarde vers NAS).

## Déployer sur un serveur privé avec Docker (VPS…)
```bash
cp .env.example .env                  # DOMAIN + APP_PASSWORD_HASH
python -m situation.auth 'mot-de-passe'   # → coller le hash dans .env
docker compose up -d                  # Caddy obtient le certificat HTTPS automatiquement
```
Double protection : mot de passe d'accès + clé de chiffrement de la base.
Sauvegarde : copier `data/situation.db` (déjà chiffrée).

## Structure
| Fichier | Rôle |
|---|---|
| `situation/importers.py` | CSV des banques FR (débit/crédit ou montant), OFX |
| `situation/pdf_import.py` | relevés PDF : profils Société Générale, Boursorama, repli générique (colonnes Débit/Crédit) |
| `situation/categorize.py` | règles de catégorisation, détection d'abonnements |
| `situation/analysis.py` | bilan, flux mensuels, pistes d'optimisation |
| `situation/advice.py` | diagnostic d'allocation + principes sourcés (Gave, La Martingale, AMF…) ; `PARAMS` à mettre à jour |
| `situation/db.py` | stockage SQLCipher |
| `app.py` | interface |

## Prochaines étapes
- Import des relevés de placements (lignes détaillées PEA / AV).
- PDF scannés (OCR local) si besoin.
- Édition des règles de catégorisation depuis l'interface.
- Option (opt-in explicite) : catégorisation fine via l'API Claude.
