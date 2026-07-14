import json
import hashlib
import logging
import urllib.request
import urllib.parse
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright
from local_bridge import config
from local_bridge import db
from local_bridge.llm import generate_content_with_fallback

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

COMPANIES_PATH = Path(config.USER_PROFILE_PATH).parent / "companies.json"

# Non-technical role title keywords — code enforces max score regardless of LLM
NON_TECH_KEYWORDS = [
    "growth manager", "user acquisition", "marketing", "brand",
    "hr ", "human resources", "legal", "compliance", "finance",
    "fp&a", "financial planning", "business partner", "designer",
    "product designer", "graphic", "ui/ux", "ux designer",
]
PARTIAL_TECH_KEYWORDS = [
    "product manager", "web product", "it support", "it specialist",
    "security engineer", "devops",
]


# ─────────────────────────────────────────────────────────────────────────────
# Page fetching
# ─────────────────────────────────────────────────────────────────────────────

async def fetch_page_text_with_playwright(url: str) -> str:
    """Fetches text content of a career page, handling pagination and 'Load More' buttons up to 5 pages."""
    logger.info(f"Fetching URL with Playwright: {url}")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            logger.warning(f"Timeout/networkidle for {url}: {e}")

        await page.wait_for_timeout(3000)

        # Helper to convert links to md format
        async def process_links():
            await page.evaluate("""() => {
                const anchors = document.querySelectorAll('a');
                for (const a of anchors) {
                    const href = a.getAttribute('href');
                    if (href && href.trim() && !href.startsWith('javascript:')) {
                        const txt = a.textContent.trim();
                        // Only add formatting if not already converted
                        if (txt && !txt.includes('](')) {
                            a.textContent = `[${txt}](${href.trim()})`;
                        }
                    }
                }
            }""")

        await process_links()
        
        all_pages_text = []
        first_page_text = await page.locator("body").inner_text()
        all_pages_text.append(first_page_text)

        # Pagination & Load More Loop
        max_pages = 5
        current_page = 1
        visited_identifiers = set()

        while current_page < max_pages:
            load_more_keywords = [
                "load more", "show more", "view more", "more jobs", "next", "sonraki", "ilerle",
                "daha fazla", "daha fazla goster", "daha fazla yukle",
                "ilanlari goster", "tümünü gör", "tumunu gor", ">", "»", "›"
            ]

            # Find clickable candidate in browser
            candidate = await page.evaluate("""(args) => {
                const kws = args.kws;
                const curPage = args.curPage;
                const elements = Array.from(document.querySelectorAll('button, a, [role="button"], .btn, .button'));
                
                // 1. Check keyword-based pagination / load more
                for (const el of elements) {
                    if (!el.offsetParent) continue; // must be visible
                    const txt = el.textContent.trim().toLowerCase();
                    if (!txt) continue;
                    
                    for (const kw of kws) {
                        if (kw === '>' || kw === '»' || kw === '›') {
                            if (txt === kw || (txt.length < 5 && txt.includes(kw))) {
                                return { text: el.textContent.trim(), tag: el.tagName };
                            }
                        } else if (txt.includes(kw)) {
                            if (txt.includes('@') || txt.includes('apply') || txt.includes('basvur')) continue;
                            return { text: el.textContent.trim(), tag: el.tagName };
                        }
                    }
                }

                // 2. Check next page number (e.g. current_page + 1)
                const next_num = (curPage + 1).toString();
                for (const el of elements) {
                    if (!el.offsetParent) continue;
                    if (el.textContent.trim() === next_num) {
                        return { text: el.textContent.trim(), tag: el.tagName };
                    }
                }

                return null;
            }""", {"kws": load_more_keywords, "curPage": current_page})


            if not candidate:
                logger.info(f"No pagination element found after page {current_page}.")
                break

            identifier = f"{candidate['tag']}_{candidate['text']}"
            if identifier in visited_identifiers:
                logger.info(f"Already clicked '{identifier}'. Stopping loop to prevent cycles.")
                break

            visited_identifiers.add(identifier)
            logger.info(f"Clicking pagination element: '{candidate['text']}'")

            # Click it natively using Playwright python locator to avoid context destruction errors on navigation
            clicked = False
            try:
                locator = page.get_by_text(candidate['text'], exact=True).first
                if not await locator.is_visible():
                    locator = page.get_by_text(candidate['text'], exact=False).first
                await locator.click(timeout=10000)
                clicked = True
            except Exception as click_err:
                logger.warning(f"Locator click failed for '{candidate['text']}': {click_err}")
                clicked = False
                break


            # Wait for content to load and settle
            await page.wait_for_timeout(3000)
            await process_links()

            # Append the text content of the newly loaded page state
            new_text = await page.locator("body").inner_text()
            all_pages_text.append(new_text)
            current_page += 1

        await browser.close()
        
        # Merge all page states
        return "\n\n--- PAGE DELIMITER ---\n\n".join(all_pages_text)



