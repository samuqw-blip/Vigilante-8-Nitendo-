# Vigilante 8: Arcade no PC: o que foi mudado e como funciona

Versão de PC do port (19/12/2026). Este documento lista o que o port mudou em relação ao jogo original, onde está cada mudança no código e como reproduzir. Nada do jogo original está neste repositório.

## 1. O que mudou, em uma tabela

| Área | Mudança | Onde |
|---|---|---|
| Boot | Mapeamento dos hooks D3D para o XDK 2.0.7645 do jogo, tabela de entradas de vértice (POSITION0-15), correção da queda ao entrar na missão (`D3DVertexShader_Bind` de cinco argumentos) | `tools/v8_hook_*.py`, `tools/v8_device_layout.py`, `app/src/renut_engine/gpu/d3d/hooks/` |
| Imagem | Céu branco (resolves enviesados em faces de cubemap), partículas em quadrados (textura empilhada de uma fatia mantém mips 2D) | `gpu/render/`, `gpu/d3d/hooks/` |
| Texto | Tradução PT-BR (378 textos) e fonte com ã/õ | `traducao/ptbr.tsv`, `tools/v8_text.py`, `tools/v8_font_tilde.py` |
| Texturas | Despejar e trocar texturas na hora de carregar; o jogo continua vendo o tamanho original | `app/src/renut_engine/texture_tools.cpp`, `gpu/d3d/hooks/state.cpp` |
| FOV | Campo de visão horizontal de 90 a 105, só na partida | `gpu/d3d/hooks/v8_fov.cpp`, `gpu/render/draw.cpp`, `XenosRecomp/shader_recompiler.cpp` |
| Radar | Tamanho do radar do HUD de 100% a 70% | mesmo conjunto do FOV |
| Menu | Opções FOV e Radar no menu do port (F8) | `app/src/game_menu.cpp` |
| Ferramentas | Empacotar texturas, ampliar com IA, grão de foto | `tools/v8_tex_pack.py`, `tools/v8_esrgan_alpha.py`, `tools/v8_photo_detail.py`, `tools/v8_photo_match.py` |

**Não muda:** regras, física, armas, inteligência dos inimigos, mapas, modelos 3D, sons e músicas.

## 2. Texto (PT-BR)

O texto do jogo fica em `data/Text_ENG.ibz` (um bloco zlib). `tools/v8_text.py` abre o arquivo (`dump`) e grava a tradução (`build`) sem mover mais nada: cada texto novo vai para o fim do bloco e só o ponteiro muda. O arquivo `traducao/ptbr.tsv` tem **só o nosso texto**.

A fonte do jogo não tem ã, õ, Ã, Õ. `tools/v8_font_tilde.py` redesenha ä, ö, Ä e Ö das duas fontes com um til (traço com o mesmo brilho dos pontos), em um pacote de textura. `v8_text.py` grava ã como ä e õ como ö por padrão; `--sem-fonte` grava a/o; `--til` grava como está.

## 3. Texturas

### Como a troca funciona

`--replace_textures=true` liga a troca. A cada textura que o jogo usa, o port calcula uma impressão digital do conteúdo (hash) e procura `<hash>.dds` nos pacotes de `--texture_packs` (lista separada por `;`; um nome de pasta dentro de `textures/` ao lado do exe, ou um caminho completo; o último da lista vence). A substituta deve ter o **mesmo formato** da original (DXT1, DXT5 ou L8), com cadeia de mips completa, e pode ter outro tamanho.

- A substituta é gravada na memória física do jogo (512 MB, a do Xbox 360). Por isso o pacote usa 2x: o 4x não coube (485 erros de alocação).
- O jogo lê o cabeçalho das suas texturas (um sprite 2D usa a largura do cabeçalho). Gravar o tamanho novo nele fazia peças do HUD aparecerem em dobro. Por isso o cabeçalho **mantém o original**, e o D3D recebe uma **cópia** com a substituta (`textureTools_BindTarget`). Trocar as palavras do cabeçalho a cada bind custava 60 para 10 quadros por segundo.
- Não se trocam: as duas fontes (têm pacote próprio) e texturas de dois canais (ATI2, mapas de relevo), que o ampliador estraga.

