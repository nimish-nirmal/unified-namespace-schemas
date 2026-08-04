# ═══════════════════════════════════════════════════════════════════
# Project         : Unified Namespace Schemas - UNS Telemetry Simulator
# Version         : v1.0
# Language        : Python
# Developer       : Nimish Nirmal
# ═══════════════════════════════════════════════════════════════════

"""JSON Schema validation engine for UNS message payloads.

Compiles and loads all Draft 2020-12 JSON schemas from the schemas/ directory
during startup. Provides validate_payload() that catches validation errors
gracefully without interrupting the execution loop.
"""

# <===> System Libraries <===> #
from __future__ import annotations
import os
import json
import logging
from typing import Any, Dict, Optional

# <===> Application Libraries <===> #
from jsonschema import Draft202012Validator, ValidationError, validators

logger = logging.getLogger(__name__)

SCHEMAS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "schemas")

# Schemas available for validation
AVAILABLE_SCHEMAS = {
    "asset": "asset.json",
    "state": "state.json",
    "edge": "edge.json",
    "alert": "alert.json",
    "legacy": "legacy.json",
}


def _load_schema(schema_name: str) -> Optional[Dict[str, Any]]:
    """Load a single JSON schema file from the schemas directory."""
    filename = AVAILABLE_SCHEMAS.get(schema_name)
    if not filename:
        logger.error("Unknown schema: %s", schema_name)
        return None

    path = os.path.join(SCHEMAS_DIR, filename)
    if not os.path.exists(path):
        logger.error("Schema file not found: %s", path)
        return None

    with open(path, "r") as fh:
        return json.load(fh)


def _create_validator(schema: Dict[str, Any]) -> Draft202012Validator:
    """Create a Draft 2020-12 validator from the schema dict."""
    return Draft202012Validator(schema)


class SchemaValidator:
    """Thread-safe schema validator that pre-loads all schemas at startup.

    Usage:
        validator = SchemaValidator()
        errors = validator.validate_payload("edge", payload_dict)
        if errors:
            logger.warning("Validation failed: %s", errors)
    """

    def __init__(self, schemas_dir: Optional[str] = None):
        """Initialize validator and pre-load all JSON schemas.

        Args:
            schemas_dir: Optional custom path to schemas directory.
                         If None, uses the default ../schemas/ relative to this file.
        """
        self._schemas_dir = schemas_dir or SCHEMAS_DIR
        self._validators: Dict[str, Draft202012Validator] = {}

        self._load_all_schemas()

    def _load_all_schemas(self) -> None:
        """Pre-compile all known schemas into validators."""
        for name in AVAILABLE_SCHEMAS:
            schema = _load_schema(name)
            if schema is not None:
                try:
                    self._validators[name] = _create_validator(schema)
                    logger.info("Loaded schema: %s", name)
                except Exception as exc:
                    logger.error("Failed to compile schema '%s': %s", name, exc)

        logger.info(
            "SchemaValidator initialized with %d/%d schemas",
            len(self._validators), len(AVAILABLE_SCHEMAS),
        )

    def validate_payload(self, schema_name: str, payload: Dict[str, Any]) -> list:
        """Validate a payload against the named schema.

        Args:
            schema_name: One of 'asset', 'state', 'edge', 'alert'.
            payload: The dictionary payload to validate.

        Returns:
            A list of error message strings. Empty list means valid.
        """
        validator = self._validators.get(schema_name)
        if validator is None:
            logger.warning("Schema '%s' not loaded, skipping validation", schema_name)
            return [f"Schema '{schema_name}' not loaded"]

        errors: list = []
        try:
            for validation_error in validator.iter_errors(payload):
                error_path = " -> ".join(str(p) for p in validation_error.absolute_path)
                msg = f"{error_path}: {validation_error.message}"
                errors.append(msg)
                logger.debug("Validation error for %s: %s", schema_name, msg)
        except Exception as exc:
            logger.error("Unexpected validation error for %s: %s", schema_name, exc)
            errors.append(f"Unexpected error: {exc}")

        if errors:
            logger.warning(
                "Payload validation failed for schema '%s': %d error(s)",
                schema_name, len(errors),
            )

        return errors

    def is_valid(self, schema_name: str, payload: Dict[str, Any]) -> bool:
        """Quick validity check. Returns True if payload is valid."""
        return len(self.validate_payload(schema_name, payload)) == 0

    def get_loaded_schemas(self) -> list:
        """Return list of successfully loaded schema names."""
        return list(self._validators.keys())