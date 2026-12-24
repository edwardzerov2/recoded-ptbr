# Kingdom Hearts Re:coded — PT-BR

Um projeto de tradução de Kingdom Hearts Re:coded para português brasileiro, porque esse jogo também merece uma tradução.

A tradução usa como base o espanhol da versão europeia de Nintendo DS. Por enquanto, é necessário selecionar o idioma espanhol dentro do jogo para acessar a versão em português.

## Como anda o projeto?

- **11.479** entradas catalogadas.
- **8.879** entradas com tradução.
- **2.600** entradas originalmente vazias.
- **1.817** entradas de diálogo recuperadas na extração mais recente.

Todo o texto disponível já possui uma tradução inicial, mas isso não significa que o projeto esteja pronto.

A tradução dos textos foi feita com auxílio de IA, porque ninguém merece traduzir quase 20 mil entradas sozinho. A ideia agora é revisar manualmente os textos para deixar os diálogos mais naturais e fiéis ao jogo.

As oito falas recuperadas da cena do diário do Grilo Falante e suas repetições já passaram por essa revisão.

Ainda é possível encontrar frases estranhas, resquícios de espanhol, textos que não cabem nos balões e outras pequenas atrocidades linguísticas.

A boa notícia é que a tradução já funciona no melonDS. Agora começa a parte divertida: revisar tudo.

## O que falta?

- [x] Extração dos textos disponíveis.
- [x] Tradução inicial.
- [x] Aplicação da tradução na ROM.
- [x] Teste inicial.
- [ ] Revisão manual dos diálogos.
- [ ] Ajuste das quebras de linha e dos balões.
- [ ] Tradução dos elementos gráficos da interface.
- [ ] Teste da campanha completa.

## Estrutura do projeto

- [espanhol.json](espanhol.json) — texto original em espanhol, no campo `es`.
- [portugues.json](portugues.json) — tradução em português, no campo `pt_BR`.
- [patcher.py](patcher.py) — script responsável por aplicar a tradução.
- [manifest.json](manifest.json) — informações utilizadas pelo patcher.

## Como testar

Você vai precisar do Python 3 e de um dump original da edição europeia do jogo.

Na pasta do projeto, execute:

```sh
python3 patcher.py apply --rom "original.nds" --output "Re-coded PT-BR.nds"
```

Substitua `original.nds` pelo caminho do seu dump.

O patcher verifica o SHA-256 da ROM original e gera uma nova ROM com a tradução aplicada. O arquivo original permanece intacto, e o caminho de saída não pode conter um arquivo existente.

Para verificar o catálogo antes de gerar a ROM:

```sh
python3 patcher.py check --rom "original.nds"
```

## Como contribuir

Encontrou alguma frase estranha? Algum personagem falando espanhol do nada? Um texto tentando fugir do balão?

Procure pela fala ou pelo ID correspondente em `portugues.json` e edite o campo `pt_BR`.

Só tome cuidado para preservar:

- Códigos especiais como `<U+E0FF>`.
- Marcadores de botões.
- Variáveis como `%d`.
- Quebras de linha representadas por `\n`.

Esses códigos existem por um motivo. O jogo provavelmente não vai ficar muito feliz se você sair apagando tudo.

---

Projeto em desenvolvimento, sem previsão de conclusão. Um diálogo de cada vez.
