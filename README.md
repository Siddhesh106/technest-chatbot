# TechNest — Cloud-Based AI Website Chatbot & Demo Store

A full-stack, serverless customer-support AI chatbot embedded into **TechNest** (a demo electronics storefront), containerized with **Docker** and deployed on **Google Cloud Run** with **Cloud Firestore**, **Secret Manager**, **Artifact Registry**, **Cloud Logging**, and **GitHub Actions CI/CD**.

- **Live Demo (Cloud Run):** https://technest-chatbot-986043246919.asia-south1.run.app
- **Interactive API Docs (Swagger):** https://technest-chatbot-986043246919.asia-south1.run.app/docs
- **Test Report:** [TESTING.md](TESTING.md)

---

## About the Project

TechNest combines an interactive e-commerce storefront (vanilla HTML/CSS/JS) with a Shadow DOM AI chat widget powered by a **hybrid Python + FastAPI backend**:

1. **Instant TF-IDF Retrieval (Primary):** At startup, `backend/retriever.py` builds a word `(1, 2)` + character `char_wb (3, 5)` TF-IDF index over 15 e-commerce intents in `backend/data/intents.json`. Matching queries answer locally in ~2–3 ms with zero LLM cost.
2. **Gemini API Fallback (Secondary):** When retrieval confidence is below `CONFIDENCE_THRESHOLD` (`0.40`) and `GEMINI_API_KEY` is configured, `backend/generator.py` calls Gemini (`google-genai` SDK, 8s timeout) grounded strictly on `backend/data/business_info.md`.
3. **Static Fallback (Always Available):** If no API key is set or an API timeout/error occurs, the bot returns a safe fallback with a **"Talk to human"** escalation path — so the entire app works cleanly even with zero API keys.

---

## Website & Chat Widget Interface

