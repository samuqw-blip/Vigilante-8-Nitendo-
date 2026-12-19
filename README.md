# vigilante8-nx

Port nativo e não oficial de **Vigilante 8: Arcade** (Xbox Live Arcade, 2008, Isopod Labs/Activision) para **PC (Windows)** e, depois, **Nintendo Switch**. Feito por recompilação estática: o código PowerPC do Xbox 360 é convertido em C++ com o [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) e compilado para a máquina de destino, sem emulador.

> **Status (19/12/2026):** a **versão de PC está jogável do começo ao fim**, em português do Brasil, com resolução até 4K, campo de visão ajustável, radar ajustável e texturas em alta definição nas 5 arenas. O **Switch ainda não roda** (vem depois, a partir da versão de PC).

## Este repositório NÃO contém o jogo

Nenhum arquivo do jogo, nem o C++ gerado a partir do executável, nem shaders gerados, nem pacotes de texturas ficam aqui. Para usar o port você precisa da **sua própria cópia** comprada de Vigilante 8: Arcade (Title ID `584108A8`, versão 1.0.0.3), tirada do seu Xbox 360. Cada pessoa gera os arquivos derivados a partir dela.

## O que o port muda em relação ao jogo original

Em uma frase: **o conteúdo e a jogabilidade são os do original**; o port acrescenta tradução, resolução, nitidez e opções de câmera e HUD por cima. Detalhes e arquivos em [docs/vigilante8-pc.md](docs/vigilante8-pc.md).

| | O que mudou |
|---|---|
| **Texto** | Tradução para português do Brasil (378 textos de menus, legendas e dicas). A fonte do jogo não tinha til: as letras ã, õ, Ã e Õ foram redesenhadas. |
| **Imagem** | 4K, filtro anisotrópico 16x (chão nítido de longe) e MSAA 4x (bordas suaves). Partículas de poeira e fumaça corrigidas (apareciam como quadrados de chuvisco). |
| **Texturas** | Pacote opcional de ~377 texturas ampliadas por IA (Real-ESRGAN, na placa de vídeo) nas 5 arenas, com grão de fotos reais (ambientCG, CC0) no chão. Troca feita na hora de carregar, sem alterar os arquivos do jogo. |
| **Câmera** | FOV (campo de visão horizontal) ajustável de 90 (o original) a 105, **só durante a partida**; os menus não mudam. |
| **HUD** | Radar (o mapa do canto) com tamanho ajustável de 100% a 70%, só na partida. |
| **Menu do port** | Tecla **F8**: gráficos, FOV, radar e controles. |

**Não muda:** regras, física, armas, inteligência dos inimigos, mapas, modelos 3D, sons e músicas.

## Como usar (PC)

1. Tenha a sua cópia do jogo extraída em uma pasta (`jogo-original/`), fora deste repositório.
2. Compile o port seguindo [docs/building.md](docs/building.md) (Windows, Clang, CMake e Ninja). O resultado é o `renut.exe`.
3. Gere a pasta do jogo traduzido a partir da sua cópia (não vai para o Git):
   ```
   python -I tools/v8_text.py build jogo-original/extraido/data/Text_ENG.ibz traducao/ptbr.tsv jogo-ptbr/data/Text_ENG.ibz
   ```
4. (Opcional) Texturas HD e fonte com til: veja [docs/vigilante8-pc.md](docs/vigilante8-pc.md), seção "Texturas".
5. Abra o `renut.exe` com `--game_data_root=<pasta do jogo>` e `--license_mask=1` (jogo completo). Exemplo de linha completa:
   ```
   renut.exe --game_data_root=jogo-ptbr --license_mask=1 --renut_resolution=4K --renut_anisotropic_filtering=16x --msaa_level=4 --replace_textures=true --texture_packs=fonte_ptbr;remaster_ia
   ```

## O que vem a seguir

- Testes de jogo e ajustes nas texturas das arenas.
- Céu das arenas (hoje é uma cor chapada).
- Versão de Switch.
- Instalador que monta tudo a partir da cópia de cada pessoa.

## Base

- [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk): recompilador e runtime do Xbox 360.
- [renut_nx_ultimate_base](https://github.com/ChanseyIsTheBest/renut_nx_ultimate_base): base de ports (renderizador reNut, PC e Switch).
- [nfsmw-nx](https://github.com/StevensND/nfsmw-nx): camada do Switch usada pela base.
- Ports de XBLA usados como referência: [bangaio-nx](https://github.com/ChanseyIsTheBest/bangaio-nx), [N_PLUS-NX](https://github.com/JediSolar1/N_PLUS-NX).
- Ampliação de texturas: [Real-ESRGAN (ncnn-vulkan)](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan). Fotos de chão: [ambientCG](https://ambientcg.com) (CC0).

Os textos desta pasta que vêm da base ficam em [docs/BASE-README.md](docs/BASE-README.md).

## Licença

GPL-3.0 (veja [LICENSE](LICENSE)), a mesma das bases.

Vigilante 8 é marca da Activision. Este projeto não é afiliado à Activision, à Microsoft nem à Nintendo.
