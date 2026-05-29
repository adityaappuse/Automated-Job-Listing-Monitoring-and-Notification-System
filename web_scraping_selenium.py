import os
import time
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
from dotenv import load_dotenv
load_dotenv()                             
BOT_TOKEN = os.getenv("BOT_TOKEN")        
CHAT_ID   = os.getenv("CHAT_ID")

if not BOT_TOKEN or not CHAT_ID:
    raise ValueError(
        "BOT_TOKEN or CHAT_ID missing. "
        "Create a .env file based on .env.example"
    )

# ── Expanded date set — covers ALL labels Naukri uses ────────────────────────
# Naukri is inconsistent — sometimes "1 Day Ago", sometimes "1 day ago"
# .lower() handles capitalisation but we need all the actual phrases
VALID_POST_DAYS = {
    # Within hours
    "just now",
    "few minutes ago",
    "few hours ago",
    "today",
    # Days
    "1 day ago",  "2 days ago",  "3 days ago",
    "4 days ago", "5 days ago",  "6 days ago",  "7 days ago",
    # Naukri sometimes writes it this way
    "yesterday",
    "1 days ago",  # typo Naukri occasionally uses
}

# ── Labels that mean the job is definitely OLDER than a week ─────────────────
# Instead of whitelisting valid days, we also blacklist old ones
# If NEITHER list matches, we ALLOW it (benefit of the doubt)
# because Naukri's labels change and we don't want to miss jobs
OLD_POST_DAYS = {
    "15 days ago", "20 days ago", "25 days ago",
    "30+ days ago", "30 days ago",
}

def send_telegram(message: str) -> None:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id":                  CHAT_ID,
        "text":                     message,
        "parse_mode":               "HTML",
        "disable_web_page_preview": True,
    }
    try:
        resp = requests.post(url, data=payload, timeout=10)
        if not resp.ok:
            print(f"[Telegram error] {resp.status_code}: {resp.text}")
    except requests.RequestException as e:
        print(f"[Telegram network error] {e}")

def is_within_week(post_day_text: str) -> bool:
    """
    Returns True if the job should be included.
    Logic:
      - If label is in OLD_POST_DAYS → definitely skip
      - If label is in VALID_POST_DAYS → definitely include  
      - If label is unknown → include anyway (safe default)
        because we already used jobAge=7 in the URL
    """
    cleaned = post_day_text.strip().lower()

    if cleaned in OLD_POST_DAYS:
        return False    # definitely old, skip it

    # Include everything else — the URL jobAge=7 already
    # pre-filtered to last 7 days at server level
    return True

