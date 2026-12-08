# Graphe des modèles

Le graphe est généré depuis les modèles Django avec `django-extensions`.

![Graphe des modèles Django](graphe_modeles.svg)

Pour le régénérer depuis la racine du dépôt (après avoir initialisé `.env` avec `./start.sh`) :

```bash
docker compose run --build --rm --no-deps \
  -v "$PWD/docs:/app/docs" \
  --entrypoint python \
  web-app manage.py graph_models Asset transaction authentification alerts \
  --output /app/docs/graphe_modeles.svg
```

Le diagramme couvre les modèles métier des applications `Asset`, `transaction`, `authentification` et `alerts`.
