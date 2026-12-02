#!/usr/bin/env python3

from pydantic import BaseModel, ConfigDict
import json
import re
from math import isfinite
from .models import FunctionDefinition
from llm_sdk import Small_LLM_Model
from typing import Any
from .errors import NoFunctionError
from .vocabulary import Vocabulary

NUMBER_CHAR: frozenset[str] = frozenset("0123456789.- ")
NUMBER_RE = re.compile("-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?")
PARTIAL_RE = re.compile(r"-?(?:0|[1-9]\d*)?(?:\.\d*)?(?:[eE][+-]?\d*)?")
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
    """
    Wrapper around the LLM that generates text under constraints.

    Attributes:
        model: The underlying LLM (tokenizer + logits access).
        vocabulary: Maps each token id to its text, so every candidate token
            can be checked against the constraint before being chosen.
    """
    model_config = ConfigDict(arbitrary_types_allowed=True)
    model: Small_LLM_Model
    vocabulary: Vocabulary

    @classmethod
    def from_model(cls, model: Small_LLM_Model) -> "ConstrainedDecoder":
        """
        Build a decoder from a model, loading the vocabulary file the model
        provides.
        """
        return cls(
                model=model,
                vocabulary=Vocabulary.from_file(model.get_path_to_vocab_file())
                )

    def constrained_decode(self, ids: list[int]) -> str:
        """Convert a list of token ids back into text."""
        return str(self.model.decode(ids))

    def constrained_encode(self, text: str) -> list[int]:
        """Convert text into a flat list of token ids."""
        ids: list[int] = self.model.encode(text)[0].tolist()
        return ids

    def gen_logit_ids(self, input_ids: list[int]) -> Any:
        """Run the model on the given tokens."""
        return self.model.get_logits_from_input_ids(input_ids)

    def constrained_loop(
            self,
            input_ids: list[int],
            kind: str,
            max_tokens: int = 64
    ) -> str:
        """
        Generate a number or a string token by token, greedily, accepting
        only tokens that respect the constraint of the given kind.

        At each step the logits are computed for `input_ids + generated`, and
        the highest-scoring valid token is chosen:
        """
        generated: list[int] = []
        tail: str = ""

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
        Generate a number that continues the given prompt text.

        The prompt is expected to end right after a JSON key, for example
        `... {"a":`. The result is validated: it must be parseable as a
        float and must not have leading zeros ("007").
        """
        input_ids = self.constrained_encode(content)
        raw = self.constrained_loop(input_ids, "number", max_tokens=64).strip()
        if not NUMBER_RE.fullmatch(raw):
            raise ValueError(f"Invalid Number: {raw!r}")
        try:
            float(raw)
        except ValueError:
            raise ValueError(f"Invalid number: {raw!r}")
        return raw

    def generated_string(self, content: str) -> str:
        """
        Generate the content of a JSON string that continues the given text.

        An opening double quote is appended to the prompt, and generation
        stops when the model chooses a token containing the closing quote.
        Also used for booleans, which are validated by the caller.
        """
        input_ids = self.constrained_encode(content + ' "')
        return self.constrained_loop(input_ids, "string", max_tokens=64)

    def generated_from_candidates(
            self,
            input_ids: list[int],
            candidates: list[str],
    ) -> str:
        """
        Make the model pick exactly one string from a closed list.

        Every candidate is tokenised. At each step, only the tokens that
        extend the current prefix towards at least one candidate are
        allowed, and the one with the highest logit is chosen. Generation
        ends as soon as the generated tokens equal a full candidate.        """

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
    Choose which function best matches the user request.

    A template is built with the name and description of every available
    function, plus a special `fn_no_function` option for requests that no
    function can fulfil. The template is tokenised and the model is forced
    to answer with exactly one of those names.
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
    Extract the arguments of a function from the user request.

    The prompt uses the ChatML format, where special tokens
    (`<|im_start|>`, `<|im_end|>`) mark the boundaries and roles of each
    message. The assistant answer is started by hand with `{`, and the JSON
    object is then built one parameter at a time: the key is written by the
    code and only the value is generated by the model, using the decoder
    method that matches the parameter type. Each generated value is appended
    to the prompt so the next parameters can take it into account.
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
                if not isfinite(num):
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
