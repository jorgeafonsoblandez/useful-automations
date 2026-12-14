# 🛡️ Local-First Account & Subscription Auditor

Have you ever wondered how many random companies have your email address, or how many newsletters you are subscribed to? 

Instead of using services like *Unroll.me* (which read and sell your data to third parties), this open-source Python script runs **100% locally on your machine**. It connects to your inbox read-only, groups the companies sending you automated email, and writes an HTML report with each company's **real unsubscribe link** and an optional AI-suggested **delete your account** page.

## ✨ Features
- **Privacy first:** connects directly over IMAP in read-only mode and reads headers only (`BODY.PEEK`), so nothing is marked as read. Only company domains are ever sent to the AI, never your email content.
- **Real unsubscribe links:** taken from each email's `List-Unsubscribe` header (RFC 2369), not guessed by an AI. One-click links (RFC 8058) are tagged.
- **Smart grouping:** subdomains are merged into one company (`news.shop.co.nz` and `orders.shop.co.nz` become `shop.co.nz`), with email count and date of the last email.
- **Fast:** batched IMAP fetching reads 3,000 emails in a few round-trips.
- **AI delete links (optional):** Gemini suggests each company's account-deletion page using structured JSON output. Without a `GEMINI_API_KEY` the report still works, with unsubscribe links only.

## 🚀 How to Use

### 1. Get your secure credentials
* **App Password:** Do NOT use your standard email password. If you use Gmail, go to **Google Account -> Security -> 2-Step Verification -> App Passwords** and generate a 16-letter password.
* **Gemini API Key:** Get a free AI key from [Google AI Studio](https://aistudio.google.com/app/apikey).

### 2. Setup the environment
Rename the `.env.example` file to `.env` and paste your credentials into it:
```env
IMAP_SERVER=imap.gmail.com
EMAIL_ACCOUNT=your_email@gmail.com
APP_PASSWORD=your_16_digit_app_password
GEMINI_API_KEY=your_gemini_api_key_here
```

### 3. Run the Auditor
Open your terminal in this folder and run:
```bash
# Install the required libraries
pip install -r requirements.txt

# Run the scanner
python scanner.py
```

*(Note for Windows users: If `pip` or `python` are not recognized, use `py -m pip install -r requirements.txt` and `py scanner.py`).*

### 4. Clean up your footprint!
Once the script finishes, it writes `audit_report.html` in the same folder. Open it to unsubscribe and delete accounts. The delete links are AI suggestions, so check each page before you use it.
---

## ☁️ How to run in the Cloud (via GitHub)
If you prefer not to install Python locally, you can run the Auditor securely on GitHub servers:

1. Fork this repository and go to **Settings -> Secrets and variables -> Actions**.
2. Add these three secrets:
   - AUDITOR_EMAIL: Your Gmail address
   - AUDITOR_APP_PASSWORD: Your 16-character App Password
   - AUDITOR_GEMINI_KEY: Your Gemini API Key
3. Go to the **Actions** tab, click **Account Auditor (Manual)**, and click **Run workflow**.
4. When it finishes, click on the completed run and scroll to the bottom to download your `audit_report.html` artifact!
