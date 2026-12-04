# magic-scanner-reconhecimento

Arquivos que o app baixa para reconhecer cartas pela imagem (hoje, só Pokémon). Ficam nas [releases](../../releases/latest):

- `pokemon.json`: versão e lista dos arquivos;
- `pokemon-modelo-1.tflite`: modelo (MobileNetV3-Large do torchvision, BSD-3, ajustado);
- `pokemon-cartas-*.json`: id, número, total da coleção e idiomas de cada carta;
- `pokemon-vetores-*.bin`: um vetor de 256 bytes por carta e idioma.

Dados das cartas: [TCGdex](https://tcgdex.dev). Pokémon e as artes das cartas pertencem aos respectivos donos; aqui não há imagens.

Modelo e vetores: todos os direitos reservados. Projeto não oficial.