# ─────────────────────────────────────────────────────────────────────────────
# Telegram notification
# ─────────────────────────────────────────────────────────────────────────────

def send_telegram_notification(message: str) -> bool:
    token = getattr(config, "TELEGRAM_BOT_TOKEN", None)
    chat_id = getattr(config, "TELEGRAM_CHAT_ID", None)
    if not token or not chat_id:
        logger.warning("Telegram not configured. Skipping.")
        return False
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = json.dumps({
            "chat_id": chat_id, "text": message,
            "parse_mode": "HTML", "disable_web_page_preview": True
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if json.loads(resp.read()).get("ok"):
                logger.info("Telegram notification sent.")
                return True
    except Exception as e:
        logger.error(f"Telegram failed: {e}")
    return False


# ─────────────────────────────────────────────────────────────────────────────
# Step 1: Extract all job titles/links (lightweight — no evaluation)
# ─────────────────────────────────────────────────────────────────────────────

async def extract_job_listings(company_name: str, page_text: str, url: str) -> list:
    """
    LLM Call 1: Extract ONLY title + location + link from page text.
    Minimal output → no truncation risk → captures ALL jobs.
    Returns [{title, location, link}, ...] or None on LLM failure.
    """
    logger.info(f"[{company_name}] Step 1/2: Extracting job list...")

    # Sanitize — remove null bytes and replace encoding errors
    safe_text = page_text.encode("utf-8", errors="replace").decode("utf-8").replace("\x00", "")

    prompt = (
        f"Extract ALL active job listings from this career page for {company_name}.\n"
        "Return your answer as a JSON object.\n\n"
        f"PAGE TEXT:\n{safe_text}\nEND\n\n"
        "For EACH job found output ONLY 4 fields in the JSON:\n"
        "- title: exact job title\n"
        "- location: exact location (e.g. Istanbul, Barcelona, Remote)\n"
        "- link: job URL or relative path from the text, or empty string\n"
        "- experience: required years of experience if mentioned in text (e.g. '3 years', '5+ years', or empty string/not specified)\n\n"
        'Return ONLY valid JSON: {"jobs": [{"title": "...", "location": "...", "link": "...", "experience": "..."}, ...]}\n'
        "No markdown. No explanation."
    )


    try:
        raw = generate_content_with_fallback(prompt, json_mode=True)
        clean = raw.strip().lstrip("```json").lstrip("```").rstrip("`").strip()
        data = json.loads(clean)

        if isinstance(data, dict):
            jobs = data.get("jobs", [])
            if not jobs:
                for v in data.values():
                    if isinstance(v, list):
                        jobs = v
                        break
        elif isinstance(data, list):
            jobs = data
        else:
            jobs = []

        for job in jobs:
            link = job.get("link", "").strip()
            job["link"] = urllib.parse.urljoin(url, link) if link else url

        logger.info(f"[{company_name}] Extracted {len(jobs)} listings.")
        return jobs

    except Exception as e:
        logger.error(f"[{company_name}] extract_job_listings failed: {e}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Step 2: Evaluate new jobs in batches of max 10 (prevents truncation)
# ─────────────────────────────────────────────────────────────────────────────

async def _evaluate_single_batch(
    company_name: str, jobs_chunk: list, user_profile: dict, chunk_idx: int
) -> list:
    """Evaluate up to 10 jobs in one LLM call. Returns list of evaluations."""
    location_prefs = user_profile.get("location_preferences", {})
    preferred_cities = location_prefs.get("preferred_cities_in_turkey", ["Istanbul", "Izmir", "Ankara"])

    jobs_text = "\n".join([
        f"{i+1}. {j.get('title', '')} | {j.get('location', '')} | Experience: {j.get('experience', 'Not Specified')}"
        for i, j in enumerate(jobs_chunk)
    ])

    n = len(jobs_chunk)
    prompt = (
        "You are a career scout evaluating job listings for a JUNIOR / Entry-Level Software Engineer / AI Engineer candidate.\n"
        "Evaluate each job below for skill fit. Return your answer as a JSON object.\n\n"
        "CANDIDATE (JUNIOR):\n"
        f"{user_profile.get('professional_summary', '')}\n"
        f"Skills: {json.dumps(user_profile.get('technical_skills', {}), ensure_ascii=False)}\n\n"
        "SCORING RULES (STRICT):\n"
        "- The candidate is JUNIOR. Do NOT match Senior, Lead, Staff, Principal, Director, Architect, or Manager positions.\n"
        "- Score 80-100: Junior/Mid-level direct technical match: Software Engineering, Backend, Full-Stack, AI/ML, Data Science, Applied AI\n"
        "- Score 50-79: Partial overlap, or role with some technical component (e.g. DevOps, QA)\n"
        "- Score 0-49: Non-technical (Marketing, HR, Finance), or Senior/Lead/Management/High-experience roles (which the candidate is not qualified for).\n"
        "- Explicit experience check: The candidate has max 3 years of experience. Score below 50% and mark as unsuitable any role that explicitly requires 4+ or 5+ years of experience (e.g., '5+ years', 'min 5 years', '4 years').\n"
        "NEVER score Senior, Lead, Principal, Architect, or Manager roles above 50.\n"
        "NEVER score Marketing/Growth/HR/Legal/Finance above 40.\n"
        "NEVER score Design/PM above 50 unless coding is required.\n\n"
        f"LOCATION RULES (Preferred Turkey cities: {', '.join(preferred_cities)}):\n"
        "- Turkey city or Remote -> location OK\n"
        "- Abroad + visa/relocation mentioned -> location OK\n"
        "- Abroad, no visa/relocation/remote -> is_suitable=false, keep skill score\n"
        "- Abroad + explicitly requires local residence -> score=0, is_suitable=false\n\n"
        f"JOBS ({n} in this batch):\n{jobs_text}\n\n"
        f'Return ONLY valid JSON with exactly {n} results in same order:\n'
        f'{{"results": [{{"score": 85, "is_suitable": true, "reason": "Turkish reason."}}, ...]}}\n'
        "No markdown."
    )



    try:
        raw = generate_content_with_fallback(prompt, json_mode=True)
        clean = raw.strip().lstrip("```json").lstrip("```").rstrip("`").strip()
        data = json.loads(clean)

        if isinstance(data, dict):
            results = data.get("results", [])
            if not results:
                for v in data.values():
                    if isinstance(v, list):
                        results = v
                        break
        elif isinstance(data, list):
            results = data
        else:
            results = []

        # Pad if model returned fewer than expected
        while len(results) < n:
            results.append({"score": 0, "is_suitable": False, "reason": "Degerlendirme eksik."})

        logger.info(f"[{company_name}] Batch {chunk_idx}: evaluated {n} jobs.")
        return results[:n]

    except Exception as e:
        logger.error(f"[{company_name}] Batch {chunk_idx} failed: {e}")
        return None


async def batch_evaluate_new_jobs(
    company_name: str, new_jobs: list, user_profile: dict
) -> list:
    """
    Evaluate all new jobs in chunks of max 10 to prevent LLM output truncation.
    Returns list of evaluations in same order as new_jobs.
    """
    if not new_jobs:
        return []

    BATCH_SIZE = 10
    all_results = []

    for i in range(0, len(new_jobs), BATCH_SIZE):
        chunk = new_jobs[i:i + BATCH_SIZE]
        chunk_idx = i // BATCH_SIZE + 1
        total_batches = (len(new_jobs) - 1) // BATCH_SIZE + 1
        logger.info(f"[{company_name}] Batch {chunk_idx}/{total_batches}: jobs {i+1}-{i+len(chunk)}")

        results = await _evaluate_single_batch(company_name, chunk, user_profile, chunk_idx)

        if results is None:
            logger.warning(f"[{company_name}] Batch {chunk_idx} failed — padding with zeros.")
            results = [{"score": 0, "is_suitable": False, "reason": "Batch hatasi."}
                       for _ in chunk]

        all_results.extend(results)

    logger.info(f"[{company_name}] Total evaluated: {len(all_results)}/{len(new_jobs)}")
    return all_results


# ─────────────────────────────────────────────────────────────────────────────
# Location enforcement (deterministic, code-level — not LLM-dependent)
# ─────────────────────────────────────────────────────────────────────────────

def _normalize(s: str) -> str:
    """Normalizes Turkish characters and removes combining marks/accents for robust search."""
    if not s:
        return ""
    # Map Turkish characters to lowercase ASCII equivalents
    s = s.replace('İ', 'i').replace('ı', 'i').replace('Ğ', 'g').replace('ğ', 'g') \
         .replace('Ü', 'u').replace('ü', 'u').replace('Ş', 's').replace('ş', 's') \
         .replace('Ö', 'o').replace('ö', 'o').replace('Ç', 'c').replace('ç', 'c')
    s = s.lower()
    import unicodedata
    # Strip any remaining combining diacritical marks (e.g. \u0307 combining dot)
    return "".join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def _location_check(location: str, description: str, preferred_cities: list) -> tuple:
    """
    Returns (location_ok: bool, hard_disqualify: bool, note: str)
    hard_disqualify: job explicitly requires foreign residence.
    """
    loc_norm = _normalize(location)
    desc_norm = _normalize(description)
    pref_norm = [_normalize(city) for city in preferred_cities]

    is_turkey = (any(city in loc_norm for city in pref_norm)
                 or "turkiye" in loc_norm or "turkey" in loc_norm)
    is_remote = any(kw in loc_norm for kw in ["remote", "fully remote", "uzaktan"])
    has_relocation = any(_normalize(kw) in desc_norm for kw in [
        "visa", "sponsorship", "relocation", "work permit",
        "vize", "uzaktan", "hibrit", "hybrid", "relokasyon", "visa support"
    ])

    residence_phrases = [
        "must be based in", "must reside in", "must live in",
        "candidates must be located in", "you must be located in",
        "only candidates based in", "ikamet etmeniz gerekmektedir",
        "ikamet kosulu", "must already be in"
    ]
    requires_foreign_residence = any(_normalize(phrase) in desc_norm for phrase in residence_phrases)
    is_foreign = not is_turkey and not is_remote

    if requires_foreign_residence and is_foreign:
        return False, True, "[Yurt disi ikamet zorunlu - basvurulamaz]"

    location_ok = is_turkey or is_remote or has_relocation or not is_foreign
    return location_ok, False, ""



# ─────────────────────────────────────────────────────────────────────────────
# Main company check
# ─────────────────────────────────────────────────────────────────────────────

async def check_company_careers(company: dict, user_profile: dict) -> list:
    """Full scout flow: fetch -> extract all -> filter new -> evaluate -> save."""
    company_name = company["name"]
    url = company["url"]

    # 1. Fetch page
    try:
        page_text = await fetch_page_text_with_playwright(url)
    except Exception as e:
        logger.error(f"[{company_name}] Playwright fetch failed: {e}")
        return []

    if not page_text or not page_text.strip():
        logger.warning(f"[{company_name}] Empty page text.")
        return []

    # 2. Hash check — skip if page unchanged
    new_hash = db.compute_hash(page_text)
    old_hash = db.get_page_hash(company_name)

    if old_hash == new_hash:
        logger.info(f"[{company_name}] No page changes. Skipping.")
        return []

    logger.info(f"[{company_name}] Page changed! Extracting jobs...")

    # 3. Extract all job listings (Step 1)
    all_jobs = await extract_job_listings(company_name, page_text, url)

    if all_jobs is None:
        logger.warning(f"[{company_name}] Extraction failed. Will retry next run.")
        return []  # Do NOT update hash

    # 4. Filter to only NEW (unprocessed) jobs
    new_jobs = []
    new_job_ids = []
    for job in all_jobs:
        title = job.get("title", "").strip()
        link = job.get("link", url)
        if not title:
            continue
        job_id = hashlib.sha256(f"{title}_{company_name}_{link}".encode()).hexdigest()
        if not db.is_job_processed(job_id) and job_id not in new_job_ids:
            new_jobs.append(job)
            new_job_ids.append(job_id)

    # Mark page as processed (even if no new jobs)
    db.update_page_hash(company_name, new_hash)

    if not new_jobs:
        logger.info(f"[{company_name}] No new jobs to process.")
        return []

    logger.info(f"[{company_name}] {len(new_jobs)} new jobs to evaluate...")

    # 5. Evaluate new jobs in batches (Step 2)
    evaluations = await batch_evaluate_new_jobs(company_name, new_jobs, user_profile)

    if not evaluations:
        # Save all as unscored so they're marked processed
        for job, job_id in zip(new_jobs, new_job_ids):
            db.add_job(job_id, company_name, job.get("title", ""), job.get("link", url),
                       job.get("location", ""), 0, False, "Degerlendirme barisiz.")
        return []

    # 6. Apply code-level enforcement and save
    location_prefs = user_profile.get("location_preferences", {})
    preferred_cities = [c.lower() for c in location_prefs.get(
        "preferred_cities_in_turkey", ["istanbul", "izmir", "ankara"])]

    new_jobs_found = []

    for job, job_id, ev in zip(new_jobs, new_job_ids, evaluations):
        title = job.get("title", "").strip()
        link = job.get("link", url)
        location = job.get("location", "")
        score = int(ev.get("score", 0))
        is_suitable = bool(ev.get("is_suitable", False))
        reason = ev.get("reason", "")

        # Code-level location check (always runs)
        location_ok, hard_disqualify, loc_note = _location_check(location, reason, preferred_cities)
        if hard_disqualify:
            is_suitable = False
            score = 0
            reason = (reason + " " + loc_note).strip()
        elif not location_ok:
            is_suitable = False
            reason = (reason + f" [Lokasyon uyumsuz: '{location}' icin uzaktan/vize/relocation belirtilmemistir.]").strip()

        # Code-level title keyword enforcement (catches small model false positives)
        title_norm = _normalize(title)
        is_non_tech = any(_normalize(kw) in title_norm for kw in NON_TECH_KEYWORDS)
        is_partial_tech = any(_normalize(kw) in title_norm for kw in PARTIAL_TECH_KEYWORDS)

        if is_non_tech and score > 40:
            score = 40
            reason = (reason + " [Baslik: teknik olmayan pozisyon]").strip()
        elif is_partial_tech and score > 65:
            score = 65
            reason = (reason + " [Baslik: kismi teknik pozisyon]").strip()

        # Code-level non-junior experience checks (penalizes Senior/Lead/Architect/Manager roles)
        import re
        words = set(re.findall(r"\w+", title_norm))
        non_junior_words = {
            "senior", "sr", "lead", "principal", "staff", "director", "vp", 
            "head", "manager", "architect", "kidemli", "lider", "mudur", "yonetici"
        }
        if words.intersection(non_junior_words) and score > 60:
            score = 60
            reason = (reason + " [Baslik: tecrubeli/senior/lead rolu]").strip()

        # Code-level years of experience check (penalizes roles requiring 4+ or 5+ years of experience)
        experience_str = job.get("experience", "")
        if experience_str:
            exp_norm = _normalize(experience_str)
            nums = [int(n) for n in re.findall(r"\d+", exp_norm)]
            is_high_exp = False
            for n in nums:
                if n >= 4:
                    if any(kw in exp_norm for kw in ["year", "yil", "exp", "deneyim", "tecrube"]):
                        is_high_exp = True
                        break
            if is_high_exp and score > 60:
                score = 60
                reason = (reason + f" [Deneyim gereksinimi: {experience_str} (Junior adaya uygun degil)]").strip()



        # Determine suitability deterministically: score >= 70 AND location must be OK
        is_suitable = (score >= 70) and location_ok and not hard_disqualify


        db.add_job(job_id, company_name, title, link, location, score, is_suitable, reason)

        new_jobs_found.append({
            "company": company_name, "title": title, "link": link,
            "location": location, "score": score,
            "is_suitable": is_suitable, "reason": reason
        })

        # Telegram notification for suitable jobs
        if is_suitable:
            msg = (
                f"<b>\U0001f514 Yeni Is Firsati!</b>\n\n"
                f"<b>Sirket:</b> {company_name}\n"
                f"<b>Pozisyon:</b> {title}\n"
                f"<b>Konum:</b> {location}\n"
                f"<b>Skor:</b> %{score}\n"
                f"<b>Link:</b> <a href=\"{link}\">{title}</a>\n\n"
                f"<i>{reason}</i>"
            )
            send_telegram_notification(msg)

    return new_jobs_found


# ─────────────────────────────────────────────────────────────────────────────
# Main cycle
# ─────────────────────────────────────────────────────────────────────────────

async def run_scout_cycle() -> dict:
    """Runs a full check cycle for all companies in companies.json."""
    logger.info("Starting Scout Cycle...")

    if not COMPANIES_PATH.exists():
        return {"success": False, "error": "companies.json not found"}

    with open(COMPANIES_PATH, "r", encoding="utf-8") as f:
        companies = json.load(f)

    profile_path = Path(config.USER_PROFILE_PATH)
    if not profile_path.exists():
        return {"success": False, "error": "user_profile.json not found"}

    with open(profile_path, "r", encoding="utf-8") as f:
        user_profile = json.load(f)

    results = []
    for company in companies:
        try:
            found = await check_company_careers(company, user_profile)
            results.append({
                "company": company["name"],
                "new_jobs_count": len(found),
                "new_jobs": found
            })
        except Exception as e:
            logger.error(f"Error checking {company['name']}: {e}")
            results.append({"company": company["name"], "error": str(e)})

    return {"success": True, "results": results}
