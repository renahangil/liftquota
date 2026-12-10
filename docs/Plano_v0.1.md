# LiftQuota | Plano de implementação v0.1
10 de dezembro de 2026 · Proposta para validação de Renahan Gil · ML-E2E-001-V1.5

## Resultado esperado
Um usuário escolhe uma cota de alcance e compara seleção aleatória, propensão à visita entre tratados e uplift estimado da atribuição à campanha. A decisão é de targeting sob capacidade fixa. O desfecho primário é visita. Conversão é secundária e depende de suporte amostral. A primeira entrega é uma demonstração offline reproduzível, com interface em inglês. O avanço para campanha real exige um piloto controlado e aprovação específica.

## Arquitetura
```mermaid
flowchart TD
    A["Criteo corrigida v2.1"] --> B["DuckDB em Docker local"]
    B --> C["Parquet validado e manifesto"]
    C --> D["Python 3.13 e políticas candidatas"]
    S["Experimento sintético com efeito conhecido"] --> D
    D --> E["Avaliação em teste reservado"]
    E --> F["Agregados autorizados e manifesto de release"]
    S --> G["Cenários demonstrativos"]
    F --> H["Streamlit em main"]
    G --> H
```

O clone informado é `%USERPROFILE%\Documents\GitHub\liftquota`. Manter a fonte bruta, banco analítico, splits e modelos fora do clone, em diretório exclusivo do LiftQuota montado no Docker. Reaproveitar o executável DuckDB compilado para Ivy Bridge, com arquivo próprio `liftquota.duckdb`. O ETL roda via CLI no contêiner. O Python no Windows lê os Parquets exportados por uma pasta montada. O app usa arquivos pequenos incluídos na versão aprovada, dispensando conexão ao desktop. O PostgreSQL local fica disponível para testar uma futura persistência de cenários. O Neon só entra mediante necessidade funcional e orçamento validados.

## Fases e critérios de aceite

| Fase | Trabalho previsto | Evidência para avançar |
|---|---|---|
| 1. Enquadramento e governança | Aprovar FAST POC, unidade de análise, desfecho, decisão, custos e cotas. Especificar se o estimador mede apenas o benchmark. Adotar GNU GPL v3.0 no código, identificador proposto GPL-3.0-only. Documentar atribuições e termos próprios dos dados, dependências e assets. | Resumo do projeto, contrato inicial, LICENSE integral e decisão humana sobre escopo. |
| 2. Ambiente e ingestão | Registrar versões de Python, DuckDB, pacotes, RAM livre e disco. Obter o CSV comprimido corrigido, guardar checksum e origem. Fazer ETL em lote, definir tipos, validar domínios e reconciliar bruto e Parquet. Reexecução sobre o mesmo hash deve produzir as mesmas contagens. | Manifesto com versão, contagens por braço, eventos, nulos, rejeições e duplicatas observáveis. Testes negativos com falhas introduzidas. Revisão humana de amostra e exceções. |
| 3. Viabilidade causal e validação | Documentar atribuição, subamostragem, suporte por braço e limites de identificação. Usar apenas features pré-tratamento. Excluir exposure, visit e conversion dos preditores. Auditar sobreposição, famílias de duplicatas e preprocessing dentro dos folds. Registrar o que a ausência de datas e IDs impede testar. | Contratos de target, features e split, relatório de leakage e teste final congelado. Aprovar se podemos estimar valor da política no benchmark ou apenas comparar rankings. |
| 4. Desenvolvimento | Começar com amostra determinística dimensionada pela RAM e quantidade de eventos por braço. Implementar seleção aleatória e propensão, depois T-Learner com metalearners e estimadores scikit-learn. Testar efeito nulo e heterogêneo conhecidos em dados sintéticos. Comparar calibração de probabilidades por braço em dados de desenvolvimento. | Registro de experimentos com seeds, versões, tempos e consumo de memória. Fixar custos, cotas, desempate e eventual calibrador antes de abrir o teste. |
| 5. Confirmação e revisão | Avaliar as três políticas na mesma população e na mesma cota. Quando justificável, estimar visitas incrementais por mil elegíveis e diferença entre políticas com intervalos que respeitem a unidade de análise. Examinar sensibilidade, cobertura e segmentos com poucos controles. Tratar ROI como cenário parametrizado. | Relatório de avaliação, Model Card, decisão de aceitar, revisar ou registrar resultado inconclusivo. Teste final usado para confirmação. |
| 6. App e release | Gerar Parquet agregado, cenários sintéticos e manifesto com versões e hashes. Comparar números exibidos e relatório, testar cotas de borda, orçamento zero, recurso ausente e navegação. Desenvolver em branch, revisar PR e promover à main após autorização. | Teste da experiência, validação de licença dos agregados, versão anterior recuperável e autorização de publicação. Gerar HANDOFF do resultado validado. |
| 7. Operação e encerramento | Monitorar disponibilidade e integridade dos artefatos. Em futuro piloto, acompanhar população, cobertura, drift, maturação de visitas e qualidade da política com controle. Definir responsável, alertas e rollback antes do piloto. Executar limpeza faseada abaixo. | Restauração ensaiada, inventário reconciliado, registro de descarte e pendências. |

