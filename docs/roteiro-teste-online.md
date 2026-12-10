# Roteiro de teste online do LiftQuota

Abra o [LiftQuota no Streamlit](https://liftquota.streamlit.app/) em uma nova sessão. A interface da versão 0.2.0 começa em inglês e oferece português brasileiro e espanhol. Este roteiro usa os rótulos em inglês e os valores dos agregados da amostra de teste da Criteo v2.1, partição 5. O app mostra a origem em `Data source`. Para validar a conexão, confirme `Data source: Supabase`. Se a fonte exibida for o Parquet, os valores continuam disponíveis e a verificação da conexão fica pendente. [Origem e licença dos dados](../release/README.md)

Os 29 registros agregados do Supabase foram conferidos com o Parquet da versão 0.2.0 em 10/12/2026. [Manifesto da versão](../release/manifest.json)

## 1. Conferir a seleção de público

Na tela `Benchmark`, mova `Reach quota` para 5%, 10% e 20%. Para cada cota, a métrica `Selected rows` mostra o tamanho da lista **de cada política**. O denominador permanece **2.795.517** linhas elegíveis.

| Cota | Linhas por política | Seleção aleatória · controle | Propensão à visita · tratamento |
| --- | ---: | --- | --- |
| 5% | 139.775 | 750 / 20.925 (3,58%) | 60.104 / 120.905 (49,71%) |
| 10% | 279.551 | 1.515 / 41.983 (3,61%) | 87.030 / 240.701 (36,16%) |
| 20% | 559.103 | 3.089 / 83.873 (3,68%) | 104.904 / 478.475 (21,92%) |

Volte a **10%**. Na tabela `Observed visit rate by assignment arm`, confira as seis células. O numerador é o número de visitas observadas. O denominador é o total de linhas selecionadas naquele grupo. Passe o ponteiro sobre uma barra para comparar com a tabela.

| Política | Controle | Tratamento |
| --- | --- | --- |
| Random selection | 1.515 / 41.983 (3,61%) | 11.511 / 237.568 (4,85%) |
| Visit propensity | 11.929 / 38.850 (30,71%) | 87.030 / 240.701 (36,16%) |
| Estimated uplift | 7.791 / 38.066 (20,47%) | 63.399 / 241.485 (26,25%) |

As taxas descrevem as visitas observadas dentro de cada grupo. A avaliação permanece inconclusiva quanto ao efeito causal das políticas.

## 2. Conferir a sobreposição

Em `Overlap at this quota`, compare as linhas em comum. O percentual divide a interseção pelo tamanho da lista de uma política. Por exemplo, na cota de **10%**, propensão à visita e uplift estimado compartilham **171.791** de **279.551** linhas, ou **61,45%**.

| Cota | Aleatória / Propensão | Aleatória / Uplift | Propensão / Uplift |
| --- | --- | --- | --- |
| 5% | 7.058 (5,05%) | 7.001 (5,01%) | 68.876 (49,28%) |
| 10% | 28.043 (10,03%) | 28.112 (10,06%) | 171.791 (61,45%) |
| 20% | 111.925 (20,02%) | 112.372 (20,10%) | 380.225 (68,01%) |

## 3. Alternar idioma e simular custos

1. Com a cota de benchmark em **20%**, escolha **Português (Brasil)**. Confira `Linhas selecionadas` com **559.103** e `Fonte dos dados: Supabase`. Troque para **Español** e confira `Filas seleccionadas` com **559.103** e a cota ainda em **20%**.
2. Volte a **English** e abra `Synthetic scenario`. Com **10.000** contatos elegíveis, cota de **10%**, custo de **US$ 0,50** por contato, taxa incremental hipotética de **5%** e valor de **US$ 15,00** por visita incremental, espere **1.000** contatos, custo de **US$ 500,00** e ROI hipotético de **50,0%**. São premissas editáveis do simulador.
3. Aumente a cota para **20%** e reduza o custo por contato para **US$ 0,25**. Espere **2.000** contatos, **US$ 500,00** de custo e **200,0%** de ROI. Troque o idioma e verifique que os valores digitados e os resultados foram mantidos.
4. Zere o custo por contato. Espere **2.000** contatos, custo **US$ 0,00** e ROI **indefinido**. Zere a cota. Espere **0** contatos, custo **US$ 0,00** e ROI **indefinido**.

## 4. Verificar teclado e leitor de tela

Percorra a página com Tab e Shift+Tab, observando o indicador de foco. Use Enter para abrir o seletor de idiomas e as setas para percorrer as opções, os botões de visualização e as cotas. Em uma tela estreita, confira a marca, a leitura dos rótulos e o acesso às colunas das tabelas. Em um ensaio com NVDA e Firefox ou Chrome, percorra os títulos em ordem e use a navegação de tabelas para conferir uma taxa e uma sobreposição em cada idioma. As tabelas permitem verificar os valores apresentados em gráfico.

Se encontrar divergência, registre idioma, navegador, cota ou valores informados, fonte indicada pelo app e o resultado exibido. [Issues do LiftQuota](https://github.com/renahangil/liftquota/issues)
