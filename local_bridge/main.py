import sys
import asyncio
import logging
import json
from pathlib import Path
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Optional

# Force ProactorEventLoop on Windows for Playwright support
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from local_bridge.scout import run_scout_cycle, COMPANIES_PATH
from local_bridge.db import get_suitable_jobs, delete_company_hash, set_job_clicked, set_job_favorited
from local_bridge import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Job Scout & Career Page Delta Monitor")

class CompanyItem(BaseModel):
    name: str
    url: str

@app.get("/health")
def health_check():
    import os
    return {"status": "ok", "config": {
        "user_profile": config.USER_PROFILE_PATH,
        "companies_config": str(COMPANIES_PATH),
        "has_gemini_api_key": config.GEMINI_API_KEY is not None,
        "has_groq_api_key": os.getenv("GROQ_API_KEY") is not None,
        "has_openrouter_api_key": os.getenv("OPENROUTER_API_KEY") is not None,
        "has_telegram": (os.getenv("TELEGRAM_BOT_TOKEN") is not None) and (os.getenv("TELEGRAM_CHAT_ID") is not None)
    }}

@app.get("/check")
@app.post("/api/check")
async def trigger_check():
    """Triggers a manual scout cycle check on all companies."""
    logger.info("Scout check cycle triggered via API")
    result = await run_scout_cycle()
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Unknown error occurred during Scout check."))
    return result