## Dependências e Python 3.13
Adotar como primeira opção o ambiente existente `%USERPROFILE%\venv-PYTHON313`. O resolvedor encontrou distribuições binárias das dependências de modelagem para Windows/Python 3.13. O pacote metalearners 0.13.0 declara Python >=3.10 e permite comparar abordagens de estimação de efeitos heterogêneos com estimadores scikit-learn. A prova no hardware local ainda é necessária. Uma wheel compatível com o interpretador pode exigir instruções de CPU indisponíveis no Ivy Bridge.

O manifesto de treino é `requirements-ml.txt`. O `requirements.txt` da raiz atende ao app. Na fase 6, acrescentar Plotly e a biblioteca de leitura Parquet ao runtime, fixando versões testadas. A biblioteca causal fica no treino. Validar o runtime já implantado antes de propor redeploy.

No PowerShell, dentro do clone, executar primeiro os diagnósticos de leitura:
```powershell
$py = Join-Path $env:USERPROFILE "venv-PYTHON313\Scripts\python.exe"
& $py -VV
& $py -m pip check
& $py -m pip install --dry-run --only-binary=:all: -r requirements-ml.txt
```
Se houver conflito com projetos existentes, criar uma venv exclusiva a partir do mesmo Python 3.13. Em ambiente compatível, validar imports, leitura e escrita de Parquet, ajuste e predição do T-Learner em fixture pequena com ambos os braços. Registrar versões efetivas e só então congelar o lock do treino. Se um binário falhar no Ivy Bridge, identificar o pacote e testar uma build compatível ou outro executor. Avaliar Python 3.12 apenas se a falha estiver ligada ao interpretador.

## Volumetria e política para o Neon
O teto informado pelo proprietário é 1 GB por mês, compartilhado com outra solução. O saldo depende do consumo existente, de branches e do crescimento no ciclo. Consultar o painel privado antes de habilitar persistência. Tamanho lógico, armazenamento em GB-mês e transferência são métricas distintas.

**Orçamento incremental do LiftQuota nesta versão: zero bytes no Neon.** ETL, amostras, modelos, logs e resultados individuais ficam locais. A versão do app inclui apenas agregados autorizados e cenários sintéticos. Esta escolha elimina a contribuição do LiftQuota ao crescimento do Neon. O consumo próprio do outro produto continua variando.

Se surgir necessidade de persistência, registrar o limite efetivo e uso do ciclo no Console, estimar linhas × bytes por linha, medir índices e crescimento em PostgreSQL local com pg_total_relation_size e projetar histórico e branches. Reservar provisoriamente 20% do teto como margem. Orçamento disponível é o menor saldo entre limite lógico e orçamento do ciclo, descontados uso projetado do outro produto, margem e retenção. Se faltar medição, manter zero. Antes de habilitar gravações, aprovar limite em bytes, expiração, agregação e bloqueio de escrita ao atingir a reserva. A leitura de agregados empacotados é o fallback.

## Limpeza pós-desenvolvimento
| Ordem | Ação | Condição e evidência |
|---|---|---|
| 1. Inventariar | Listar caminhos absolutos, tabelas, schemas e volumes exclusivos, tamanho, uso, versão e dono. Classificar em temporário, reproduzível, evidência ou compartilhado. | Dry-run com candidatos e bytes previstos. Proteger outro produto, venv compartilhada, volumes compartilhados, branch ativa e artefatos de rollback. |
| 2. Preservar | Versionar manifestos, hashes, contratos, código, lock, relatórios, índices do split e versão anterior. Arquivar os dados estritamente necessários conforme os termos de uso. | Restaurar em diretório ou banco isolado e reproduzir uma consulta e o relatório da release. |
| 3. Quarentena | Após aprovação do inventário, mover temporários e exportações substituídas para diretório de quarentena. Para tabelas exclusivas, gerar backup e verificar dependências antes de qualquer mudança. | Confirmar execução do app e do pipeline mínimo. Janela proposta de 14 dias após aceite operacional. |
| 4. Descarte | Apresentar lista final de caminhos e objetos com tamanho e backup. Obter autorização explícita para os alvos específicos. Remover em lotes pequenos começando por caches e intermediários recuperáveis. | Conferir contagens, integridade e espaço efetivamente recuperado. Interromper em divergência. Evitar prune global, exclusão recursiva genérica e DROP CASCADE. |
| 5. Encerrar | Registrar data, responsável, lista removida, espaço recuperado e localização da cópia restaurável. | Verificar rollback e entrega do HANDOFF. Desativar uma cópia de segurança só com política de retenção e autorização próprias. |

## Fontes e estado
[Benchmark e errata da Criteo](https://ailab.criteo.com/criteo-uplift-prediction-dataset/) · [metalearners no PyPI](https://pypi.org/project/metalearners/0.13.0/) · [GNU GPL v3.0](https://www.gnu.org/licenses/gpl-3.0.html) · [Medição do storage Neon](https://neon.com/blog/new-usage-based-pricing) · [DuckDB e Parquet](https://duckdb.org/docs/stable/data/parquet/overview).

Plano v0.1 para revisão. A auditoria integral, treino, teste local Windows, publicação e limpeza são atividades futuras. A aprovação deste plano autoriza iniciar a primeira fase e preserva as decisões humanas sobre evidência causal, promoção e descarte.
