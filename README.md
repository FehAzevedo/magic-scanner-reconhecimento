# magic-scanner-reconhecimento

Arquivos que o app baixa para reconhecer cartas pela imagem (o app usa Pokémon; as galerias de Magic e Yu-Gi-Oh! são geradas, mas ainda não usadas). Ficam nas [releases](../../releases/latest):

- `pokemon.json`: versão e lista dos arquivos;
- `pokemon-modelo-1.tflite`: modelo (MobileNetV3-Large do torchvision, BSD-3, ajustado);
- `pokemon-cartas-*.json`: id, número, total da coleção e idiomas de cada carta;
- `pokemon-vetores-*.bin`: um vetor de 256 bytes por carta e idioma.

A tarefa em `.github/workflows/gerar.yml` roda todo dia (`gerar.py`) e publica uma release quando há carta nova.

Dados das cartas: [TCGdex](https://tcgdex.dev), [Scryfall](https://scryfall.com) e [YGOPRODeck](https://ygoprodeck.com). As cartas, artes e marcas pertencem aos respectivos donos; aqui não há imagens.

Modelo e vetores: todos os direitos reservados. Projeto não oficial.