@app.get("/api/companies", response_model=List[CompanyItem])
def get_companies():
    """Gets the list of monitored companies."""
    if not COMPANIES_PATH.exists():
        return []
    with open(COMPANIES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

@app.post("/api/companies", response_model=List[CompanyItem])
def update_companies(companies: List[CompanyItem]):
    """Saves/overwrites the list of monitored companies."""
    try:
        with open(COMPANIES_PATH, "w", encoding="utf-8") as f:
            json.dump([c.model_dump() for c in companies], f, indent=2)
        return companies
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update companies: {str(e)}")

@app.delete("/api/companies/{name}")
def delete_company(name: str):
    """Deletes a company from monitoring and resets its page hash."""
    if not COMPANIES_PATH.exists():
        raise HTTPException(status_code=404, detail="companies.json not found")
    with open(COMPANIES_PATH, "r", encoding="utf-8") as f:
        companies = json.load(f)
    
    new_companies = [c for c in companies if c["name"] != name]
    if len(new_companies) == len(companies):
        raise HTTPException(status_code=404, detail="Company not found")
        
    with open(COMPANIES_PATH, "w", encoding="utf-8") as f:
        json.dump(new_companies, f, indent=2)
        
    # Reset page hash from SQLite
    delete_company_hash(name)
    return {"success": True, "message": f"Company '{name}' deleted and hash reset."}

@app.get("/api/jobs")
def get_jobs():
    """Gets all suitable jobs from SQLite database."""
    return get_suitable_jobs()

class ClickRequest(BaseModel):
    is_clicked: bool

class FavoriteRequest(BaseModel):
    is_favorited: bool

@app.post("/api/jobs/{job_id}/click")
def update_job_clicked(job_id: str, req: ClickRequest):
    set_job_clicked(job_id, req.is_clicked)
    return {"success": True}

@app.post("/api/jobs/{job_id}/favorite")
def update_job_favorited(job_id: str, req: FavoriteRequest):
    set_job_favorited(job_id, req.is_favorited)
    return {"success": True}

# =====================================================================
# MOCK CAREER PAGES (For End-To-End Testing & Verification)
# =====================================================================

@app.get("/test-careers-bluesense", response_class=HTMLResponse)
def test_careers_bluesense(add_job: Optional[bool] = False):
    """Mock career page for Bluesense."""
    html_content = """
    <html>
    <head>
        <meta charset="utf-8">
        <title>Bluesense Careers</title>
    </head>
    <body>
        <h1>Careers at Bluesense</h1>
        <p>Join our pioneering AI startup engineering team!</p>
        <div class="jobs-list">
            <div class="job-item">
                <h2>Senior Cloud Infrastructure Engineer</h2>
                <p>Location: Boston, MA. Requirements: 5+ years AWS, Terraform, Docker.</p>
                <a href="/jobs/apply/cloud-eng">Apply Now</a>
            </div>
            <div class="job-item">
                <h2>Product Manager - AI Products</h2>
                <p>Location: Remote. Requirements: AI lifecycle delivery experience.</p>
                <a href="/jobs/apply/pm-ai">Apply Now</a>
            </div>
    """
    
    if add_job:
        html_content += """
            <div class="job-item" style="border: 2px solid green;">
                <h2>AI Systems & Intern Engineer</h2>
                <p>Location: Boston/Remote. Requirements: Student or recent graduate in Computer Engineering. Dokuz Eylül University or Yıldız Technical graduates preferred. Knowledge of Python, FastAPI, and Multi-Agent AI systems is a big plus. This position is fully remote from anywhere in the world and does not require local residence.</p>
                <a href="/jobs/apply/ai-intern-new">Apply Now</a>
            </div>
        """
        
    html_content += """
        </div>
        <footer>© 2026 Bluesense AI. All rights reserved.</footer>
    </body>
    </html>
    """
    return html_content

@app.get("/test-careers-infoera", response_class=HTMLResponse)
def test_careers_infoera(add_job: Optional[bool] = False, page: int = 1):
    """Mock career page for Infoera with pagination support."""
    if page == 1:
        html_content = """
        <html>
        <head>
            <meta charset="utf-8">
            <title>Infoera Kariyer Portal - Sayfa 1</title>
        </head>
        <body>
            <h1>Infoera Yazılım Kariyer Sayfası (Sayfa 1)</h1>
            <p>Enterprise yazılım ekosistemimize katılacak takım arkadaşları arıyoruz.</p>
            <div class="jobs-list">
                <div class="job-item">
                    <h2>Kıdemli Veritabanı Yöneticisi (DBA)</h2>
                    <p>Konum: İzmir, Türkiye. Aranan Nitelikler: 8+ yıl PostgreSQL ve database tuning tecrübesi.</p>
                    <a href="/jobs/apply/dba">Başvur</a>
                </div>
            </div>
            <div class="pagination" style="margin-top:20px;">
                <span class="current">1</span>
                <a href="/test-careers-infoera?page=2" class="next">Sonraki Page</a>
            </div>
        </body>
        </html>
        """
        if add_job:
            # Append add_job parameter to pagination links to preserve state in e2e test
            html_content = html_content.replace('/test-careers-infoera?page=2', '/test-careers-infoera?page=2&add_job=true')
    else:
        html_content = """
        <html>
        <head>
            <meta charset="utf-8">
            <title>Infoera Kariyer Portal - Sayfa 2</title>
        </head>
        <body>
            <h1>Infoera Yazılım Kariyer Sayfası (Sayfa 2)</h1>
            <p>Daha fazla ilan listeleniyor.</p>
            <div class="jobs-list">
        """
        if add_job:
            html_content += """
                <div class="job-item" style="border: 2px solid green;">
                    <h2>Yazılım Geliştirici (C# / .NET Junior)</h2>
                    <p>Konum: İzmir, Türkiye. Aranan Nitelikler: .NET Framework / ASP.NET C# bilgisine sahip, takım çalışmasına yatkın Junior mühendis.</p>
                    <a href="/jobs/apply/net-junior-dev">Başvur</a>
                </div>
            """
        else:
            html_content += """
                <div class="job-item">
                    <h2>Kıdemli Sistem Yöneticisi</h2>
                    <p>Konum: İstanbul. Aranan Nitelikler: Linux, Kubernetes tecrübesi.</p>
                    <a href="/jobs/apply/sysadmin">Başvur</a>
                </div>
            """
        html_content += """
            </div>
            <div class="pagination" style="margin-top:20px;">
                <a href="/test-careers-infoera?page=1" class="prev">Önceki Page</a>
                <span class="current">2</span>
            </div>
        </body>
        </html>
        """
        if add_job:
            html_content = html_content.replace('/test-careers-infoera?page=1', '/test-careers-infoera?page=1&add_job=true')
            
    return html_content

# =====================================================================
# FRONTEND SPA DASHBOARD (Glassmorphism Dark UI)
# =====================================================================

@app.get("/", response_class=HTMLResponse)
def get_dashboard_ui():
    html_content = """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🕵️‍♂️ Job Scout Dashboard</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-color: #0c0a1c;
            --card-bg: rgba(255, 255, 255, 0.03);
            --border-color: rgba(255, 255, 255, 0.06);
            --violet: #6366f1;
            --violet-hover: #4f46e5;
            --teal: #06b6d4;
            --rose: #f43f5e;
            --text-primary: #f8fafc;
            --text-secondary: #94a3b8;
        }

        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
            font-family: 'Outfit', sans-serif;
        }

        body {
            background-color: var(--bg-color);
            background-image: 
                radial-gradient(circle at 10% 20%, rgba(99, 102, 241, 0.1) 0%, transparent 40%),
                radial-gradient(circle at 90% 80%, rgba(6, 182, 212, 0.1) 0%, transparent 40%);
            color: var(--text-primary);
            min-height: 100vh;
            padding: 40px 20px;
        }

        .container {
            max-width: 1200px;
            margin: 0 auto;
        }

        /* Glass Header */
        header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border-color);
            padding: 20px 30px;
            border-radius: 16px;
            margin-bottom: 30px;
            box-shadow: 0 4px 30px rgba(0, 0, 0, 0.2);
        }

        .logo {
            display: flex;
            align-items: center;
            gap: 12px;
            font-size: 24px;
            font-weight: 700;
            background: linear-gradient(135deg, var(--text-primary) 0%, var(--text-secondary) 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .btn {
            background: linear-gradient(135deg, var(--violet) 0%, #4f46e5 100%);
            color: white;
            border: none;
            padding: 12px 24px;
            border-radius: 8px;
            font-weight: 600;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 8px;
            transition: all 0.3s ease;
            box-shadow: 0 4px 14px rgba(99, 102, 241, 0.3);
        }

        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(99, 102, 241, 0.4);
        }

        .btn:active {
            transform: translateY(0);
        }

        .btn-secondary {
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            color: var(--text-primary);
            box-shadow: none;
        }

        .btn-secondary:hover {
            background: rgba(255, 255, 255, 0.08);
            box-shadow: none;
        }

        /* Stats Grid */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }

        .stat-card {
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border-color);
            padding: 24px;
            border-radius: 16px;
            display: flex;
            align-items: center;
            gap: 20px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
        }

        .stat-icon {
            font-size: 32px;
            width: 60px;
            height: 60px;
            background: rgba(99, 102, 241, 0.1);
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: var(--violet);
        }

        .stat-card:nth-child(2) .stat-icon {
            background: rgba(6, 182, 212, 0.1);
            color: var(--teal);
        }

        .stat-info h3 {
            font-size: 14px;
            font-weight: 500;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }

        .stat-info p {
            font-size: 28px;
            font-weight: 700;
        }

        /* Tabs */
        .tabs {
            display: flex;
            gap: 15px;
            margin-bottom: 25px;
            border-bottom: 1px solid var(--border-color);
            padding-bottom: 10px;
        }

        .tab {
            font-size: 16px;
            font-weight: 600;
            color: var(--text-secondary);
            cursor: pointer;
            padding: 8px 16px;
            border-radius: 8px;
            transition: all 0.3s ease;
        }

        .tab.active {
            color: var(--text-primary);
            background: rgba(255, 255, 255, 0.05);
        }

        .tab-content {
            display: none;
        }

        .tab-content.active {
            display: block;
        }

        /* Jobs Tab UI */
        .jobs-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
            gap: 20px;
        }

        .job-card {
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            padding: 24px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 16px;
            transition: all 0.3s ease;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
        }

        .job-card:hover {
            transform: translateY(-4px);
            border-color: rgba(99, 102, 241, 0.2);
            box-shadow: 0 8px 30px rgba(0, 0, 0, 0.25);
        }

        .job-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 12px;
        }

        .job-title {
            font-size: 18px;
            font-weight: 700;
            line-height: 1.3;
        }

        .job-company {
            font-size: 14px;
            color: var(--text-secondary);
            font-weight: 500;
            margin-top: 4px;
        }

        .score-badge {
            width: 48px;
            height: 48px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 14px;
            flex-shrink: 0;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
        }

        .score-high {
            background: rgba(16, 185, 129, 0.15);
            color: #10b981;
            border: 2px solid #10b981;
        }

        .score-med {
            background: rgba(245, 158, 11, 0.15);
            color: #f59e0b;
            border: 2px solid #f59e0b;
        }

        .job-meta {
            font-size: 14px;
            color: var(--text-secondary);
            display: flex;
            gap: 16px;
        }

        .job-meta span {
            display: flex;
            align-items: center;
            gap: 6px;
        }

        .job-reason {
            background: rgba(255, 255, 255, 0.015);
            border-left: 3px solid var(--teal);
            padding: 10px 12px;
            border-radius: 0 8px 8px 0;
            font-size: 14px;
            color: var(--text-secondary);
            font-style: italic;
            line-height: 1.4;
        }

        /* Companies Setup Layout */
        .settings-layout {
            display: grid;
            grid-template-columns: 1fr 2fr;
            gap: 30px;
        }

        @media (max-width: 800px) {
            .settings-layout {
                grid-template-columns: 1fr;
            }
        }

        .card-title {
            font-size: 18px;
            font-weight: 700;
            margin-bottom: 20px;
            display: flex;
            align-items: center;
            gap: 8px;
        }

        .form-card {
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            padding: 24px;
            border-radius: 16px;
            height: fit-content;
        }

        .form-group {
            margin-bottom: 16px;
        }

        .form-group label {
            display: block;
            font-size: 14px;
            color: var(--text-secondary);
            margin-bottom: 6px;
            font-weight: 500;
        }

        .form-input {
            width: 100%;
            background: rgba(0, 0, 0, 0.2);
            border: 1px solid var(--border-color);
            color: var(--text-primary);
            padding: 12px;
            border-radius: 8px;
            font-size: 14px;
            transition: all 0.3s ease;
        }

        .form-input:focus {
            outline: none;
            border-color: var(--violet);
            box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.15);
        }

        .company-list-card {
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            padding: 24px;
            border-radius: 16px;
        }

        .company-table {
            width: 100%;
            border-collapse: collapse;
        }

        .company-table th, .company-table td {
            text-align: left;
            padding: 14px 12px;
            border-bottom: 1px solid var(--border-color);
        }

        .company-table th {
            color: var(--text-secondary);
            font-weight: 600;
            font-size: 14px;
        }

        .company-table td {
            font-size: 15px;
        }

        .company-name {
            font-weight: 600;
        }

        .company-url {
            color: var(--teal);
            text-decoration: none;
            font-size: 14px;
            max-width: 300px;
            display: inline-block;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }

        .company-url:hover {
            text-decoration: underline;
        }

        .btn-delete {
            background: rgba(244, 63, 94, 0.1);
            color: var(--rose);
            border: 1px solid rgba(244, 63, 94, 0.2);
            padding: 6px 12px;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 600;
            font-size: 13px;
            transition: all 0.3s ease;
        }

        .btn-delete:hover {
            background: var(--rose);
            color: white;
        }

        /* Loading Spinner */
        .spinner {
            display: inline-block;
            width: 20px;
            height: 20px;
            border: 3px solid rgba(255, 255, 255, 0.3);
            border-radius: 50%;
            border-top-color: white;
            animation: spin 1s ease-in-out infinite;
        }

        @keyframes spin {
            to { transform: rotate(360deg); }
        }

        .btn-favorite {
            background: none;
            border: none;
            cursor: pointer;
            padding: 8px;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 50%;
            transition: all 0.2s ease;
            color: var(--text-secondary);
        }

        .btn-favorite:hover {
            background: rgba(255, 255, 255, 0.1);
            color: #ffd700;
        }

        .btn-favorite.active {
            color: #ffd700;
        }

        .favorite-icon {
            width: 20px;
            height: 20px;
            fill: none;
            stroke: currentColor;
            stroke-width: 1.5;
            transition: all 0.2s ease;
        }

        .btn-favorite.active .favorite-icon {
            fill: #ffd700;
            stroke: #ffd700;
            transform: scale(1.15);
        }

        .loading-screen {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(12, 10, 28, 0.8);
            backdrop-filter: blur(8px);
            z-index: 1000;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 20px;
            opacity: 0;
            pointer-events: none;
            transition: opacity 0.3s ease;
        }

        .loading-screen.active {
            opacity: 1;
            pointer-events: auto;
        }

        .loading-text {
            font-size: 18px;
            font-weight: 600;
            color: var(--text-primary);
        }

        .empty-state {
            grid-column: 1 / -1;
            text-align: center;
            padding: 60px;
            color: var(--text-secondary);
        }

        .empty-icon {
            font-size: 48px;
            margin-bottom: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
        <!-- Header -->
        <header>
            <div class="logo">
                <span>🕵️‍♂️</span> Job Scout Dashboard
            </div>
            <button class="btn" id="btn-scan" onclick="triggerScan()">
                <span>⚡</span> Şimdi Tara
            </button>
        </header>

        <!-- Stats Grid -->
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-icon">🏢</div>
                <div class="stat-info">
                    <h3>Takip Edilen Şirketler</h3>
                    <p id="stat-companies">0</p>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">🎯</div>
                <div class="stat-info">
                    <h3>Eşleşen Uygun İlanlar</h3>
                    <p id="stat-jobs">0</p>
                </div>
            </div>
        </div>

        <!-- Navigation Tabs -->
        <div class="tabs">
            <div class="tab active" onclick="switchTab('jobs', this)">Uygun İlanlar</div>
            <div class="tab" onclick="switchTab('favorites', this)">Favoriler ⭐</div>
            <div class="tab" onclick="switchTab('visited', this)">Bakılanlar 👁️</div>
            <div class="tab" onclick="switchTab('companies', this)">Şirket Yönetimi</div>
        </div>

        <!-- Jobs Tab Content -->
        <div id="content-jobs" class="tab-content active">
            <div class="jobs-grid" id="jobs-list">
                <!-- Loaded dynamically -->
            </div>
        </div>

        <!-- Favorites Tab Content -->
        <div id="content-favorites" class="tab-content">
            <div class="jobs-grid" id="favorites-list">
                <!-- Loaded dynamically -->
            </div>
        </div>

        <!-- Visited Tab Content -->
        <div id="content-visited" class="tab-content">
            <div class="jobs-grid" id="visited-list">
                <!-- Loaded dynamically -->
            </div>
        </div>

        <!-- Companies Management Content -->
        <div id="content-companies" class="tab-content">
            <div class="settings-layout">
                <!-- Left: Form -->
                <div class="form-card">
                    <div class="card-title">➕ Yeni Şirket Ekle</div>
                    <form id="form-add-company" onsubmit="addCompany(event)">
                        <div class="form-group">
                            <label for="company-name">Şirket Adı</label>
                            <input type="text" id="company-name" class="form-input" placeholder="Örn: Bluesense" required>
                        </div>
                        <div class="form-group">
                            <label for="company-url">Kariyer Sayfası URL'i</label>
                            <input type="url" id="company-url" class="form-input" placeholder="Örn: https://example.com/careers" required>
                        </div>
                        <button type="submit" class="btn" style="width: 100%;">Ekle</button>
                    </form>
                </div>

                <!-- Right: Monitored list -->
                <div class="company-list-card">
                    <div class="card-title">🏢 Takip Edilen Şirketler</div>
                    <table class="company-table">
                        <thead>
                            <tr>
                                <th>Şirket</th>
                                <th>Kariyer Sayfası</th>
                                <th>İşlem</th>
                            </tr>
                        </thead>
                        <tbody id="companies-table-body">
                            <!-- Loaded dynamically -->
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>

    <!-- Loading Overlay -->
    <div class="loading-screen" id="loading-overlay">
        <div class="spinner" style="width: 48px; height: 48px; border-width: 4px;"></div>
        <div class="loading-text">Kariyer sayfaları Playwright ile taranıyor ve LLM ile analiz ediliyor...</div>
    </div>

    <script>
        // Init logic
        document.addEventListener('DOMContentLoaded', () => {
            fetchCompanies();
            fetchJobs();
        });

        function switchTab(tabId, el) {
            // Toggle active classes on tabs
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            el.classList.add('active');

            // Toggle active content
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            document.getElementById(`content-${tabId}`).classList.add('active');
        }

        async function fetchCompanies() {
            try {
                const res = await fetch('/api/companies');
                const companies = await res.json();
                
                // Update stats
                document.getElementById('stat-companies').innerText = companies.length;

                // Populate Table
                const tbody = document.getElementById('companies-table-body');
                if (companies.length === 0) {
                    tbody.innerHTML = `<tr><td colspan="3" style="text-align:center;color:var(--text-secondary);">Henüz şirket eklenmemiş.</td></tr>`;
                    return;
                }

                tbody.innerHTML = companies.map(c => `
                    <tr>
                        <td class="company-name">${escapeHtml(c.name)}</td>
                        <td><a href="${escapeHtml(c.url)}" target="_blank" class="company-url">${escapeHtml(c.url)}</a></td>
                        <td>
                            <button class="btn-delete" onclick="deleteCompany('${escapeHtml(c.name)}')">Sil</button>
                        </td>
                    </tr>
                `).join('');
            } catch (err) {
                console.error("Şirketler listesi yüklenemedi:", err);
            }
        }

        async function fetchJobs() {
            try {
                const res = await fetch('/api/jobs');
                const jobs = await res.json();
                
                // Partition jobs
                const newJobs = jobs.filter(j => !j.is_clicked && !j.is_favorited);
                const favoriteJobs = jobs.filter(j => j.is_favorited);
                const visitedJobs = jobs.filter(j => j.is_clicked && !j.is_favorited);

                // Update stats (inbox count)
                document.getElementById('stat-jobs').innerText = newJobs.length;

                // Render each grid
                renderJobGrid('jobs-list', newJobs, "Henüz yeni ve incelenmemiş bir ilan bulunamadı.");
                renderJobGrid('favorites-list', favoriteJobs, "Henüz favorilere eklenmiş ilan bulunmuyor.");
                renderJobGrid('visited-list', visitedJobs, "Henüz incelenmiş/tıklanmış ilan bulunmuyor.");
            } catch (err) {
                console.error("İş ilanları yüklenemedi:", err);
            }
        }

        function renderJobGrid(containerId, jobList, emptyMessage) {
            const grid = document.getElementById(containerId);
            if (jobList.length === 0) {
                grid.innerHTML = `
                    <div class="empty-state">
                        <div class="empty-icon">🔍</div>
                        <h3>${emptyMessage}</h3>
                        <p style="margin-top:8px;">Takip ettiğiniz sayfaları "Şimdi Tara" butonuyla tarayabilirsiniz.</p>
                    </div>
                `;
                return;
            }

            grid.innerHTML = jobList.map(j => `
                <div class="job-card">
                    <div>
                        <div class="job-header">
                            <div style="flex-grow: 1; min-width: 0;">
                                <div class="job-title">${escapeHtml(j.title)}</div>
                                <div class="job-company">${escapeHtml(j.company)}</div>
                            </div>
                            <div style="display: flex; align-items: center; gap: 8px; flex-shrink: 0;">
                                <button class="btn-favorite ${j.is_favorited ? 'active' : ''}" onclick="toggleFavorite('${j.id}', ${j.is_favorited})" title="${j.is_favorited ? 'Favorilerden Çıkar' : 'Favorilere Ekle'}">
                                    <svg viewBox="0 0 24 24" class="favorite-icon">
                                        <path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"/>
                                    </svg>
                                </button>
                                <div class="score-badge ${j.score >= 80 ? 'score-high' : 'score-med'}">
                                    %${j.score}
                                </div>
                            </div>
                        </div>
                        <div class="job-meta" style="margin-top:12px;">
                            <span>📍 ${escapeHtml(j.location || 'Remote/Belirtilmemiş')}</span>
                            <span>🕒 ${formatDate(j.processed_at)}</span>
                        </div>
                    </div>
                    
                    <div class="job-reason">
                        ${escapeHtml(j.reason || 'Yapay zeka analiz raporu bulunmuyor.')}
                    </div>
                    
                    <button class="btn btn-secondary" onclick="markAsClicked('${j.id}', '${escapeHtml(j.link)}')">
                        Sayfaya Git 🚀
                    </button>
                </div>
            `).join('');
        }

        async function toggleFavorite(jobId, currentFavorited) {
            try {
                await fetch(`/api/jobs/${jobId}/favorite`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ is_favorited: !currentFavorited })
                });
                fetchJobs();
            } catch (err) {
                console.error("Favori güncelleme hatası:", err);
            }
        }

        async function markAsClicked(jobId, link) {
            window.open(link, '_blank');
            try {
                await fetch(`/api/jobs/${jobId}/click`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ is_clicked: true })
                });
                fetchJobs();
            } catch (err) {
                console.error("Tıklanma güncelleme hatası:", err);
            }
        }

        async function addCompany(e) {
            e.preventDefault();
            const nameInput = document.getElementById('company-name');
            const urlInput = document.getElementById('company-url');

            const newCompany = {
                name: nameInput.value.trim(),
                url: urlInput.value.trim()
            };

            try {
                // Fetch current companies
                const getRes = await fetch('/api/companies');
                const current = await getRes.json();
                
                // Append
                current.push(newCompany);

                // Save
                const postRes = await fetch('/api/companies', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(current)
                });

                if (postRes.ok) {
                    nameInput.value = '';
                    urlInput.value = '';
                    fetchCompanies();
                    
                    // Trigger scan automatically to crawl the newly added company career page!
                    triggerScan();
                }
            } catch (err) {
                console.error("Şirket eklenemedi:", err);
            }
        }

        async function deleteCompany(name) {
            if (!confirm(`"${name}" şirketini silmek istediğinize emin misiniz?`)) return;
            try {
                const res = await fetch(`/api/companies/${encodeURIComponent(name)}`, {
                    method: 'DELETE'
                });
                if (res.ok) {
                    fetchCompanies();
                    fetchJobs();
                }
            } catch (err) {
                console.error("Şirket silinemedi:", err);
            }
        }

        async function triggerScan() {
            const overlay = document.getElementById('loading-overlay');
            overlay.classList.add('active');
            try {
                const res = await fetch('/api/check', { method: 'POST' });
                if (res.ok) {
                    const result = await res.json();
                    fetchJobs();
                } else {
                    alert("Tarama hatası: API kotalarınızı veya bağlantı ayarlarınızı kontrol edin.");
                }
            } catch (err) {
                console.error("Tarama tetiklenemedi:", err);
            } finally {
                overlay.classList.remove('active');
            }
        }

        // Helpers
        function escapeHtml(str) {
            if (!str) return '';
            return str.replace(/&/g, "&amp;")
                      .replace(/</g, "&lt;")
                      .replace(/>/g, "&gt;")
                      .replace(/"/g, "&quot;")
                      .replace(/'/g, "&#039;");
        }

        function formatDate(isoStr) {
            if (!isoStr) return '';
            try {
                const date = new Date(isoStr);
                return date.toLocaleDateString('tr-TR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
            } catch (e) {
                return isoStr;
            }
        }
    </script>
</body>
</html>"""
    return HTMLResponse(content=html_content)