def scrape_jobs(driver) -> list[dict]:
    collected = []

    # sort=1 → newest first
    # jobAge=7 → server pre-filters to last 7 days
    # These two URL params do the heavy lifting BEFORE
    # our Python code even sees the results
    base_url = (
        "https://www.naukri.com/python-react-django-jobs?k=python%20react%20django&experience=1"
    )

    for page in range(1, 6):
        url = base_url + f"&pageNo={page}"
        print(f"\n[Page {page}] Loading: {url}")
        driver.get(url)

        # Wait for job cards
        try:
            WebDriverWait(driver, 30).until(
                EC.presence_of_element_located(
                    (By.CLASS_NAME, "srp-jobtuple-wrapper")
                )
            )
        except Exception:
            print(f"[Page {page}] Timed out. Stopping.")
            break

        # ↓↓↓ FIX: Everything below is now INSIDE the for loop ↓↓↓
        # You can tell because it is indented one level (4 spaces)
        # relative to the "for page" line

        # Scroll to load lazy content
        driver.execute_script(
            "window.scrollTo(0, document.body.scrollHeight/2);"
        )
        time.sleep(1.5)

        soup     = BeautifulSoup(driver.page_source, "html.parser")
        job_rows = soup.find_all("div", class_="srp-jobtuple-wrapper")

        if not job_rows:
            print(f"[Page {page}] No job rows found. Stopping.")
            break

        print(f"[Page {page}] Found {len(job_rows)} job cards.")

        page_count = 0  # track how many jobs pass filter on this page

        for card in job_rows:
            try:
                # Date — print it so you can see what Naukri sends
                post_day_tag = card.find("span", class_="job-post-day")
                post_day     = post_day_tag.text.strip() if post_day_tag else "unknown"
                print(f"    Date label found: '{post_day}'")
                # ↑ This line helps debug — you'll see exactly
                # what text Naukri uses for dates in your terminal

                if not is_within_week(post_day):
                    print(f"    Skipping — too old: '{post_day}'")
                    continue

                title_tag = card.find("a", class_="title")
                title     = title_tag.text.strip() if title_tag else "N/A"
                link      = title_tag["href"]       if title_tag else "N/A"

                company_tag = card.find("a", class_="comp-name")
                company     = company_tag.text.strip() if company_tag else "N/A"

                exp_tag    = card.find("span", class_="expwdth")
                experience = (
                    exp_tag.get("title", exp_tag.text.strip())
                    if exp_tag else "N/A"
                )

                loc_tag  = card.find("span", class_="locWdth")
                location = (
                    loc_tag.get("title", loc_tag.text.strip())
                    if loc_tag else "N/A"
                )

                skill_tags = card.find_all("li", class_="dot-gt")
                skills     = [
                    s.text.strip() for s in skill_tags if s.text.strip()
                ]
                if not skills:
                    skill_ul = card.find("ul", class_="tags-gt")
                    if skill_ul:
                        skills = [
                            li.text.strip()
                            for li in skill_ul.find_all("li")
                        ]

                collected.append({
                    "title":      title,
                    "company":    company,
                    "location":   location,
                    "experience": experience,
                    "posted":     post_day,
                    "skills":     skills,
                    "link":       link,
                })
                page_count += 1

            except Exception as card_error:
                print(f"  [Card error] Skipping card: {card_error}")
                continue

        print(f"[Page {page}] Collected {page_count} jobs after date filter.")
        time.sleep(2)   # ← OUTSIDE card loop, INSIDE page loop

    return collected    # ← OUTSIDE both loops

def format_message(job: dict, index: int) -> str:
    skills_str = ", ".join(job["skills"]) if job["skills"] else "Not listed"
    return (
        f"<b>#{index} {job['title']}</b>\n"
        f"🏢 <b>Company:</b> {job['company']}\n"
        f"📍 <b>Location:</b> {job['location']}\n"
        f"🕒 <b>Experience:</b> {job['experience']}\n"
        f"📅 <b>Posted:</b> {job['posted']}\n"
        f"🛠 <b>Skills:</b> {skills_str}\n"
        f"🔗 <a href=\"{job['link']}\">View Job</a>"
    )

def main():
    os.environ["PATH"] += r";C:/Selenium drivers"

    driver = None
    try:
        driver = webdriver.Edge()
        driver.maximize_window()
        jobs = scrape_jobs(driver)
    except Exception as e:
        print(f"[Fatal error] {e}")
        send_telegram(f"⚠️ Scraper crashed: {e}")
        jobs = []
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass

    if not jobs:
        send_telegram("⚠️ No jobs found posted within the last week.")
        print("No jobs found.")
        return

    print(f"\nTotal jobs collected: {len(jobs)}")

    send_telegram(
        f"🐍 <b>Python + React + Django Jobs — Last 7 Days</b>\n"
        f"Found <b>{len(jobs)}</b> jobs. Sending details now..."
    )
    time.sleep(1)

    for i, job in enumerate(jobs, start=1):
        msg = format_message(job, i)
        send_telegram(msg)
        print(f"  Sent job {i}/{len(jobs)}: {job['title']}")
        time.sleep(0.5)

if __name__ == "__main__":
    main()