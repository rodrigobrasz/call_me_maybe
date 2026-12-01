#!/usr/bin/env python3

from pydantic import BaseModel, ConfigDict
import json
from math import isfinite
from .models import FunctionDefinition
from llm_sdk import Small_LLM_Model
from typing import Any
from .errors import NoFunctionError
from .vocabulary import Vocabulary

NUMBER_CHAR: frozenset[str] = frozenset("0123456789.- ")
REGEX_HINT = (
    "For a regex parameter, output a pattern that matches the CATEGORY "
    "described, not the literal text in the request.\n"
    "Common patterns: digits -> \\d+, whitespace -> \\s+, "
    "vowels -> [aeiouAEIOU], a whole word -> \\bword\\b.\n"
    "For a replacement parameter, output the actual character, never its "
    "name: asterisk -> *, hash -> #, dash -> -, underscore -> _.\n"
    "Examples:\n"
    'Replace all digits with hash signs -> '
    '{"regex": "\\\\d", "replacement": "#"}\n'
    "Replace the word 'red' with 'blue' -> "
    '{"regex": "\\\\bred\\\\b", "replacement": "blue"}\n'
    "Replace all spaces with underscores -> "
    '{"regex": "\\\\s+", "replacement": "_"}\n'
)


class ConstrainedDecoder(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    model: Small_LLM_Model
    vocabulary: Vocabulary

    @classmethod
    def from_model(cls, model: Small_LLM_Model) -> "ConstrainedDecoder":
        return cls(
                model=model,
                vocabulary=Vocabulary.from_file(model.get_path_to_vocab_file())
                )

    def constrained_decode(self, ids: list[int]) -> str:
        return str(self.model.decode(ids))

    def constrained_encode(self, text: str) -> list[int]:
        ids: list[int] = self.model.encode(text)[0].tolist()
        return ids

    def gen_logit_ids(self, input_ids: list[int]) -> Any:
        return self.model.get_logits_from_input_ids(input_ids)

    def constrained_loop(
            self,
            input_ids: list[int],
            kind: str,
            max_tokens: int = 32,
    ) -> str:
        """
        ...
        """
        generated: list[int] = []
        tail: str = ""
        allow_stop = len(generated) > 0
        best, best_score = None, float("-inf")

        for _ in range(max_tokens):
            # logtis com base nos inputs + genereted
            logits = self.gen_logit_ids(input_ids + generated)
            if hasattr(logits, "tolist"):
                logits = logits.tolist()
            allow_stop = len(generated) > 0
            best, best_score = None, float("-inf")
            best_id_stop = False
            for token_id, score in enumerate(logits):
                txt = self.vocabulary.text_of(token_id)
                if not txt:
                    continue
                if kind == "number":
                    # caracter final para number
                    is_stop = txt.lstrip()[:1] in (",", "}")
                    # caracter valido
                    is_valid = all(c in NUMBER_CHAR for c in txt)
                else:
                    # caracter final para strings
                    is_stop = '"' in txt
                    is_valid = '"' not in txt and "\n" not in txt
                if is_stop and not allow_stop:
                    continue
                if (is_valid or is_stop) and score > best_score:
                    best, best_score = token_id, score
                    best_id_stop = is_stop
            if best is None:
                break
            if best_id_stop:
                txt = self.vocabulary.text_of(best) or ""
                tail = txt.split('"')[0] if '"' in txt else ""
                break
            generated.append(best)

        return self.constrained_decode(generated) + tail

    def generated_numbers(self, content: str) -> str:
        """
        ...
        """
        input_ids = self.constrained_encode(content)
        raw = self.constrained_loop(input_ids, "number", max_tokens=32).strip()
        num = raw.lstrip("-")
        if num.startswith("0") and len(num) > 1 and num[1] != ".":
            raise ValueError(f"Leanding numbers not allowed {raw!r}")
        try:
            float(raw)
        except ValueError:
            raise ValueError(f"Invalid number: {raw!r}")
        return raw

    def generated_string(self, content: str) -> str:
        """
        ...
        """
        input_ids = self.constrained_encode(content + ' "')
        return self.constrained_loop(input_ids, "string", max_tokens=32)

    def generated_from_candidates(
            self,
            input_ids: list[int],
            candidates: list[str],
    ) -> str:
        """
        ...
        """

        if not candidates:
            raise ValueError("No candidates avalible")
        candidate_ids = {
            candidate: self.constrained_encode(" " + candidate)
            for candidate in candidates
        }
        # busca a maior quantidade de tokens por funcao para usar na iteração
        max_tokens = max(len(ids) for ids in candidate_ids.values())
        generated_ids: list[int] = []
        for _ in range(max_tokens):
            valid_ids: set[int] = set()
            for tokens in candidate_ids.values():
                prefix_size = len(generated_ids)
                if tokens[:prefix_size] == generated_ids:
                    if prefix_size < len(tokens):
                        valid_ids.add(tokens[prefix_size])
            if not valid_ids:
                raise ValueError("No valid id found")
            logits = self.model.get_logits_from_input_ids(
                input_ids + generated_ids
            )
            best_id = max(valid_ids, key=lambda token_id: logits[token_id])
            generated_ids.append(best_id)
            if any(ids == generated_ids
                   for ids in candidate_ids.values()):
                break

        decoded = self.constrained_decode(generated_ids).strip()
        if decoded not in candidates:
            raise ValueError(f"Invalid generated candidated {decoded!r}")

        return decoded


def choose_function(
        decoder: ConstrainedDecoder,
        prompt: str,
        functions: list[FunctionDefinition],
) -> str:
    """
    func_names:
        Guarda o nome de todas as funcoes disponiveis.

    avaliable functions:
        Guarda o nome da função junto de sua descrição.
        Ex:
           ->fn_add_numers: Add two numbers together and return their sum.

    template:
        Vai ser usado como base para a LLM saber qual é o token mais provavel
        para cada prompt

    input_ids:
        Vai ter para cada prompt o seu template.

    Avaliable functions - fn_add_numbers: Add two numbers together and return
    their sum.
    - fn_greet: Generate a greeting message for a person by name.
    - fn_reverse_string: Reverse a string and return the reversed result.
    - fn_get_square_root: Calculate the square root of a number.
    - fn_substitute_string_with_regex: Replace all occurrences matching a
    regex pattern in a string.User
    request: What is the sum of 2 and 3?Function name:
    Choose the function that best matches de request.
    Return only the function name.
    Tudo isso sera tokenizado e enviado a LLM

    """

    # nome de todas funcoes
    func_names = [f.name for f in functions]
    no_function = "fn_no_function"

    if not func_names:
        raise ValueError("No function avalible")
    func_names.append(no_function)

    # nome da funcao e sua descricao
    func_name_description = "\n".join(
        f"- {function.name}: {function.description}"
        for function in functions
    )

    func_name_description += (
        f"\n- {no_function}: Use this ONLY when none of the functions "
        "above can fulfil the request."
    )

    function_template = (
        "Chooe the function that better fits to the prompt. \n"
        "Return only the function name. \n\n"
        "Do not Solve it. \n"
        f"Avaliable functions \n{func_name_description}\n\n"
        f"User request: {prompt}\n"
        "Function name:"
    )

    input_ids = decoder.constrained_encode(function_template)

    func = decoder.generated_from_candidates(
        input_ids=input_ids,
        candidates=func_names,
    )

    if func == no_function:
        raise NoFunctionError(f"No suitable function for prompt: {prompt!r}")
    return func


def choose_parameters(
        decoder: ConstrainedDecoder,
        prompt: str,
        function: FunctionDefinition
        ) -> dict[str, Any]:
    """
    a funcao choose parameters ira buscar os parametros dos prompts
    uso a mesma ideia de passar uma "hint" para LLM

    ChatML uses special tokens to delimit message
    boundaries and role identifiers
    """

    param_desc = "\n".join(
        f"- {name}: {info.type}"
        for name, info in function.parameters.items()
    )

    hint = REGEX_HINT if any("regex" in name.lower()
                             for name in function.parameters) else ""

    prefix = (
        "<|im_start|>system\n"
        "You extract function arguments from a user request and answer with a "
        "single JSON object. Each value must be copied exactly as it appears "
        "in the request. You only extract arguments; the function runs later, "
        "so never apply it to the value. "
        "Strings use double quotes; numbers and booleans do not.\n"
        f"{hint}<|im_end|>\n"
        "<|im_start|>user\n"
        f"Function: {function.name}\n"
        f"Parameters:\n{param_desc}\n\n"
        f"Request: {prompt}<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        "{"
    )

    results: dict[str, Any] = {}

    for i, (name, info) in enumerate(function.parameters.items()):
        key = ("" if i == 0 else ", ") + f'"{name}":'

        if info.type == "number":
            raw = decoder.generated_numbers(prefix + key)

            try:
                num = float(raw)
                if num is isfinite:
                    raise ValueError(f"invalid number: {num}")
            except ValueError:
                raise ValueError(f"Invalid number for {name!r}: {raw!r}")
            results[name] = float(raw)
            prefix += f"{key} {raw}"

        elif info.type == "integer":
            raw = decoder.generated_numbers(prefix + key)
            try:
                results[name] = int(raw)
            except ValueError:
                raise ValueError(f"Invalid integer for {name!r}: {raw!r}")
            prefix += f"{key} {raw}"

        elif info.type == "boolean":
            raw = decoder.generated_string(prefix + key).lower()

            if raw not in {"true", "false"}:
                raise ValueError(f"Invalid boolean for {name!r}: {raw!r}")

            results[name] = raw == "true"
            prefix += f'{key} "{raw}"'

        elif info.type == "string":
            raw = decoder.generated_string(prefix + key)
            try:
                results[name] = json.loads(f'"{raw}"')
            except json.JSONDecodeError:
                results[name] = raw
            prefix += f'{key} "{raw}"'
        else:
            raise ValueError(
                f"Unsupported type {info.type!r} for parameter {name!r}"
            )

    return results
