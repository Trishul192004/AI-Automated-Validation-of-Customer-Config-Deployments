"""Coordinate validation and prepare report metadata."""

from pathlib import PureWindowsPath

from deployguard.validation import ConfigError, issue, parse_config, result_for, validate


def scan(filename, content):
    basename = PureWindowsPath(filename).name
    label = "".join(character for character in basename if character.isprintable())[:100]
    try:
        config = parse_config(filename, content)
    except ConfigError as error:
        config = None
        result = result_for([issue("INPUT", detail=str(error))])
    else:
        result = result_for(validate(config))
    return dict(result, filename=label, profile="Application configuration"), config
