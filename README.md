
Description
LLM:
-   LLMS (Large Language Model) sao modelos de linguagens treinados para prever o proximo token de uma sequencia. Os tokens sao a representacao numerica de palavras em formatos de numeros (ids) usado pela llm. cada llm tem a sua forma de gerar tokens.
-   A llm sempre vai tentar prever o proximo token da sequencia usando o token com maior logit (como se fosse uma pontuacao pra cada token de uma sequencia baseando-se no contexto do prompt). Como cada llm tem o seu vocabulario/maneiras de "tokenizar" uma string entao cada llm vai ter o seu proprio processo de fazer o logit de um token.
    Exemplo de como funciona o logit:

    prompt: "Quanto e 2 + 2?"

    | String   | Token | Logits|
    | ---------|-------|-------|
    | banana   |  17   |  1,2  |
    | 20190    |  20   |  2,2  |
    | goias    |  36   |  0,3  |
    | palmeiras|  93   |  1,1  |
    | 4        |  89   |  6,0  |

Isso nao e uma garantia e 100% garantido que o token escolhido pela llm vai estar certo. Por isso entraremos no proximo topico. Que e o ContrainedDecoding


ContrainedDecoding:
- Contrained Decoding e uma maneira de fazer uma filtragem de tokens para que uma llm escolha o token mais apropriado para um output.
- A llm utilizada nesse projeto e o Qwen 0.6B. Comparada com LLMs de emrpesas maiores essa e um pouco mais fraca com apenas 600 milhoes de parametros.
- Os parametros sao os valores numéricos internos — como pesos e vieses — que o modelo aprende durante o treino para transformar uma entrada num texto de saída. Na prática, funcionam como milhões, biliões ou até triliões de pequenos "ajustes" que definem como a rede neural reconhece padrões, relações e linguagem.



Instructions
- To run this project we use UV

- UV e um gerenciador de pacotes escrito em RUST, o que o torna de 10x-100x mais rapido que o pip dentre outros gerenciadores.

- Provides comprehensive project management, with a universal lockfile.

- Runs scripts, with support for inline dependency metadata.

- Installs and manages Python versions.

- Runs and installs tools published as Python packages.

- Includes a pip-compatible interface for a performance boost with a familiar CLI.

- Supports Cargo-style workspaces for scalable projects.

- Disk-space efficient, with a global cache for dependency deduplication.

- Installable without Rust or Python via curl or pip.

- Supports macOS, Linux, and Windows.

-> Como Usar:
    `uv sync` creates or updates your project's virtual environment so its installed packages match uv.lock and pyproject.toml

    `uv run` O comando uv run executa comandos ou scripts Python num ambiente virtual isolado e atualizado automaticamente, sem ter de ativar o .venv à mão.




Algorithm explanation


Design decisions


Performance analysis


Challenges faced


Testing strategy


Example usage
















-> Resources


chatml:
- https://www.ertas.ai/formats/chatml
key lambda:
- https://www.w3schools.com/python/ref_keyword_lambda.asp
- https://www.youtube.com/watch?v=HQNiSfb795A
[][][][][][][][][][][][][][]
More about pydantic:
- https://pydantic.dev/docs/validation/dev/concepts/fields/
- https://www.youtube.com/watch?v=FcWdzqCpj5c
[][][][][][][][][][][][][][]
UV:
- https://hub.asimov.academy/blog/uv-python/
[][][][][][][][][][][][][][]
Json:
- https://www.geeksforgeeks.org/python/json-dumps-in-python/
[][][][][][][][][][][][][][]
Constrained decoding
- 
llm
- 