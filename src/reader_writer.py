from pydantic import ValidationError
import json
from pathlib import Path
from typing import Any
from .models import PromptInput, FunctionDefinition, FunctionResult
import sys


class InputFileError(Exception):
    pass


def reject_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}

    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicated key. {key!r}")
        result[key] = value
    return result


def load_json(path: Path) -> Any:
    """
    Carrego o ficheiro passado como parametro e tento abri-lo
    verificando alguns erros.

    json.load: transorma o json em seu respectvio objeto python:
    """

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file, object_pairs_hook=reject_dup)
    except FileNotFoundError as e:
        raise InputFileError(f"File not found '{path}'") from e
    except json.JSONDecodeError as e:
        raise InputFileError(
            f"Invalid JsonFile {path}: {e.msg}"
            f"(line{e.lineno}, colomn {e.colno})"
        ) from e
    except OSError as e:
        raise InputFileError(f"Could not read {path}: {e}") from e


def load_functions(path: Path) -> list[FunctionDefinition]:
    """
    Esse metodo eu estou carregando as funcoes do arquivo json
    """

    # só falo o load do json para o python
    function_data = load_json(path)

    if not isinstance(function_data, list):
        raise InputFileError(
            f"Expected arepositories/call_me_maybe Json list in {path}"
        )

    functions: list[FunctionDefinition] = []

    for i, item in enumerate(function_data):
        try:
            functions.append(FunctionDefinition(**item))
        except ValidationError as e:
            problems = "; ".join(
                f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                for err in e.errors()
            )
            raise InputFileError(
                                f"INvalid function index {i} in path {path}"
                                f"error: {problems}"
                                ) from None

    return functions


def load_prompts(path: Path) -> list[PromptInput]:
    """
    Mesma coisa que o metodo anterior porem esse é para os prompts
    """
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
            problems = "; ".join(
                f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                for err in e.errors()
            )
            raise InputFileError(
                                f"Invalid prompt as index {i} in path {path}"
                                f"error: {problems}"
                                ) from None
    if len(prompts) == 0:
        raise ValueError("Prompts cant be empty")
    return prompts


def save_results(results: list[FunctionResult], path: Path) -> None:
    """
    ...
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
        print(f"Error cannot write {path}: {e}")
        sys.exit(1)
