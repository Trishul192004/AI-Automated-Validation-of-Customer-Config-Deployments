"""Parse bounded JSON/YAML and validate the application configuration profile."""

import copy
import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

MAX_BYTES = 256 * 1024
MAX_DEPTH = 24


class ConfigError(ValueError):
    """A safe, user-facing input error."""


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if not isinstance(key, str) or key in result:
            raise ConfigError("Object keys must be unique strings.")
        result[key] = value
    return result


class ConfigLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent) or len(self.states) > MAX_DEPTH:
            raise ConfigError("YAML aliases and deeply nested values are unsupported.")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        return unique_object(self.construct_pairs(node, deep=deep))


def check_tree(value, depth=0):
    if depth > MAX_DEPTH:
        raise ConfigError("Configuration nesting exceeds the supported limit.")
    if isinstance(value, dict):
        for item in value.values():
            check_tree(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            check_tree(item, depth + 1)
    elif type(value) not in (str, bool, int, float, type(None)):
        raise ConfigError("Use JSON-compatible configuration values.")
    elif isinstance(value, float) and not math.isfinite(value):
        raise ConfigError("Numeric values must be finite.")


def parse_config(filename, content):
    suffix = Path(filename).suffix.lower()
    if suffix not in {".json", ".yaml", ".yml"}:
        raise ConfigError("Choose a JSON, YAML or YML file.")
    if len(content) > MAX_BYTES:
        raise ConfigError("The file exceeds 256 KiB.")
    if not content.strip():
        raise ConfigError("The file is empty.")
    try:
        source = content.decode("utf-8-sig")
        config = (json.loads(source, object_pairs_hook=unique_object)
                  if suffix == ".json" else yaml.load(source, Loader=ConfigLoader))
    except ConfigError:
        raise
    except (ValueError, TypeError, yaml.YAMLError, RecursionError, OverflowError):
        raise ConfigError(f"The {suffix[1:].upper()} file could not be parsed.") from None
    if not isinstance(config, dict):
        raise ConfigError("The configuration must be an object at the top level.")
    check_tree(config)
    return config


PORT = {"type": "integer", "minimum": 1, "maximum": 65535}
NONEMPTY = {"type": "string", "pattern": r"\S"}


def section(fields, required=None):
    return {"type": "object", "properties": fields,
            "required": list(fields) if required is None else required}


SCHEMA = section({
    "environment": {"type": "string", "enum": ["development", "staging", "production"]},
    "server": section({
        "port": PORT, "debug": {"type": "boolean"}, "tls": {"type": "boolean"},
        "timeout_seconds": {"type": "integer", "minimum": 1, "maximum": 300},
    }),
    "database": section({
        "host": NONEMPTY, "port": PORT, "name": NONEMPTY,
        "username": NONEMPTY, "password": NONEMPTY, "tls": {"type": "boolean"},
    }),
    "logging": section({
        "level": {"type": "string", "enum": ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]},
    }),
    "resources": section({
        "replicas": {"type": "integer", "minimum": 1, "maximum": 50},
        "memory_mb": {"type": "integer", "minimum": 64},
    }),
}, ["environment", "server", "database", "logging"])

VALIDATOR = Draft202012Validator(SCHEMA)
DEDUCTIONS = {"Critical": 25, "Error": 15, "Warning": 5, "Information": 0}
SECRET_FIELD = re.compile(r"password|passwd|secret|token|api[_-]?key|private[_-]?key|credential|authorization", re.I)
ENV_REFERENCE = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}\Z")
WEAK_PASSWORDS = {"password", "password123", "admin", "changeme", "123456", "root"}
RULES = {
    "REQUIRED": ("Error", "Required field missing", "A required setting is absent.", "Supply the setting for this application."),
    "TYPE": ("Error", "Wrong data type", "The setting has a different data type than expected.", "Use the type specified by the schema."),
    "EMPTY": ("Error", "Blank setting", "A required string contains no non-whitespace characters.", "Enter the appropriate value."),
    "ENVIRONMENT": ("Error", "Unknown environment", "The selected environment is unsupported.", "Use development, staging or production."),
    "SERVER_PORT": ("Error", "Invalid server port", "The server port is out of range.", "Use an integer from 1 to 65535."),
    "DB_PORT": ("Error", "Invalid database port", "The database port is out of range.", "Use an integer from 1 to 65535."),
    "TIMEOUT": ("Error", "Invalid timeout", "The server timeout is out of range.", "Set the timeout to 1–300 seconds."),
    "MEMORY": ("Error", "Invalid memory limit", "The memory allowance is below the profile minimum.", "Set memory_mb to at least 64."),
    "REPLICAS": ("Error", "Invalid replica count", "The replica count is out of range.", "Set replicas to 1–50."),
    "LOG_LEVEL": ("Error", "Unknown logging level", "The logger does not support the configured level.", "Choose DEBUG, INFO, WARNING, ERROR or CRITICAL."),
    "PROD_DEBUG": ("Critical", "Production debug enabled", "Debug output can reveal internal application details.", "Disable debug mode in production."),
    "SERVER_TLS": ("Critical", "Production server TLS disabled", "Client traffic can travel without encryption.", "Enable TLS for the production server."),
    "DB_TLS": ("Critical", "Production database TLS disabled", "Database traffic can travel without encryption.", "Enable TLS for the production database."),
    "HARDCODED": ("Error", "Possible inline secret", "A credential-like field contains a literal value.", "Use an environment variable reference such as ${APP_SECRET}."),
    "WEAK": ("Warning", "Weak password indicator", "An inline password resembles a common default or is short.", "Rotate the password and reference it through the environment."),
    "VERBOSE_LOG": ("Warning", "Verbose production logging", "Debug logging can expose operational details.", "Set production logging to INFO or a less verbose level."),
    "NO_RESOURCES": ("Information", "Resource limits omitted", "The optional resources section is absent.", "Document the default memory and replica settings if appropriate."),
    "INPUT": ("Error", "Configuration could not be read", "The uploaded file is invalid.", "Check the file format and try again."),
}
RANGES = {
    ("server", "port"): "SERVER_PORT", ("database", "port"): "DB_PORT",
    ("server", "timeout_seconds"): "TIMEOUT", ("resources", "memory_mb"): "MEMORY",
    ("resources", "replicas"): "REPLICAS",
}


