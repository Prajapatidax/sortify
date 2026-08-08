# Contributing to Sortify

Thank you for your interest in contributing to Sortify! This guide explains project setup, development guidelines, file category extensions, AI plugin development, and testing procedures.

---

## 🛠 Development Setup

### 1. Prerequisites
- Python 3.12+ installed
- Git installed

### 2. Clone & Install Dependencies
```bash
git clone https://github.com/your-username/Sortify.git
cd Sortify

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

## 📁 Adding Custom File Categories & Extensions

Sortify uses a centralized category mapping registry in [config.py](file:///d:/DAX/Sortify/config.py).

To add a new extension or category:
1. Open `config.py`.
2. Update `FILE_CATEGORIES`:
```python
FILE_CATEGORIES = {
    "YourCategory": {
        "SubCategory": [".ext1", ".ext2"],
    },
    ...
}
```
3. Save `config.py`. The reverse extension map (`EXTENSION_MAP`) will update automatically on startup.

---

## 🔌 Building Custom AI Plugins

Sortify includes an extensible plugin architecture ready for AI modules (OCR, Image Classification, Tagging, LLM file naming).

All plugins inherit from `BasePlugin` in [core/plugins.py](file:///d:/DAX/Sortify/core/plugins.py):

```python
from core.plugins import BasePlugin
from core.models import FileInfo

class SampleAIPlugin(BasePlugin):
    def __init__(self):
        super().__init__(
            name="SampleAI",
            version="1.0.0",
            description="Demonstration AI plugin"
        )

    def initialize(self) -> bool:
        # Load AI model weights or resources
        return True

    def process_file(self, file_info: FileInfo) -> FileInfo:
        # Inspect or enrich file_info with metadata/tags
        file_info.metadata["ai_tag"] = "SampleTag"
        return file_info

    def shutdown(self) -> None:
        pass
```

Register your plugin with `PluginManager().register_plugin(SampleAIPlugin())`.

---

## 🧪 Testing Procedures

Run the automated backend engine verification script to validate scanning, organizing, hashing, searching, and database operations:

```bash
python -c "import sys; sys.path.insert(0, '.'); from scratch.test_engine import run_tests; run_tests()"
```
