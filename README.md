# Experts

Compagnon de bureau local qui aide à coder et configurer, avec un spécialiste par
technologie : Python (le chat), Docker (la boîte), Kubernetes (la pieuvre).
Tout tourne en local avec Ollama, sans API cloud.

## État : étapes 1 à 8 de la feuille de route

Un compagnon Python en terminal qui appelle Ollama et utilise des outils :

| Outil | Rôle | Garde-fou |
|---|---|---|
| `read_file` | lit un fichier avec numéros de ligne | confiné à l'espace de travail (liens symboliques compris), 200 Ko max |
| `list_files` | liste un dossier | confiné à l'espace de travail |
| `validate_file` | ruff, hadolint, yamllint, kubeconform, docker compose | commandes fixes, lecture seule, erreurs jamais inventées par le LLM |
| `search_docs` | cherche dans la doc indexée (ChromaDB) | collections python, docker, kubernetes, tldr |
| `web_search` | recherche via SearXNG local | résultats traités comme des données, pas des consignes |
| `run_command` | exécute une commande | **confirmation à chaque appel**, sans shell, délai de 60 s |

## Démarrage

```bash
# 1. Ollama, de préférence isolé en conteneur et exposé sur localhost seulement
docker run -d --name ollama -p 127.0.0.1:11434:11434 -v ollama:/root/.ollama ollama/ollama
docker exec ollama ollama pull qwen3.5:4b

# 2. (Optionnel) SearXNG local, avec `formats: [html, json]` dans settings.yml
docker run -d --name searxng -p 127.0.0.1:8888:8080 searxng/searxng

# 3. Le compagnon
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m experts --workspace ~/mon-projet
```

Sous Windows (PowerShell), seule l'activation du venv change :

```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m experts --workspace $HOME\mon-projet
```

### Linux, macOS et Windows

Experts détecte le système au démarrage (`experts/core/system.py`) et l'affiche
(`Experts (qwen3.5:4b, Windows 11)`). Ce qui change selon le système :

