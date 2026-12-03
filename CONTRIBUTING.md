# Contributing to Sortify v3.0.0

Thank you for your interest in contributing to Sortify! This guide explains development setup, Supabase Cloud configuration, Razorpay integration testing, building custom integrity validators, AI plugin development, and testing procedures.

---

## 🛠 Development Setup

### 1. Prerequisites
- Python 3.12+ installed
- Git installed

### 2. Clone & Install Dependencies
```bash
git clone https://github.com/Prajapatidax/sortify.git
cd sortify

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate    # Linux / macOS

# Install requirements
pip install -r requirements.txt
```

### 3. Configure Supabase & Razorpay (Optional)
```bash
cp .env.example web/.env
```
Configure your credentials in `web/.env`:
- `SUPABASE_URL` and `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`

Execute the PostgreSQL migration in [migrations/001_cloud_storage_schema.sql](migrations/001_cloud_storage_schema.sql) in your Supabase SQL editor.

### 4. Launch Application (Single Command)
```bash
python app.py
```
> Note: Sortify will automatically manage and launch the local cloud server on demand when you access Temporary Cloud Storage.

---

## 🔒 Security Best Practices for Contributors

1. **Zero Secret Leakage:** Never put `RAZORPAY_KEY_SECRET` or `SUPABASE_SERVICE_ROLE_KEY` into desktop UI code (`ui/`), frontend static assets (`web/public/`), or public Git commits.
2. **Use Masked Diagnostics:** Always use `mask_secret()` when logging credentials.
3. **Keep `.env` in `.gitignore`:** Ensure `.env` is never committed to GitHub.

---

## 🧪 Testing Procedures

Run the complete test suite:

```bash
# Security Audit, Process Manager & Web Cloud test suites
python tests/test_security_audit.py
python tests/test_cloud_server_manager.py
python tests/test_web_cloud.py
python tests/test_cloud_razorpay.py
python tests/test_cloud_conditional_auth.py
python tests/test_cloud_upload_recovery.py
python tests/test_cloud_zip.py
python tests/test_cloud_billing.py
python tests/test_cloud_models.py
python tests/test_cloud_cleanup.py

# Local Engine test suites
python tests/test_organizer.py
python tests/test_search.py
python tests/test_duplicates.py
python tests/test_access_checker.py
python tests/test_database.py
python tests/test_settings.py
python tests/test_utils.py

# Format & Integrity test suites
python tests/test_format_expansion.py
python tests/test_integrity_advanced.py
python tests/test_integrity.py
```

---

## 👨‍💻 Developer & Maintainer

### Dax Prajapati
🌐 **Website:** [https://prajapatidax.co.in](https://prajapatidax.co.in)  
💼 **LinkedIn:** [https://www.linkedin.com/in/dax-prajapati1707](https://www.linkedin.com/in/dax-prajapati1707)  
🐙 **GitHub:** [https://github.com/Prajapatidax](https://github.com/Prajapatidax)  
📦 **Repository:** [https://github.com/Prajapatidax/sortify](https://github.com/Prajapatidax/sortify)
