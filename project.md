# Comprehensive Architecture & Requirements Specification: 
# Zero-Cost Hybrid Multi-Agent Job Application & Career Automation System

## 1. Project Overview & Philosophy
The objective of this project is to build a high-efficiency, robust, and **completely zero-cost (0 TL)** job application and career tracking ecosystem. 

Traditional automation relying on static CSS selectors breaks whenever a target website updates its frontend. This architecture solves the layout fragility issue by introducing a **Hybrid Orchestration & Vision-Based Web Agent Maimari**. 

*   **n8n (Self-Hosted Community Edition)** acts as the central scheduler, database state-machine, intelligence layer, and router.
*   **Browser-Use (Open Source, Local Execution)** acts as the tactile browser agent that visually and contextually navigates, loads CVs, and submittals using a local browser engine without brittle DOM querying.
*   **Google Gemini 2.5 Flash / Flash-Lite** acts as the high-speed, cost-free LLM infrastructure providing semantic routing, evaluation, and precise multi-language generation.

---

## 2. Infrastructure & Tech Stack (Zero-Cost Focus)
*   **Core Orchestrator:** n8n Self-Hosted Community Edition (Deployed via Docker Desktop locally, utilizing the Sustainable Use License for unlimited free execution workflows).
*   **Local Web Automation:** Python 3.11+ using the open-source `browser-use` framework coupled with native `playwright` (Asynchronous engine executed entirely on the user's host CPU/RAM to eliminate cloud-browser runtime fees).
*   **Intelligence Layer (LLM):** Google Gemini 2.5 Flash and Gemini 2.5 Flash-Lite APIs (Configured under the Google AI Studio Free Tier limits).
*   **Database:** SQLite or lightweight PostgreSQL instance controlled cleanly via n8n SQL/Airtable nodes or local ORM to retain application logs and prevent duplicate processing.
*   **Human-In-The-Loop Hub:** Telegram Bot API (Free async error-handling gateway).

---

## 3. Core System Architecture

                            [ n8n Core Engine (Self-Hosted Docker) ]
                                               │
            ┌──────────────────────────────────┴──────────────────────────────────┐
            ▼                                  ▼                                  ▼
  [ 1. Discovery/Scout ]             [ 2. Context Analyzer ]           [ 3. Local Automation Bridge ]
   Cron/HTTP Monitoring              Gemini 2.5 Evaluator              FastAPI + Browser-Use Python
 Tracks Career Page Deltas          Checks Match & Forms Lang          Controls Local Playwright Core


 ### 3.1. Phase 1: Discovery & Delta Monitoring (n8n Scout)
*   **Mechanism:** Scheduled `Cron Trigger` nodes execution.
*   **Execution:** Fetches targeted web endpoints via `HTTP Request`. Raw page content strings are evaluated against historical values.
*   **Delta Identification:** If an altered hash/content schema is recognized, individual URLs and listing data blocks are piped ahead, ensuring idempotency and preventing duplicate runs.

### 3.2. Phase 2: Cognitive Parsing & Language Mapping (n8n + Gemini 2.5)
*   When a new position is captured, the complete text block is delivered to the `Gemini 2.5 Flash/Flash-Lite` node.
*   **Semantic Matching Matrix:** The model performs an instant scoring analysis against the user's technical background profile parameters (e.g., Python, .NET, AI orchestrations). If relevant, it tags the post `is_suitable = True`.
*   **Dynamic Language Detection & Field Matching (CRITICAL):**
    *   The LLM parses open text fields, custom essay inputs, or question strings (e.g., *"Why do you want to join our engineering division?"* or *"Kariyer hedeflerinizi özetleyin"*).
    *   **The Conditional Rule:** If the query/form text is identified as English, Gemini compiles the response string purely in **English**. If the text is Turkish, it compiles a natural, professional response strictly in **Turkish**.
    *   This dynamic context bundle is packed into a pristine JSON schema and passed downstream.

### 3.3. Phase 3: High-Fidelity Execution (Lokal Python Bridge)
*   Because n8n cannot natively launch local sandboxed browsers without performance bottlenecks, it passes the JSON instruction load to a lightweight, local **FastAPI Webhook Service** executing on the host machine.
*   The service consumes the target URL and configuration parameters, initializing the open-source `browser-use` agent loop.
*   **Vision & Context Interaction:** The agent does not scan for explicit class strings or element IDs. It visually reads the screen matrix, infers input fields (First Name, Portfolio Links, File Dropzones), handles text inputs natively, binds the target profile attachment (CV PDF), and issues form submissions.

---

## 4. System Specification Configuration

### 4.1. User Base Profile Schema (`user_profile.json`)
The local agent draws variables dynamically from this standard structural layout containing explicit candidate credentials:

```json
{
  "personal_info": {
    "first_name": "Your",
    "last_name": "Name",
    "email": "your.email@example.com",
    "phone": "+90XXXXXXXXXX",
    "current_location": "City, Country",
    "linkedin": "https://linkedin.com/in/your-profile",
    "github": "https://github.com/your-username"
  },
  "education": {
    "degree": "B.Sc., Computer Engineering",
    "institution": "Dokuz Eylül University",
    "location": "Izmir, Türkiye",
    "duration": "2022 - 2026",
    "preparatory_year": "English Prep Year, Yıldız Technical University (2021 - 2022)"
  },
  "professional_summary": "Junior Software Engineer and Computer Engineering graduate from Dokuz Eylül University with hands-on experience in full-stack web development, object-oriented programming, and data science. Proficient in Java, Python, C#, and modern web frameworks. Demonstrated ability to design and deliver end-to-end software projects including multi-agent AI systems and microservices architectures.",
  "experience": [
    {
      "role": "AI Engineer Intern",
      "company": "Bluesense",
      "location": "Boston, MA (Remote/Hybrid)",
      "duration": "Jul 2026 - Present",
      "highlights": [
        "Training and fine-tuning AI models, conducting data preprocessing, feature engineering, and model evaluation.",
        "Contributing to core AI architecture of projects, including the SmartBeauty platform, implementing efficient algorithmic solutions."
      ]
    },
    {
      "role": "Software Development Intern",
      "company": "Infoera Software",
      "location": "Izmir, Türkiye",
      "duration": "Jul 2025 - Sep 2025",
      "highlights": [
        "Gained hands-on experience with .NET Framework / ASP.NET in an enterprise software development environment.",
        "Contributed to backend development tasks and learned professional software workflows."
      ]
    }
  ],
  "technical_skills": {
    "programming_languages": ["Java", "Python", "C#", "C", "JavaScript"],
    "web_and_backend": ["FastAPI", "React", "Node.js", "ASP.NET", "REST API design"],
    "data_science_and_ml": ["NLP", "NumPy", "Pandas", "Scikit-learn", "Matplotlib", "Seaborn"],
    "databases_and_etl": ["SQL", "NoSQL", "ETL Processes", "Database Management"],
    "ai_and_llm_orchestration": ["Multi-Agent Systems", "LLM Integration (OpenAI / Azure OpenAI)", "Pydantic", "Retrieval-Augmented Generation (RAG)"],
    "core_cs_concepts": ["OOP", "Data Structures & Algorithms", "Algorithm Analysis"],
    "tools_and_platforms": ["Git/GitHub", "Linux (Ubuntu, Arch, Kali)", "Unity 3D"]
  },
  "projects": [
    {
      "name": "Multi-Agent AI System",
      "tech_stack": ["Next.js", "Python"],
      "description": "Designed and built a multi-agent AI workflow system integrating LLM orchestration."
    },
    {
      "name": "Microservices Application",
      "tech_stack": ["ASP.NET"],
      "description": "Developed a microservices-based architecture demonstrating service decomposition and API communication."
    }
  ],
  "languages": {
    "Turkish": "Native",
    "English": "C1-Advance",
    "German": "A1"
  },
  "cv_local_path": "./cv.pdf"
}