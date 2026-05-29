
---

## Requirements

- Windows PC
- Microsoft Edge browser
- Python 3.10 or higher
- A Telegram account and bot

---

## Setup Instructions

### Step 1 — Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/naukri-job-scraper.git
cd naukri-job-scraper
```

### Step 2 — Install required libraries
```bash
pip install -r requirements.txt
```

### Step 3 — Download Edge WebDriver
1. Open Edge and go to `edge://settings/help`
2. Note your Edge version number (example: `124.0.2478.97`)
3. Download the matching driver from:
   https://developer.microsoft.com/en-us/microsoft-edge/tools/webdriver
4. Extract `msedgedriver.exe` and place it in `C:/Selenium drivers/`

### Step 4 — Create your Telegram Bot
1. Open Telegram and search for `@BotFather`
2. Send `/newbot` and follow the instructions
3. Copy the bot token BotFather gives you
4. Find your Chat ID using https://t.me/userinfobot

### Step 5 — Set up your credentials
1. Copy the example env file:
```bash
cp .env.example .env
```
2. Open `.env` and fill in your values:

### Step 6 — Run the scraper
```bash
python scraper.py
```

Edge will open automatically, scrape Naukri, and send
all results to your Telegram chat.

---
