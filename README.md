# vigilante8-nx

Port nativo e não oficial de **Vigilante 8: Arcade** (Xbox Live Arcade, 2008) para o **Nintendo Switch**, feito por recompilação estática: o código PowerPC do Xbox 360 é convertido em C++ com o [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk) e compilado para ARM64, sem emulador.

> **Status:** começo do projeto (Fase 1: rodar no PC). Ainda não roda.

## Este repositório NÃO contém o jogo

Nenhum arquivo do jogo, nem o C++ gerado a partir do executável, nem shaders gerados ficam aqui. Para usar o port, você precisa da **sua própria cópia** comprada de Vigilante 8: Arcade (Title ID `584108A8`, versão 1.0.0.3), tirada do seu Xbox 360. Cada pessoa gera os arquivos derivados a partir dela.

## Base

- [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk): recompilador e runtime do Xbox 360.
- [renut_nx_ultimate_base](https://github.com/ChanseyIsTheBest/renut_nx_ultimate_base): base de ports para Switch (renderizador reNut sobre deko3d).
- [nfsmw-nx](https://github.com/StevensND/nfsmw-nx): camada do Switch usada pela base.
- Ports de XBLA usados como referência: [bangaio-nx](https://github.com/ChanseyIsTheBest/bangaio-nx), [N_PLUS-NX](https://github.com/JediSolar1/N_PLUS-NX).

## Licença

GPL-3.0 (veja [LICENSE](LICENSE)), a mesma das bases.

Vigilante 8 é marca da Activision. Este projeto não é afiliado à Activision nem à Nintendo.