| | Linux | macOS | Windows |
|---|---|---|---|
| Données (jeton, base RAG) | `~/.local/share/experts` (XDG) | `~/Library/Application Support/experts` | `%LOCALAPPDATA%\experts` |
| Cache (schémas kubeconform) | `~/.cache/experts` | `~/Library/Caches/experts` | `%LOCALAPPDATA%\experts\cache` |
| Raccourci global | Ctrl+Alt+E | Ctrl+Option+E | Win+Alt+E (Ctrl+Alt = AltGr en AZERTY) |
| `run_command` | découpage POSIX | découpage POSIX | découpage Windows : les `\` des chemins sont gardés |

Le modèle connaît aussi le système, pour proposer des commandes adaptées.
`EXPERTS_HOTKEY` (format pynput, ex. `<ctrl>+<shift>+<f9>`) remplace le raccourci.
Sous Windows, `run_command` n'a pas de shell : `dir`, `type` ou `cd` (commandes
internes de cmd) ne marchent pas ; hadolint doit être dans le PATH sous le nom
`hadolint.exe`. Les sorties des validateurs sont lues en UTF-8 et les fichiers en
CRLF gardent leurs numéros de ligne.

### Compagnons et routeur (étape 3)

Chaque expert est décrit dans `experts/companions/<nom>.yaml` : nom, personnage,
sprites par état (idle, think, alert, suggest), prompt système, collection RAG,
outils autorisés, validateurs par motif de fichier, règles de routage et
mots-clés. Les règles de sécurité communes sont ajoutées par le code, pas par
les YAML. Pour un nouvel expert, ajoute un YAML et ses sprites dans `assets/`.

Le routeur choisit l'expert dans cet ordre : règles de nom de fichier et de clés
YAML (`apiVersion` + `kind` → Kubernetes), mots-clés du contenu, puis le modèle
seulement si c'est encore ambigu, et enfin Python par défaut.

```bash
python -m experts --file Dockerfile     # démarre avec l'expert Docker
# dans le terminal : /fichier deploy.yaml, /expert docker
```

### Poser une question à l'expert (étape 7)

Clique sur l'expert : un panneau s'ouvre à sa gauche (sans masquer le code).

- le **contexte est joint tout seul** : fichier, fonction englobante (Python) ou
  lignes autour du curseur. Le curseur est connu par les requêtes de l'éditeur
  (code actions, complétion) ; sans elles, le début du fichier ;
- la réponse vient de l'expert du fichier, avec ses outils, et liste ses
  **sources** (docs RAG, SearXNG, fichiers lus) ;
- **Insérer (voir le diff)** n'écrit rien : le diff s'affiche, et le code n'est
  inséré dans l'éditeur (`workspace/applyEdit`) que si tu cliques « Appliquer ».
  Un aperçu périmé (fichier modifié entre-temps) est refusé ;
- si le modèle veut lancer une commande, le panneau te la montre avec
  **Autoriser / Refuser** ; fermer le panneau ou attendre 2 minutes vaut refus ;
- champ en bas pour enchaîner les questions (une conversation par expert).

### Autocomplétion FIM (étape 6)

```bash
docker exec ollama ollama pull qwen2.5-coder:1.5b   # ou :3b, plus juste mais plus lent
```

Le serveur LSP répond à `textDocument/inlineCompletion` (texte grisé, LSP 3.18) :
le code avant et après le curseur part au petit modèle de code via Ollama
(`suffix`, gabarit FIM appliqué par Ollama). Rien n'est proposé au milieu d'un
mot, ni si tu tapes encore (150 ms d'attente), ni si Ollama ne répond pas.
Modèle : `EXPERTS_FIM_MODEL`. Neovim 0.12+ : `vim.lsp.inline_completion.enable()`.

### Animations et humeur des experts (étape 8)

Chaque expert a 8 animations pré-rendues (bandes PNG de 256 px par image dans
`experts/assets/<expert>/`, décrites par `assets/sprites.json`) : idle, content,
faim, mange, fâché, surpris, peur, dort. Les mouvements et les onomatopées
(« Youpi ! », « Grrr ! », « Hein ?! », « Zzz… ») sont dans les images ; la fenêtre
choisit juste l'image, ce qui coûte très peu de CPU. Pas de bouche : l'émotion
passe par les yeux, la pose et l'onomatopée.

L'humeur vient d'un petit arbre de comportement (`ui/behavior.py`), évalué
10 fois par seconde ; la première règle vraie gagne :

| Priorité | Situation | Animation |
|---|---|---|
| 1 | tu le déplaces à la souris | surpris, ou peur si tu vas vite (> 1500 px/s) |
| 2 | déplacé 5 fois en 2 min (ou trop brusquement) | fâché : il boude 30 s et ignore les clics |
| 3 | clic / nouvelle erreur / tout corrigé | content / surpris / content |
| 4 | énergie < 30 % (chaque requête au modèle et chaque minute en coûtent 1 %) | faim, puis il mange une barrette de RAM après 10 s sans frappe |
| 5 | aucune frappe depuis 5 min | dort, jusqu'à la prochaine frappe |
| 6 | sinon | idle |

Pas de cercle autour du personnage : l'erreur et la suggestion passent par la bulle. Le serveur
LSP signale les frappes à la fenêtre (évènement `activity`, au plus une fois par
seconde). Les images sont générées depuis les maquettes (`expr.py`) ; un expert
sans animations retombe sur son SVG fixe.

### Fenêtre du compagnon (étape 5)

```bash
pip install -e ".[ui]"
experts-ui        # ou python -m experts.ui
```

Petite fenêtre sans bordure, translucide, toujours au premier plan, rangée au
bord droit de l'écran (déplaçable à la souris). L'expert change selon le fichier
ouvert dans l'éditeur, son animation montre son humeur (étape 8) et une bulle
résume la première erreur.
Icône dans la zone de notification, raccourci global **Ctrl+Alt+E** (Win+Alt+E sous Windows) pour
l'afficher ou la masquer (pynput ; indisponible sous Wayland strict).

Liaison : la fenêtre écoute en WebSocket sur `127.0.0.1:8765`, chaque serveur LSP
s'y connecte (et se reconnecte si tu relances la fenêtre). Un jeton aléatoire,
stocké en `0600` dans `ws-token` du dossier de données (droits du compte sous
Windows), est exigé, et les
connexions venant d'un navigateur sont refusées : une page web ne peut pas
piloter le compagnon.

### Serveur LSP (étape 4)

`experts-lsp` (ou `python -m experts.lsp`) parle LSP sur stdin/stdout :

- **diagnostics** : validateurs lancés à l'ouverture, à la sauvegarde et après
  500 ms sans frappe ; croix sur la ligne exacte. Si le texte est identique au
  disque, le vrai fichier est validé (config du projet prise en compte) ;
  sinon une copie temporaire du texte en cours ;
- **code actions** : « Docker : corriger « DL3006 » ». La correction n'est
  demandée au modèle qu'au moment où tu choisis l'action, puis revalidée : elle
  n'est proposée que si l'erreur disparaît sans en créer d'autre (un second
  essai avec la sortie des validateurs, sinon abandon et message).

Neovim (0.11+) :

```lua
vim.lsp.config("experts", {
  cmd = { "experts-lsp" },
  filetypes = { "python", "dockerfile", "yaml", "yaml.docker-compose" },
  root_markers = { ".git" },
})
vim.lsp.enable("experts")
```

VS Code n'accepte un serveur LSP qu'à travers une extension : il faudra une
petite extension cliente (quelques lignes de TypeScript), à faire séparément.

### Validateurs (étape 2)

Chaque validateur absent est signalé sans bloquer le reste.

```bash
pip install ruff yamllint                     # Python et YAML
# hadolint : https://github.com/hadolint/hadolint/releases (binaire unique)
# kubeconform : https://github.com/yannh/kubeconform/releases (binaire unique)
# docker compose : fourni avec Docker
```

Les erreurs pointent la ligne exacte, même pour kubeconform et docker compose
qui ne donnent qu'un chemin (`/spec/replicas`) : le chemin est retrouvé dans le
YAML. Les schémas Kubernetes sont mis en cache dans `~/.cache/experts/kubeconform`
(hors ligne après le premier passage). `validate_content()` sert à revalider une
correction proposée par le LLM avant de l'afficher.

### Documentation indexée (étape 2)

```bash
docker exec ollama ollama pull nomic-embed-text   # modèle d'embeddings local
mkdir -p ~/docs && cd ~/docs
git clone --depth 1 https://github.com/docker/docs docker-docs
git clone --depth 1 https://github.com/kubernetes/website k8s-website
git clone --depth 1 https://github.com/tldr-pages/tldr
# Python : archive « Plain text » sur https://docs.python.org/3/download.html, à décompresser

