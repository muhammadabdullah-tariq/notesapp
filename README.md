# DevOps Notes App

The mid-term Flask + PostgreSQL notes app, extended to 3 tiers: React (nginx), Flask API, PostgreSQL.

| Folder | What it holds |
|---|---|
| `frontend/` | React app, nginx config, Dockerfile |
| `backend/` | Flask API (`app.py`), API tests, Dockerfile |
| `database/` | Table definitions, Dockerfile |
| `docker-compose.yml` | Runs all three together |
| `.github/workflows/ci-cd.yml` | CI/CD pipeline |
| `k8s/` | kind cluster config, manifests, deploy script |
| `selenium-tests/` | 5 browser tests |

Run every command below from this folder.

## 1. Docker Compose

```bash
cp .env.example .env          # then change both values in .env
docker compose up -d --build
docker compose ps             # screenshot 1: all three "healthy"
```

Open http://localhost:3000 (screenshot 2). Register and add a few notes.

Check that data persists:

```bash
docker compose down           # removes the containers, keeps the volume
docker compose up -d          # your account and notes are still there
```

`docker compose down -v` also deletes the data. Changing `DB_PASS` after the
first run needs this too, because PostgreSQL saves the password in the volume.

## 2. CI/CD with GitHub Actions

1. Docker Hub: Account settings > Personal access tokens > create one with Read & Write.
2. GitHub: create an empty repository. Under Settings > Secrets and variables > Actions, add
   one secret named `DOCKERHUB_TOKEN`. The username `abdullahaws019` is already in the workflow file.
3. Push:

```bash
git init -b main
git add .
git commit -m "Notes App with Docker, CI/CD and Kubernetes"
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/notesapp.git
git push -u origin main
```

If GitHub asks for a login, run `gh auth login` and then `gh auth setup-git`.
If it rejects the workflow file, run `gh auth refresh -s workflow` and push again.

Open the Actions tab and wait for all four stages to turn green (screenshot 3).

The images must be public on Docker Hub, which is the default for new repositories.

## 3. Kubernetes with kind

Do this after the pipeline is green, because the cluster pulls the images it pushed.

```bash
kind create cluster --config k8s/kind-config.yaml
./k8s/deploy.sh
kubectl get nodes
kubectl get pods -n notesapp      # screenshot 4: all Running, READY 1/1
kubectl get svc -n notesapp       # screenshot 5
hostname -I | awk '{print $1}'     # your local IP
```

Open `http://YOUR_LOCAL_IP:8080` (screenshot 6). The home page shows
"connected" for both the backend API and the database. Refresh a few times: "Served by"
switches between the two backend pods, like the load balancer demo in the mid-term.

Delete the cluster: `kind delete cluster --name notesapp`

## 4. Selenium

Needs Chrome. If you do not have it: `sudo dnf install -y chromium chromedriver`,
then also run `export CHROME_BIN=$(command -v chromium-browser)`.

```bash
cd selenium-tests
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
BASE_URL=http://localhost:8080 pytest -v           # screenshot 7: 5 passed
HEADED=1 BASE_URL=http://localhost:8080 pytest -v  # same, with a visible browser
```

Use `http://localhost:3000` to test the Docker Compose version.

## If something fails

| Problem | Fix |
|---|---|
| `permission denied` on the Docker socket | `sudo usermod -aG docker $USER`, then log out and in |
| Port 3000 or 8080 already in use | `sudo ss -ltnp` shows which program is using it |
| Pod shows `ImagePullBackOff` | Private image, or the pipeline has not finished |
| Pod shows `CrashLoopBackOff` | `kubectl logs -n notesapp deploy/backend` |
| Pipeline fails at Docker login | Check the `DOCKERHUB_TOKEN` secret; the token needs Read & Write |

## Running the API tests on your own computer (optional)

The pipeline does this for you. To run them locally, start a throwaway database first:

```bash
docker run -d --name testdb -p 5432:5432 -e POSTGRES_DB=appdb -e POSTGRES_USER=appuser \
  -e POSTGRES_PASSWORD=test -v "$PWD/database/init.sql:/docker-entrypoint-initdb.d/init.sql:ro,Z" postgres:16
sleep 8
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
DB_HOST=localhost DB_PASS=test python -m pytest -v
docker rm -f testdb
```
