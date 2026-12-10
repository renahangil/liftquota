# Acessibilidade do LiftQuota

Na versão atual, o benchmark e o cenário sintético têm controles com rótulos e instruções visíveis. O benchmark oferece tabelas com os valores do gráfico. A navegação por teclado e o foco do seletor de idioma foram verificados na prévia e no app publicado. Os testes com tecnologias assistivas fazem parte do próximo ciclo. [Roteiro de validação online](docs/roteiro-teste-online.md)

## Prioridades para a próxima versão

| Área | Melhoria pretendida | Como verificar |
| --- | --- | --- |
| Teclado e foco | Revisar a ordem do foco entre idioma, visualização, cota e campos do simulador. Manter o foco visível após mudanças de estado. | Percorrer as duas visualizações com Tab e Shift+Tab. Alterar o idioma e a cota com o teclado. Conferir que nenhum controle fica encoberto e que o foco permanece em um ponto previsível. |
| Idioma e nomes acessíveis | Alinhar o idioma anunciado pelo leitor de tela ao idioma selecionado, onde a plataforma permitir. Revisar rótulos, unidades e instruções do benchmark e do simulador em inglês, português brasileiro e espanhol. | Trocar de idioma com o leitor de tela ativo. Conferir a pronúncia, a cota formatada, as unidades do simulador e a preservação das escolhas. Registrar os controles nativos que mantiverem o idioma da plataforma. |
| Resultados e mensagens | Tornar perceptíveis as mudanças relevantes de cota, resultado e fonte dos dados, especialmente na recuperação pelo Parquet e com custo zero. | Alterar a cota, simular indisponibilidade do banco em prévia e zerar o custo. Conferir se a mensagem pertinente é anunciada ou encontrada na ordem de leitura, sem exigir que a pessoa procure por toda a página. |
| Tabelas e gráficos | Revisar cabeçalhos, nomes dos grupos, unidades e equivalência entre tabelas e gráfico. Usar rótulos que permitam distinguir controle e tratamento. | Ler uma taxa e uma sobreposição com o leitor de tela usando apenas as tabelas. Conferir numerador, denominador e percentual com o roteiro publicado. |
| Contraste e ampliação | Medir contraste de texto, controles, foco e elementos necessários do gráfico nos temas claro e escuro. Revisar o layout em telas estreitas e com zoom. | Testar a 200% de zoom e a 320 px CSS de largura. Manter textos e controles legíveis. Quando a tabela exigir rolagem horizontal, confirmar que as colunas continuam acessíveis sem rolar a página inteira na horizontal. |

## Validação prevista

- Rodar os cenários do benchmark e do simulador com teclado e com NVDA no Windows em Firefox e Chrome. Complementar com VoiceOver no Safari quando houver um ambiente disponível.
- Repetir os testes de idioma, navegação e resultados na prévia do Streamlit Cloud e após a implantação. Registrar navegador, tecnologia assistiva, idioma, cenário, resultado observado e limitações da plataforma.
- Usar a WCAG 2.2 nível AA como referência para priorizar as correções e registrar a evidência de cada jornada. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Como relatar uma barreira

Informe o idioma, navegador, dispositivo ou tecnologia assistiva, etapa do fluxo e resultado observado. Se a barreira ocorrer no benchmark, inclua a cota. Para o simulador, inclua os valores usados. [Issues do LiftQuota](https://github.com/renahangil/liftquota/issues)