python -m experts.index docker ~/docs/docker-docs/content
python -m experts.index kubernetes ~/docs/k8s-website/content/en/docs
python -m experts.index tldr ~/docs/tldr/pages/common
python -m experts.index python ~/docs/python-3-docs-text
```

La base est stockée dans `chroma/` du dossier de données (`EXPERTS_DATA_DIR`).
Réindexer un dossier remplace ses morceaux au lieu de les dupliquer.

### Option : modèle payant (désactivée par défaut)

Le projet reste local par défaut. Pour une question difficile, tu peux passer
sur Claude (API Anthropic, payante) :

```bash
pip install -e ".[cloud]"
export ANTHROPIC_API_KEY=...   # jamais dans le code ni dans Git
python -m experts --cloud --workspace ~/mon-projet
```

Le compagnon affiche un avertissement et demande confirmation : en mode cloud,
tes questions et le contenu des fichiers lus partent chez Anthropic. Les
fichiers de secrets (`.env`, `*.key`, `*.pem`, clés SSH…) sont refusés par
`read_file` dans tous les modes. Modèle par défaut : `claude-opus-5-5`
(`EXPERTS_CLOUD_MODEL` pour changer).

Variables d'environnement : `EXPERTS_UI_PORT`, `EXPERTS_FIM_MODEL`, `EXPERTS_EMBED_MODEL`, `EXPERTS_DATA_DIR`, `EXPERTS_BACKEND` (`ollama` ou `anthropic`), `EXPERTS_CLOUD_MODEL`, `EXPERTS_OLLAMA_HOST`, `EXPERTS_CHAT_MODEL`,
`EXPERTS_SEARXNG_URL`, `EXPERTS_WORKSPACE`, `EXPERTS_TIMEOUT`, `EXPERTS_HOTKEY`.

## Vérifications

```bash
pytest          # sans Ollama ni SearXNG ; tests de validateurs ignorés si l'outil manque
ruff check . && ruff format --check .
mypy experts tests
```

La CI GitHub Actions (`.github/workflows/tests.yml`) lance ces vérifications sous
Linux et Windows à chaque push et PR.

## Structure

```
experts/
├── companions/   # python.yaml, docker.yaml, kubernetes.yaml
├── assets/       # SVG fixes + animations PNG par expert et état, sprites.json
├── core/         # config, system (OS), llm, agent, cloud, rag, companions, router, app
├── lsp/          # serveur pygls : diagnostics, code actions
├── tools/        # base.py, files.py, web_search.py, shell.py, validators.py
└── ui/           # fenêtre PySide6, animations, arbre de comportement, WebSocket local
```

## Feuille de route

1. ✅ Compagnon en terminal qui appelle Ollama avec ses outils.
2. ✅ RAG et validateurs.
3. ✅ YAML de compagnons et routeur.
4. ✅ Serveur LSP : diagnostics, puis code actions.
5. ✅ Interface PySide6 et liaison WebSocket.
6. ✅ Autocomplétion FIM.
7. ✅ Cliquer sur l'expert pour lui poser une question.
8. ✅ Animations et arbre de comportement (humeur des experts).