### Storefront (`frontend/index.html` + `frontend/data/products.json`)
- **Category Navigation & Hash Routing:** `Laptops`, `Audio`, `Wearables`, and `Deals` filter the 9-product catalog and sync with URL hashes (`#laptops`, `#audio`, `#wearables`, `#deals`) for browser back/forward support.
- **Debounced Search:** Opens from the header search button, filters by name and category with a 200 ms debounce, shows `"No products found"` when empty, and closes on `Escape`.
- **Product Detail Modal:** Shows specs, `"Add to cart"`, and `"Ask the assistant about this"` (opens the chat widget prefilled with that product's name).
- **Persistent Cart & Demo Checkout:** Stored in `localStorage` (`try/catch` guarded), with quantity `−` / `+`, `Remove`, inline-validated checkout form, generated `TN-XXXXXX` demo order ID (`"Demo store, no real payment"`), and footer **Track order** + **Policy modals** (`Shipping`, `Returns and refunds`, `Warranty`, `Contact`).

| Desktop Storefront (`1280×800`) | Cart Drawer & Quantity Controls |
|---|---|
| ![TechNest Desktop Storefront](docs/screenshots/storefront-desktop.png) | ![TechNest Cart Drawer](docs/screenshots/cart-drawer.png) |

### Shadow DOM Chat Widget (`frontend/widget.js` + `frontend/widget.css`)
- **Embeddable Anywhere:** Drop `<script src="<BASE_URL>/static/widget.js"></script>` into any site; Shadow DOM prevents CSS conflicts and `textContent`-only rendering prevents XSS.
- **Smart Store Integration:**
  - **Cart-Aware Answers:** Asking *"what is in my cart"* reads your live cart and replies with item counts, quantities, demo unit/line prices, total, and an **Open cart** quick reply.
  - **In-Chat Product Cards:** Asking about laptops/audio/wearables/products returns a product card with a working **Add to cart** button.
  - **Order Tracking:** *"Track my order"* looks up `TN-XXXXXX` demo orders placed in the browser.
  - **Feedback & Persistence:** 👍/👎 ratings save to Cloud Firestore (`SQLite` locally); conversation persists per tab in `sessionStorage` with a **New chat** reset button; 8s request timeout with retry; `?mock=1` offline mock mode.

| Chat Widget Desktop (`380×620`) | Mobile Full-Screen (`390×844`) |
|---|---|
| ![TechNest Chat Widget Desktop](docs/screenshots/chat-desktop.png) | ![TechNest Chat Widget Mobile](docs/screenshots/chat-mobile.png) |

---

## Cloud Architecture

```text
User Browser (TechNest Storefront + Shadow DOM Widget)
     │ HTTPS
     ▼
Google Cloud Run (Docker: FastAPI + Uvicorn + TF-IDF + Static Widget)
     ├──► Gemini API          (low-confidence fallback using business_info.md)
     ├──► Cloud Firestore     (persistent chat_logs & thumbs up/down feedback)
     ├──► Secret Manager      (stores GEMINI_API_KEY outside code & Git)
     └──► Cloud Logging /     (structured JSON logs: intent, source, latency_ms)
          Cloud Monitoring

GitHub Push (main) ─► GitHub Actions (pytest + build) ─► Artifact Registry ─► Cloud Run
```

| Service | What it does | Why it is used |
|---|---|---|
| **Docker** | Packages Python, dependencies, and static UI into one portable container image. | Ensures identical execution locally and on Cloud Run. |
| **Artifact Registry** | Private Google Cloud registry for Docker images (`asia-south1`). | Stores versioned images deployed by Cloud Run and CI/CD. |
| **Google Cloud Run** | Serverless container runtime (`min=0`, `max=2` instances, `asia-south1`). | Public HTTPS endpoint, scales to zero when idle. |
| **Cloud Firestore** | Serverless NoSQL database (`chat_logs` & `feedback` collections). | Persists data across stateless container restarts (SQLite is local only). |
| **Secret Manager** | Encrypted vault for runtime secrets (`gemini-api-key`). | Keeps API keys out of code, images, and Git. |
| **Cloud Logging & Monitoring** | Collects single-line stdout JSON logs (`intent`, `source`, `latency_ms`). | Enables debugging and traffic audits without logging PII. |
| **GitHub Actions + WIF** | Runs `pytest` and deploys on push to `main` via OIDC tokens. | Automates CI/CD without storing JSON key files in GitHub. |

---

## Evaluation & Test Results

- **Unit & API Tests (`pytest -v`):** **8 / 8 passed**
- **Retrieval Evaluation (`python -m tests.evaluate` on 75 unseen questions at `CONFIDENCE_THRESHOLD=0.40`):**
  - In-scope intent accuracy: **86.67%** (`52/60`, target ≥ 85%)
  - Out-of-scope rejection rate: **93.33%** (`14/15`)
  - Median retrieval latency: **2.302 ms** (`p95: 3.051 ms`, target < 500 ms)
- **Playwright E2E (`tests/e2e/test_store_and_chat.py`):** **All 10 flows passed** at `1280×800` and `390×844` with **0 console errors/warnings** (see [TESTING.md](TESTING.md)).

---

## Local Setup

### Option A: Run with Docker (Recommended)
Works identically on Windows (including with Smart App Control enabled), macOS, and Linux:

```bash
docker build -t technest-chatbot:latest .
docker run --rm -p 8080:8080 -e PORT=8080 -e GEMINI_API_KEY="" technest-chatbot:latest
```

Open `http://localhost:8080` (store + chat widget) or `http://localhost:8080/docs` (Swagger API docs).

### Option B: Run Locally with Python 3.11+
1. Clone the repository and enter the folder:
   ```bash
   git clone https://github.com/Siddhesh106/technest-chatbot.git
   cd technest-chatbot
   ```
2. Create and activate a virtual environment, then install dependencies:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```
3. Configure environment variables (leave `GEMINI_API_KEY=` empty to run without an API key):
   ```bash
   cp .env.example .env
   ```
4. Start the FastAPI server:
   ```bash
   uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
   ```
5. Open `http://localhost:8000` (or `http://localhost:8000/?mock=1` to test UI mock mode).

### Running Tests
```bash
# Backend unit & API tests
pytest -v

# 75-question retrieval benchmark
python -m tests.evaluate

# Full Playwright E2E suite (requires playwright + Edge/Chromium)
python tests/e2e/test_store_and_chat.py
```

---

## Customization

### Add a New Chatbot Intent (JSON Only)
Append a new object to `"intents"` in `backend/data/intents.json` (10+ `patterns` and 2+ `responses`) and restart the server:

```json
{
  "tag": "gift_cards",
  "patterns": [
    "do you sell gift cards",
    "buy a gift voucher",
    "e-gift card options"
  ],
  "responses": [
    "TechNest digital gift cards are available and never expire."
  ],
  "quick_replies": ["Browse products", "Pricing"]
}
```

### Embed the Chat Widget on Another Website
Add a single `<script>` tag before `</body>`:

```html
<script src="https://technest-chatbot-986043246919.asia-south1.run.app/static/widget.js"></script>
```

The widget automatically calls the API at the origin of its `script.src`. Remember to include the host site's origin in `CORS_ORIGINS`.

---

## Cloud Deployment (Google Cloud)

```bash
export PROJECT_ID="YOUR_PROJECT_ID"

# 1. Enable APIs
gcloud services enable run.googleapis.com artifactregistry.googleapis.com firestore.googleapis.com secretmanager.googleapis.com

# 2. Create Firestore, Artifact Registry & least-privilege service account
gcloud firestore databases create --location=asia-south1 --type=firestore-native
gcloud artifacts repositories create technest-repo --repository-format=docker --location=asia-south1
gcloud iam service-accounts create technest-chatbot-sa --display-name="TechNest Chatbot Cloud Run SA"

for ROLE in roles/datastore.user roles/secretmanager.secretAccessor roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:technest-chatbot-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
    --role="$ROLE"
done

# 3. Build, push, and deploy
gcloud auth configure-docker asia-south1-docker.pkg.dev --quiet
IMAGE="asia-south1-docker.pkg.dev/${PROJECT_ID}/technest-repo/technest-chatbot:latest"
docker build -t "$IMAGE" .
docker push "$IMAGE"

gcloud run deploy technest-chatbot \
  --image="$IMAGE" \
  --region=asia-south1 \
  --platform=managed \
  --allow-unauthenticated \
  --service-account="technest-chatbot-sa@${PROJECT_ID}.iam.gserviceaccount.com" \
  --min-instances=0 \
  --max-instances=2 \
  --memory=512Mi \
  --set-env-vars="DB_BACKEND=firestore,CONFIDENCE_THRESHOLD=0.40,GEMINI_MODEL=gemini-flash-latest,CORS_ORIGINS=*"
```

### Delete All Cloud Resources
```bash
export PROJECT_ID="YOUR_PROJECT_ID"
gcloud run services delete technest-chatbot --region=asia-south1 --project="$PROJECT_ID" --quiet
gcloud artifacts repositories delete technest-repo --location=asia-south1 --project="$PROJECT_ID" --quiet
gcloud secrets delete gemini-api-key --project="$PROJECT_ID" --quiet
gcloud firestore databases delete --database="(default)" --project="$PROJECT_ID" --quiet
gcloud iam service-accounts delete "technest-chatbot-sa@${PROJECT_ID}.iam.gserviceaccount.com" --project="$PROJECT_ID" --quiet
```

---

## Contributing

Contributions, bug reports, and improvements are welcome!

1. **Fork** this repository and create a feature branch:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. **Keep changes focused & safe:**
   - Never commit `.env` files, API keys, service account JSON files, or local `.db` files.
   - Keep frontend changes in plain HTML, CSS, and vanilla JavaScript (render user text with `textContent` only).
   - Preserve existing tests and run the full test suite before opening a PR:
     ```bash
     pytest -v
     python -m tests.evaluate
     python tests/e2e/test_store_and_chat.py
     ```
3. **Commit** with a clear message and open a **Pull Request** describing what changed and how it was tested.
