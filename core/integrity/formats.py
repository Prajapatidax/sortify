"""
Sortify - Centralized Format & Extension Registry
Provides structured format definitions, categories, and validator routing for 70+ file formats.
"""

from dataclasses import dataclass
from typing import Dict, Optional, Set


@dataclass
class FormatInfo:
    extension: str
    display_name: str
    category: str
    default_level: str = "BASIC"
    validator_key: str = "generic"


FORMAT_REGISTRY: Dict[str, FormatInfo] = {
    # ----------------------------------------------------
    # Archives & Compressed Containers
    # ----------------------------------------------------
    ".zip": FormatInfo(".zip", "ZIP Archive", "Archive", "STRUCTURAL", "archive"),
    ".jar": FormatInfo(".jar", "Java Archive (ZIP)", "Archive", "STRUCTURAL", "archive"),
    ".epub": FormatInfo(".epub", "EPUB E-Book (ZIP)", "Archive", "STRUCTURAL", "archive"),
    ".tar": FormatInfo(".tar", "TAR Archive", "Archive", "STRUCTURAL", "archive"),
    ".gz": FormatInfo(".gz", "GZIP Compressed Archive", "Archive", "STRUCTURAL", "archive"),
    ".tgz": FormatInfo(".tgz", "GZIP TAR Archive", "Archive", "STRUCTURAL", "archive"),
    ".bz2": FormatInfo(".bz2", "BZIP2 Compressed Archive", "Archive", "STRUCTURAL", "archive"),
    ".xz": FormatInfo(".xz", "XZ Compressed Archive", "Archive", "STRUCTURAL", "archive"),
    ".7z": FormatInfo(".7z", "7-Zip Archive", "Archive", "BASIC", "archive"),
    ".rar": FormatInfo(".rar", "RAR Archive", "Archive", "BASIC", "archive"),

    # ----------------------------------------------------
    # WebAssembly
    # ----------------------------------------------------
    ".wasm": FormatInfo(".wasm", "WebAssembly Binary", "Binary / WebAssembly", "STRUCTURAL", "wasm"),

    # ----------------------------------------------------
    # Vector Graphics & Images
    # ----------------------------------------------------
    ".svg": FormatInfo(".svg", "SVG Vector Graphics", "Images / Vector", "STRUCTURAL", "svg"),
    ".png": FormatInfo(".png", "PNG Image", "Images", "DEEP", "image"),
    ".jpg": FormatInfo(".jpg", "JPEG Image", "Images", "DEEP", "image"),
    ".jpeg": FormatInfo(".jpeg", "JPEG Image", "Images", "DEEP", "image"),
    ".gif": FormatInfo(".gif", "GIF Image", "Images", "DEEP", "image"),
    ".webp": FormatInfo(".webp", "WEBP Image", "Images", "DEEP", "image"),
    ".bmp": FormatInfo(".bmp", "BMP Image", "Images", "DEEP", "image"),
    ".tif": FormatInfo(".tif", "TIFF Image", "Images", "DEEP", "image"),
    ".tiff": FormatInfo(".tiff", "TIFF Image", "Images", "DEEP", "image"),
    ".ico": FormatInfo(".ico", "Icon Image", "Images", "DEEP", "image"),

    # ----------------------------------------------------
    # Databases & Storage
    # ----------------------------------------------------
    ".db": FormatInfo(".db", "SQLite Database", "Database", "STRUCTURAL", "sqlite"),
    ".sqlite": FormatInfo(".sqlite", "SQLite Database", "Database", "STRUCTURAL", "sqlite"),
    ".sqlite3": FormatInfo(".sqlite3", "SQLite Database", "Database", "STRUCTURAL", "sqlite"),
    ".ldb": FormatInfo(".ldb", "LDB Database Binary", "Database", "BASIC", "binary"),

    # ----------------------------------------------------
    # Python Data
    # ----------------------------------------------------
    ".pkl": FormatInfo(".pkl", "Python Pickle Data", "Python Data", "BASIC", "pickle"),
    ".pickle": FormatInfo(".pickle", "Python Pickle Data", "Python Data", "BASIC", "pickle"),

    # ----------------------------------------------------
    # Executables & Binaries
    # ----------------------------------------------------
    ".exe": FormatInfo(".exe", "Windows PE Executable", "Executable", "STRUCTURAL", "pe"),
    ".dll": FormatInfo(".dll", "Windows Dynamic Link Library", "Executable", "STRUCTURAL", "pe"),
    ".sys": FormatInfo(".sys", "Windows System Driver", "Executable", "STRUCTURAL", "pe"),
    ".msi": FormatInfo(".msi", "Windows Installer Package", "Executable", "BASIC", "pe"),

    # ----------------------------------------------------
    # Disk Images
    # ----------------------------------------------------
    ".iso": FormatInfo(".iso", "ISO 9660 Disk Image", "Disk Image", "STRUCTURAL", "iso"),

    # ----------------------------------------------------
    # Programming Languages & Stylesheets
    # ----------------------------------------------------
    ".ts": FormatInfo(".ts", "TypeScript Source Code", "Programming", "BASIC", "code"),
    ".tsx": FormatInfo(".tsx", "TypeScript JSX Component", "Programming", "BASIC", "code"),
    ".jsx": FormatInfo(".jsx", "JavaScript JSX Component", "Programming", "BASIC", "code"),
    ".py": FormatInfo(".py", "Python Source Code", "Programming", "BASIC", "code"),
    ".js": FormatInfo(".js", "JavaScript Source Code", "Programming", "BASIC", "code"),
    ".mjs": FormatInfo(".mjs", "ES Module JavaScript", "Programming", "BASIC", "code"),
    ".cjs": FormatInfo(".cjs", "CommonJS JavaScript", "Programming", "BASIC", "code"),
    ".java": FormatInfo(".java", "Java Source Code", "Programming", "BASIC", "code"),
    ".c": FormatInfo(".c", "C Source Code", "Programming", "BASIC", "code"),
    ".h": FormatInfo(".h", "C/C++ Header File", "Programming", "BASIC", "code"),
    ".cpp": FormatInfo(".cpp", "C++ Source Code", "Programming", "BASIC", "code"),
    ".hpp": FormatInfo(".hpp", "C++ Header File", "Programming", "BASIC", "code"),
    ".cs": FormatInfo(".cs", "C# Source Code", "Programming", "BASIC", "code"),
    ".go": FormatInfo(".go", "Go Source Code", "Programming", "BASIC", "code"),
    ".rs": FormatInfo(".rs", "Rust Source Code", "Programming", "BASIC", "code"),
    ".rb": FormatInfo(".rb", "Ruby Source Code", "Programming", "BASIC", "code"),
    ".php": FormatInfo(".php", "PHP Source Code", "Programming", "BASIC", "code"),
    ".swift": FormatInfo(".swift", "Swift Source Code", "Programming", "BASIC", "code"),
    ".kt": FormatInfo(".kt", "Kotlin Source Code", "Programming", "BASIC", "code"),
    ".kts": FormatInfo(".kts", "Kotlin Script", "Programming", "BASIC", "code"),
    ".dart": FormatInfo(".dart", "Dart Source Code", "Programming", "BASIC", "code"),
    ".vue": FormatInfo(".vue", "Vue Single File Component", "Programming", "BASIC", "code"),
    ".svelte": FormatInfo(".svelte", "Svelte Component", "Programming", "BASIC", "code"),
    ".html": FormatInfo(".html", "HTML Document", "Programming / Web", "BASIC", "code"),
    ".htm": FormatInfo(".htm", "HTML Document", "Programming / Web", "BASIC", "code"),
    ".css": FormatInfo(".css", "CSS Stylesheet", "Programming / Web", "BASIC", "code"),
    ".scss": FormatInfo(".scss", "SCSS Stylesheet", "Programming / Web", "BASIC", "code"),
    ".sass": FormatInfo(".sass", "Sass Stylesheet", "Programming / Web", "BASIC", "code"),
    ".less": FormatInfo(".less", "Less Stylesheet", "Programming / Web", "BASIC", "code"),
    ".sql": FormatInfo(".sql", "SQL Query Script", "Programming / Database", "BASIC", "code"),
    ".sh": FormatInfo(".sh", "Shell Script", "Programming", "BASIC", "code"),
    ".bat": FormatInfo(".bat", "Windows Batch Script", "Programming", "BASIC", "code"),
    ".ps1": FormatInfo(".ps1", "PowerShell Script", "Programming", "BASIC", "code"),
    ".md": FormatInfo(".md", "Markdown Document", "Text / Markup", "BASIC", "code"),
    ".rst": FormatInfo(".rst", "ReStructuredText Document", "Text / Markup", "BASIC", "code"),

    # ----------------------------------------------------
    # Structured Data & Logs
    # ----------------------------------------------------
    ".json": FormatInfo(".json", "JSON Dataset", "Data", "STRUCTURAL", "text"),
    ".xml": FormatInfo(".xml", "XML Dataset", "Data", "STRUCTURAL", "text"),
    ".yaml": FormatInfo(".yaml", "YAML Dataset", "Data", "STRUCTURAL", "text"),
    ".yml": FormatInfo(".yml", "YAML Dataset", "Data", "STRUCTURAL", "text"),
    ".toml": FormatInfo(".toml", "TOML Configuration", "Data", "BASIC", "code"),
    ".ini": FormatInfo(".ini", "INI Configuration", "Data", "BASIC", "code"),
    ".cfg": FormatInfo(".cfg", "Configuration File", "Data", "BASIC", "code"),
    ".conf": FormatInfo(".conf", "Configuration File", "Data", "BASIC", "code"),
    ".env": FormatInfo(".env", "Environment File", "Data", "BASIC", "code"),
    ".csv": FormatInfo(".csv", "CSV Spreadsheet Data", "Data", "BASIC", "code"),
    ".tsv": FormatInfo(".tsv", "TSV Spreadsheet Data", "Data", "BASIC", "code"),
    ".log": FormatInfo(".log", "Log File", "Text / Logs", "BASIC", "code"),
    ".txt": FormatInfo(".txt", "Plain Text Document", "Text", "BASIC", "code"),

    # ----------------------------------------------------
    # Office Documents
    # ----------------------------------------------------
    ".docx": FormatInfo(".docx", "Microsoft Word Document", "Documents", "STRUCTURAL", "office"),
    ".xlsx": FormatInfo(".xlsx", "Microsoft Excel Spreadsheet", "Documents", "STRUCTURAL", "office"),
    ".pptx": FormatInfo(".pptx", "Microsoft PowerPoint Presentation", "Documents", "STRUCTURAL", "office"),
    ".odt": FormatInfo(".odt", "OpenDocument Text", "Documents", "STRUCTURAL", "office"),
    ".ods": FormatInfo(".ods", "OpenDocument Spreadsheet", "Documents", "STRUCTURAL", "office"),
    ".pdf": FormatInfo(".pdf", "PDF Document", "Documents", "STRUCTURAL", "pdf"),

    # ----------------------------------------------------
    # 3D Assets
    # ----------------------------------------------------
    ".glb": FormatInfo(".glb", "GLB / Binary glTF 3D", "3D Assets", "STRUCTURAL", "glb"),
    ".gltf": FormatInfo(".gltf", "glTF JSON 3D", "3D Assets", "STRUCTURAL", "assets_3d"),
    ".obj": FormatInfo(".obj", "Wavefront OBJ 3D Mesh", "3D Assets", "STRUCTURAL", "assets_3d"),
    ".stl": FormatInfo(".stl", "Stereolithography STL 3D", "3D Assets", "STRUCTURAL", "assets_3d"),
    ".ply": FormatInfo(".ply", "Polygon File Format PLY", "3D Assets", "STRUCTURAL", "assets_3d"),
    ".fbx": FormatInfo(".fbx", "Autodesk FBX 3D Asset", "3D Assets", "BASIC", "assets_3d"),
    ".3ds": FormatInfo(".3ds", "3D Studio Scene", "3D Assets", "BASIC", "assets_3d"),
    ".dae": FormatInfo(".dae", "COLLADA 3D Scene", "3D Assets", "BASIC", "assets_3d"),
    ".blend": FormatInfo(".blend", "Blender 3D Scene", "3D Assets", "BASIC", "assets_3d"),

    # ----------------------------------------------------
    # Generic Binary Files
    # ----------------------------------------------------
    ".bin": FormatInfo(".bin", "Binary Data File", "Binary", "BASIC", "binary"),
    ".dat": FormatInfo(".dat", "Generic Data File", "Binary", "BASIC", "binary"),
    ".raw": FormatInfo(".raw", "Raw Binary File", "Binary", "BASIC", "binary"),
}


def get_format_info(ext: str) -> Optional[FormatInfo]:
    """Retrieves FormatInfo for a given extension (case-insensitive)."""
    return FORMAT_REGISTRY.get(ext.lower())
