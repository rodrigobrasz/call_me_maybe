from pydantic import ValidationError
import json
from pathlib import Path
from typing import Any
from .models import PromptInput, FunctionDefinition, FunctionResult
import sys


class InputFileError(Exception):
    pass


def reject_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """
    Build a dict from JSON key/value pairs, rejecting duplicated keys.

    Used as `object_pairs_hook` in `json.load`. By default the json module
    silently keeps the last value of a repeated key; this hook makes that
    an error instead.
    """
    result: dict[str, Any] = {}

    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicated key: {key!r}")
        result[key] = value
    return result


def format_validation_errors(e: ValidationError) -> str:
    """
    Flatten a pydantic ValidationError into a single readable line.

    Example: "parameters.a.type: Field required; name: Field required"
    """
    return "; ".join(
        f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
        for err in e.errors()
    )


def load_json(path: Path) -> Any:
    """
    Open the given file and parse it as JSON.

    `json.load` converts the JSON content into the matching Python objects
    (dict, list, str, int, float, bool, None). Duplicated keys are rejected
    through `reject_dup`.
    """

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file, object_pairs_hook=reject_dup)
    except FileNotFoundError as e:
        raise InputFileError(f"File not found: '{path}'") from e
    except json.JSONDecodeError as e:
        raise InputFileError(
            f"Invalid JSON file {path}: {e.msg} "
            f"(line {e.lineno}, column {e.colno})"
        ) from e
    except ValueError as e:
        raise InputFileError(f"Invalid JSON file {path}: {e}") from e
    except OSError as e:
        raise InputFileError(f"Could not read {path}: {e}") from e


def load_functions(path: Path) -> list[FunctionDefinition]:
    """
    Load the function definitions from a JSON file.

    The file must contain a JSON list, where each item describes one function
    (name, description, parameters, ...).
    """

    function_data = load_json(path)

    if not isinstance(function_data, list):
        raise InputFileError(
            f"Expected a JSON list in {path}"
        )

    functions: list[FunctionDefinition] = []

    for i, item in enumerate(function_data):
        try:
            functions.append(FunctionDefinition(**item))
        except ValidationError as e:
            raise InputFileError(
                f"Invalid function at index {i} in {path}: "
                f"{format_validation_errors(e)}"
            ) from None
        except TypeError:
            raise InputFileError(
                f"Invalid function at index {i} in {path}: "
                f"expected an object"
            ) from None
    return functions


def load_prompts(path: Path) -> list[PromptInput]:
    """
    Load the prompts from a JSON file.

    Same behavior as `load_functions`, but for the prompts file.    """
    prompt_data = load_json(path)

    if not isinstance(prompt_data, list):
        raise InputFileError(
                            f"Expected a Json file in {path}"
                            )

    prompts: list[PromptInput] = []
    for i, item in enumerate(prompt_data):
        try:
            prompts.append(PromptInput(**item))
        except ValidationError as e:
            raise InputFileError(
                f"Invalid prompt at index {i} in {path}: "
                f"{format_validation_errors(e)}"
            ) from None
        except TypeError:
            raise InputFileError(
                f"Invalid prompt at index {i} in {path}: "
                f"expected an object"
            ) from None
    if len(prompts) == 0:
        raise ValueError("Prompts cant be empty")
    return prompts


def save_results(results: list[FunctionResult], path: Path) -> None:
    """
    Save the results to a JSON file, creating parent folders if needed.
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(
                [r.model_dump() for r in results],
                f,
                indent=2,
            )
    except OSError as e:
        print(f"Error cannot write: {path}: {e}", file=sys.stderr)
        sys.exit(1)