@dataclass(frozen=True)
class Issue:
    rule_id: str
    path: str
    severity: str
    title: str
    explanation: str
    correction: str
    status: str


def issue(rule_id, path="$", detail=None):
    severity, title, explanation, correction = RULES[rule_id]
    status = {"Critical": "FAIL", "Error": "FAIL", "Warning": "WARNING", "Information": "INFO"}[severity]
    return Issue(rule_id, path, severity, title, detail or explanation, correction, status)


def format_path(path):
    return "$" + "".join(f".{part}" for part in path)


def check_credentials(value, issues, path=()):
    if isinstance(value, dict):
        for key, item in value.items():
            properties = SCHEMA
            for segment in path:
                properties = properties.get("properties", {}).get(segment, {})
            known = key in properties.get("properties", {})
            item_path = (*path, key if known else "<custom field>")
            if (SECRET_FIELD.search(key) and isinstance(item, str) and item.strip()
                    and not ENV_REFERENCE.fullmatch(item)):
                issues.append(issue("HARDCODED", format_path(item_path)))
                if "pass" in key.lower() and (len(item) < 12 or item.lower() in WEAK_PASSWORDS):
                    issues.append(issue("WEAK", format_path(item_path)))
            check_credentials(item, issues, item_path)
    elif isinstance(value, list):
        for item in value:
            check_credentials(item, issues, (*path, "<item>"))


def validate(config):
    issues = []
    for error in VALIDATOR.iter_errors(config):
        path = tuple(error.absolute_path)
        if error.validator == "required":
            for key in error.validator_value:
                if key not in error.instance:
                    missing = issue("REQUIRED", format_path((*path, key)))
                    if missing not in issues:
                        issues.append(missing)
        else:
            rule_id = {
                "type": "TYPE", "pattern": "EMPTY",
                "enum": "ENVIRONMENT" if path == ("environment",) else "LOG_LEVEL",
            }.get(error.validator, RANGES.get(path))
            issues.append(issue(rule_id, format_path(path)))
    if config.get("environment") == "production":
        for section_name, field, wrong, rule_id in (
            ("server", "debug", True, "PROD_DEBUG"),
            ("server", "tls", False, "SERVER_TLS"),
            ("database", "tls", False, "DB_TLS"),
            ("logging", "level", "DEBUG", "VERBOSE_LOG"),
        ):
            values = config.get(section_name)
            if isinstance(values, dict):
                actual = values.get(field)
                if type(actual) is type(wrong) and actual == wrong:
                    issues.append(issue(rule_id, format_path((section_name, field))))
    check_credentials(config, issues)
    if "resources" not in config:
        issues.append(issue("NO_RESOURCES", "$.resources"))
    return sorted(issues, key=lambda item: (list(DEDUCTIONS).index(item.severity), item.path, item.rule_id))


def result_for(issues):
    counts = {level: 0 for level in DEDUCTIONS}
    for item in issues:
        counts[item.severity] += 1
    status = "PASS"
    if counts["Critical"] or counts["Error"]:
        status = "FAIL"
    elif counts["Warning"]:
        status = "PASS WITH WARNINGS"
    return {
        "status": status,
        "score": max(0, 100 - sum(DEDUCTIONS[level] * count for level, count in counts.items())),
        "issue_count": len(issues),
        "counts": counts,
        "issues": [asdict(item) for item in issues],
    }


def preview(config, draft=False):
    """Show known settings while masking arbitrary strings and credentials."""
    def project(value, schema, path=()):
        if path == ("database", "password"):
            if draft and value == "${DB_PASSWORD}":
                return "${DB_PASSWORD}"
            return "<redacted>"
        if isinstance(value, dict):
            return {key: project(value[key], subschema, (*path, key))
                    for key, subschema in schema.get("properties", {}).items() if key in value}
        if isinstance(value, list):
            return "<array>"
        if schema.get("type") == "string":
            return value if value in schema.get("enum", []) else "<redacted>"
        if isinstance(value, str):
            return "<redacted>"
        return value

    return project(config, SCHEMA)


def suggested_config(config):
    """Build a local draft and preserve values needed to revalidate it faithfully."""
    draft = copy.deepcopy(config)

    def replace_secrets(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if (SECRET_FIELD.search(key) and isinstance(item, str) and item.strip()
                        and not ENV_REFERENCE.fullmatch(item)):
                    value[key] = "${DB_PASSWORD}" if key == "password" else "${APP_SECRET}"
                else:
                    replace_secrets(item)
        elif isinstance(value, list):
            for item in value:
                replace_secrets(item)

    replace_secrets(draft)
    if draft.get("environment") == "production":
        for name, key, old, new in (
            ("server", "debug", True, False), ("server", "tls", False, True),
            ("database", "tls", False, True), ("logging", "level", "DEBUG", "INFO"),
        ):
            group = draft.get(name)
            if isinstance(group, dict) and type(group.get(key)) is type(old) and group[key] == old:
                group[key] = new
    return draft
