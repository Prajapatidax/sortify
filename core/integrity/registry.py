"""
Sortify - Integrity Validator Registry
Central singleton registry managing format-specific validator instances.
"""

from pathlib import Path
from typing import List, Optional

from core.integrity.base import BaseIntegrityValidator
from core.integrity.validators.generic import GenericValidator
from core.integrity.validators.wasm import WASMValidator
from core.integrity.validators.svg import SVGValidator
from core.integrity.validators.sqlite_val import SQLiteValidator
from core.integrity.validators.pickle_val import PickleValidator
from core.integrity.validators.pe_val import PEValidator
from core.integrity.validators.iso_val import ISOValidator
from core.integrity.validators.glb import GLBValidator
from core.integrity.validators.assets_3d import Assets3DValidator
from core.integrity.validators.image import ImageValidator
from core.integrity.validators.archive import ArchiveValidator
from core.integrity.validators.office import OfficeValidator
from core.integrity.validators.pdf import PDFValidator
from core.integrity.validators.text import TextValidator
from core.integrity.validators.code_text import CodeTextValidator
from core.integrity.validators.media import MediaValidator
from core.integrity.validators.generic_binary import GenericBinaryValidator


class ValidatorRegistry:
    """Singleton registry matching file paths to format-specific integrity validators."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ValidatorRegistry, cls).__new__(cls)
            cls._instance._init_validators()
        return cls._instance

    def _init_validators(self):
        self.validators: List[BaseIntegrityValidator] = [
            WASMValidator(),
            SVGValidator(),
            SQLiteValidator(),
            PickleValidator(),
            PEValidator(),
            ISOValidator(),
            GLBValidator(),
            Assets3DValidator(),
            ImageValidator(),
            ArchiveValidator(),
            OfficeValidator(),
            PDFValidator(),
            TextValidator(),
            CodeTextValidator(),
            MediaValidator(),
            GenericBinaryValidator()
        ]
        self.fallback_validator = GenericValidator()

    def register_validator(self, validator: BaseIntegrityValidator):
        """Allows registering custom external validators."""
        self.validators.insert(0, validator)

    def get_validator(self, file_path: str) -> BaseIntegrityValidator:
        """Returns the first validator that supports the given file path or GenericValidator fallback."""
        for v in self.validators:
            if v.supports(file_path):
                return v
        return self.fallback_validator
