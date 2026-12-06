# magic-scanner-reconhecimento

Arquivos que o app baixa para reconhecer cartas pela imagem (Pokémon, Magic e Yu-Gi-Oh!). O app baixa da release fixa [`modelo-2`](../../releases/tag/modelo-2) (um modelo novo sai em outra release):

- `pokemon.json`, `magic.json`, `yugioh.json`: versão e lista dos arquivos de cada jogo;
- `modelo-2.tflite` (e `.onnx`, usado pelo gerador): modelo dos três jogos (MobileNetV3-Large do torchvision, BSD-3, ajustado);
- `*-cartas-*.json`: id, número, total ou coleção e idiomas de cada carta;
- `*-vetores-*.bin`: um vetor de 256 bytes por carta e idioma.

A tarefa em `.github/workflows/gerar.yml` roda toda segunda (`gerar.py`) e atualiza a release quando há carta nova.

Dados das cartas: [TCGdex](https://tcgdex.dev), [Scryfall](https://scryfall.com) e [YGOPRODeck](https://ygoprodeck.com). As cartas, artes e marcas pertencem aos respectivos donos; aqui não há imagens.

Modelo e vetores: todos os direitos reservados. Projeto não oficial.
