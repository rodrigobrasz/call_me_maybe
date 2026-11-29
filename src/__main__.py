#!/usr/bin/env python3

import argparse
import sys
from pathlib import Path
from llm_sdk import Small_LLM_Model
from src.models import FunctionResult
from .reader_writer import load_functions, load_prompts, save_results
from src.contrained_decoder\
    import ConstrainedDecoder, choose_function, choose_parameters


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Function calling with constrained decoding"
    )
    parser.add_argument(
        "--functions_definition",
        type=Path,
        default=Path("data/input/functions_definition.json"),
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/input/function_calling_tests.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/output/function_calls.json"),
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print the chosen function and parameters for each prompt",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    try:
        functions = load_functions(args.functions_definition)
        prompts = load_prompts(args.input)
    except Exception as e:
        sys.exit(f"Error: {e}")

    by_name = {function.name: function for function in functions}

    model = Small_LLM_Model()
    decoder = ConstrainedDecoder.from_model(model)

    results: list[FunctionResult] = []
    try:
        for n, prompt_input in enumerate(prompts, start=1):
            prompt = prompt_input.prompt
            if args.verbose:
                print(f"\n[{n}/{len(prompts)}] {prompt!r}", file=sys.stderr)
            try:
                name = choose_function(decoder, prompt, functions)
                if name not in by_name:
                    raise ValueError(f"função desconhecida {name!r}")
                parameters = choose_parameters(decoder, prompt, by_name[name])
            except (ValueError, KeyError) as e:
                print(f"A ignorar o prompt {prompt!r}: {e}", file=sys.stderr)
                continue

            if args.verbose:
                print(f"  [function] {name}\n  [params]   {parameters}",
                    file=sys.stderr)
            results.append(
                FunctionResult(prompt=prompt, name=name, parameters=parameters)
            )
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        save_results(results, args.output)


if __name__ == "__main__":
    main()