### Despejar as texturas

`--dump_textures=true` grava `textures/dump/<hash>.dds` de tudo que o jogo usa. Para pegar as outras arenas: Um Jogador, Passeio Livre, escolher a arena (Fazenda, Represa Hoover, Campo de Petróleo, Estação de Esqui, Cratera do Meteoro).

### Fazer o pacote

1. Converter os `.dds` em PNG (qualquer ferramenta, ou Pillow).
2. Ampliar com Real-ESRGAN (`realesrgan-ncnn-vulkan`, modelo `realesrgan-x4plus`, `-t 128 -j 1:1:1` uma imagem por vez; em lote a placa de vídeo ficava sem memória). Texturas com canal de transparência: `tools/v8_esrgan_alpha.py` (cor e alfa ampliados separados, senão a cor some onde o alfa é 0).
3. No chão, somar o grão fino de uma foto: `tools/v8_photo_detail.py` (a foto pura trocava o desenho original; só o grão mantém rachaduras e marcas de pneu).
4. Empacotar: `python -I tools/v8_tex_pack.py DUMP IMAGENS PACOTE [--fator=2]`. Grava DXT1/DXT5/L8 com mips, no máximo 4096 por lado. Redimensiona cor e alfa separados e corta o alfa do DXT1 em meio (o formato só tem 1 bit; sem isso, folhagem virava manchas pretas).

Cada textura nova deve ser **comparada lado a lado com a original** antes de entrar no jogo.

## 4. Campo de visão (FOV)

Medido na câmera do jogo: **90 graus na horizontal** (58,7 na vertical) em 16:9, a partir das constantes de vértice do mundo-visão-projeção (`--v8_fov_scan` faz a medição).

O epílogo dos vertex shaders (gerados pelo XenosRecomp, `shader_recompiler.cpp`) multiplica o x e o y de clip de vértices em perspectiva (`w != 1`; os do HUD têm `w` 1 e ficam como estão) por `1 + g_FovScale`, onde `g_FovScale = tan(45 graus) / tan(fov / 2) - 1`. A constante vive em `SharedConstants` (offset 1552; a estrutura passou para 1568 bytes).

Só vale para a **vista principal da partida**: viewport 16:9 de pelo menos 640 pixels do jogo, em quadros que tenham passe de mapa de sombra (uma textura quadrada de 1024 ou mais, desenhada só na partida). Os menus não têm esse passe e ficam como o jogo desenhou.

Cvar `--v8_fov=N` (60 a 120; 90 é o original). No menu do port: 90, 95, 100, 105.

## 5. Radar

`--v8_radar=N` (40 a 100; 100 é o original). Vértices do HUD (`w == 1`) dentro da caixa do radar (meia largura 0,17 e meia altura 0,30 do espaço de clip, em volta do centro medido) são puxados para o centro (`g_HudRadar`, `SharedConstants` 1556 a 1567). No menu: 100%, 90%, 80%, 70%. Só na partida.

## 6. Resolução, filtros e menu do port

Já vêm da base: `--renut_resolution=4K` (3840x2160), `--renut_anisotropic_filtering=16x`, `--msaa_level=4`. A tecla **F8** abre o menu do port.

## 7. O que não está resolvido

- **Céu:** o do Campo de Petróleo é uma cor chapada (62, 44, 36), provavelmente uma cúpula pintada com a cor da neblina; não é textura nem cor de limpeza.
- **Texturas 4x:** estouram os 512 MB do jogo. Uma versão que carrega a textura direto na placa de vídeo exige mexer em `gpu/render/textures.cpp`; o ganho sobre o 2x é pequeno (testado no chão).
- **Mapas de relevo (ATI2):** não ampliados.
- **Switch:** a camada de Switch (deko3d) ainda não recebeu o `g_FovScale`, o `g_HudRadar` e a estrutura de 1568 bytes.

## 8. Resultado dos testes

Rodado nas 5 arenas, a 1080p e 4K, com o jogo em execução e capturas de tela: 107 a 152 texturas trocadas por arena, 0 falhas de alocação, mesmo ritmo de quadros do jogo sem pacote.
