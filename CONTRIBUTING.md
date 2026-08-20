# Contributing to Sortify v2.0.5

Thank you for your interest in contributing to Sortify! This guide explains project setup, development guidelines, file access checkers, building custom integrity validators, AI plugin development, and testing procedures.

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

### 3. Launch Application
```bash
python app.py
```

---

## 🧪 Testing Procedures

Run the full backend test suite:

```bash
# Run organizer test suite
python tests/test_organizer.py

# Run search engine test suite
python tests/test_search.py

# Run duplicate finder test suite
python tests/test_duplicates.py

# Run access checker test suite
python tests/test_access_checker.py

# Run database manager test suite
python tests/test_database.py

# Run settings manager test suite
python tests/test_settings.py

# Run core utilities test suite
python tests/test_utils.py

# Run format expansion & integrity test suites
python tests/test_format_expansion.py
python tests/test_integrity_advanced.py
python tests/test_integrity.py
```
