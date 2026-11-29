

LLM:
-   LLMS (Large Language Model) sao modelos de linguagens treinados para prever o proximo token de uma sequencia. Os tokens sao a representacao numerica de palavras em formatos de numeros (ids) usado pela llm. cada llm tem a sua m


Estrutura do Projeto
    src/
    ├── __main__.py       # argumentos CLI e fluxo principal
    ├── reader.py         # lê e valida os JSONs de entrada
    ├── models.py         # modelos Pydantic
    ├── vocabulary.py     # token_id → texto
    ├── decoder.py        # constrained decoding
    └── errors.py         # erros personalizados


---
coisas que tive que relembrar de como funcionam:

chatml:
- https://www.ertas.ai/formats/chatml
key lambda:
- https://www.w3schools.com/python/ref_keyword_lambda.asp
- https://www.youtube.com/watch?v=HQNiSfb795A


---
More about pydantic:
- https://pydantic.dev/docs/validation/dev/concepts/fields/
- https://www.youtube.com/watch?v=FcWdzqCpj5c


UV:
- https://hub.asimov.academy/blog/uv-python/


Json:
- https://www.geeksforgeeks.org/python/json-dumps-in-python/