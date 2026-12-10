"""Translations for application-owned content."""

LANGUAGES = {"en": "English", "pt": "Português (Brasil)", "es": "Español"}

MESSAGES = {
    "language": ("Language", "Idioma", "Idioma"),
    "intro": ("Compare three targeting policies at the same reach quota.",
              "Compare três políticas de seleção de público com a mesma cota de alcance.",
              "Compara tres políticas de selección de público con la misma cuota de alcance."),
    "view": ("View", "Visualização", "Vista"),
    "benchmark": ("Benchmark", "Benchmark", "Evaluación"),
    "synthetic": ("Synthetic scenario", "Cenário sintético", "Escenario sintético"),
    "holdout": ("Criteo v2.1 holdout", "Amostra de teste Criteo v2.1", "Muestra de prueba Criteo v2.1"),
    "fold": ("Fold 5 · observed visits", "Partição 5 · visitas observadas", "Partición 5 · visitas observadas"),
    "quota": ("Reach quota", "Cota de alcance", "Cuota de alcance"),
    "quota_help": ("Choose the share of eligible rows selected by each policy. The count is rounded down.",
                   "Escolha a parcela das linhas elegíveis que cada política seleciona. A contagem é arredondada para baixo.",
                   "Elige la proporción de filas elegibles que selecciona cada política. El recuento se redondea hacia abajo."),
    "unavailable": ("Benchmark results are unavailable. The synthetic scenario is still available.",
                    "Os resultados do benchmark estão indisponíveis. O cenário sintético continua disponível.",
                    "Los resultados de la evaluación no están disponibles. El escenario sintético sigue disponible."),
    "database": ("Data source: Supabase", "Fonte dos dados: Supabase", "Fuente de los datos: Supabase"),
    "packaged": ("Data source: packaged Parquet", "Fonte dos dados: Parquet empacotado",
                 "Fuente de los datos: Parquet incluido"),
    "fallback": ("Database results are unavailable or differ from the release. Showing the packaged Parquet.",
                 "Os resultados do banco estão indisponíveis ou divergem da versão. A exibição usa o Parquet empacotado.",
                 "Los resultados de la base de datos no están disponibles o difieren de la versión. Se muestra el Parquet incluido."),
    "selected": ("Selected rows", "Linhas selecionadas", "Filas seleccionadas"),
    "selected_help": ("Each policy selects {selected} of {eligible} eligible holdout rows.",
                      "Cada política seleciona {selected} de {eligible} linhas elegíveis da amostra de teste.",
                      "Cada política selecciona {selected} de {eligible} filas elegibles de la muestra de prueba."),
    "random": ("Random selection", "Seleção aleatória", "Selección aleatoria"),
    "propensity": ("Visit propensity", "Propensão à visita", "Propensión a la visita"),
    "uplift": ("Estimated uplift", "Uplift estimado", "Uplift estimado"),
    "control": ("Control", "Controle", "Control"),
    "treated": ("Treatment", "Tratamento", "Tratamiento"),
    "rate": ("Observed visit rate by assignment arm", "Taxa de visita observada por grupo de atribuição",
             "Tasa de visita observada por grupo de asignación"),
    "rate_help": ("The table shows observed visits divided by selected rows within each assignment arm.",
                  "A tabela apresenta as visitas observadas divididas pelas linhas selecionadas em cada grupo.",
                  "La tabla muestra las visitas observadas divididas por las filas seleccionadas en cada grupo."),
    "policy": ("Policy", "Política", "Política"),
    "overlap": ("Overlap at this quota", "Sobreposição nesta cota", "Solapamiento en esta cuota"),
    "overlap_help": ("The percentage divides shared rows by the size of either selection list.",
                     "O percentual divide as linhas em comum pelo tamanho de uma das listas de seleção.",
                     "El porcentaje divide las filas compartidas por el tamaño de cualquiera de las listas de selección."),
    "pair": ("Policy pair", "Par de políticas", "Par de políticas"),
    "shared": ("Shared rows", "Linhas em comum", "Filas compartidas"),
    "share": ("Share of each list", "Parcela de cada lista", "Proporción de cada lista"),
    "causality": ("Causal policy value remains inconclusive. The benchmark was subsampled and lacks assignment and inclusion probabilities by experiment.",
                  "O efeito causal das políticas permanece inconclusivo. O benchmark passou por subamostragem e carece de probabilidades de atribuição e inclusão por experimento.",
                  "El efecto causal de las políticas sigue siendo inconcluso. La evaluación se basa en un submuestreo y carece de probabilidades de asignación e inclusión por experimento."),
    "attribution": ("Noncommercial research demo. Aggregated from the corrected {dataset} by Criteo AI Lab (Diemert, Betlei, Renaudin and Amini, 2018). {license}.",
                    "Demonstração de pesquisa para uso não comercial. Agregados da versão corrigida do {dataset} do Criteo AI Lab (Diemert, Betlei, Renaudin e Amini, 2018). {license}.",
                    "Demostración de investigación para uso no comercial. Agregados de la versión corregida del {dataset} de Criteo AI Lab (Diemert, Betlei, Renaudin y Amini, 2018). {license}."),
    "scenario_intro": ("These hypothetical inputs are independent of the Criteo evaluation. All amounts are in USD.",
                       "Estas premissas hipotéticas são independentes da avaliação da Criteo. Todos os valores estão em USD.",
                       "Estos supuestos hipotéticos son independientes de la evaluación de Criteo. Todos los importes están en USD."),
    "scenario_unavailable": ("Synthetic scenario defaults are unavailable.", "Os valores iniciais do cenário sintético estão indisponíveis.",
                             "Los valores iniciales del escenario sintético no están disponibles."),
    "contact_inputs": ("Reach and cost", "Alcance e custo", "Alcance y coste"),
    "value_inputs": ("Visit assumptions", "Premissas de visita", "Supuestos de visita"),
    "eligible": ("Eligible contacts", "Contatos elegíveis", "Contactos elegibles"),
    "scenario_quota": ("Scenario reach quota (%)", "Cota de alcance do cenário (%)", "Cuota de alcance del escenario (%)"),
    "cost": ("Cost per contact (USD)", "Custo por contato (USD)", "Coste por contacto (USD)"),
    "incremental": ("Hypothetical incremental visit rate (%)", "Taxa hipotética de visitas incrementais (%)",
                    "Tasa hipotética de visitas incrementales (%)"),
    "incremental_help": ("Expected extra visits as a percentage of selected contacts.",
                         "Visitas adicionais esperadas como percentual dos contatos selecionados.",
                         "Visitas adicionales esperadas como porcentaje de los contactos seleccionados."),
    "visit_value": ("Value per incremental visit (USD)", "Valor por visita incremental (USD)", "Valor por visita incremental (USD)"),
    "results": ("Scenario results", "Resultados do cenário", "Resultados del escenario"),
    "contacts": ("Contacts", "Contatos", "Contactos"),
    "total_cost": ("Total cost", "Custo total", "Coste total"),
    "roi": ("Hypothetical ROI", "ROI hipotético", "ROI hipotético"),
    "undefined": ("Undefined", "Indefinido", "Indefinido"),
    "roi_help": ("ROI divides expected visit value minus total cost by total cost. ROI is undefined when total cost is zero.",
                 "O ROI divide o valor esperado das visitas menos o custo total pelo custo total. Com custo zero, o ROI fica indefinido.",
                 "El ROI divide el valor esperado de las visitas menos el coste total por el coste total. Con coste cero, el ROI es indefinido."),
}


class AppText:
    def __init__(self, language):
        self.language = language
        self.index = tuple(LANGUAGES).index(language)

    def __call__(self, key, **values):
        return MESSAGES[key][self.index].format(**values)

    def number(self, value, spec=","):
        rendered = format(value, spec)
        if self.language == "en":
            return rendered
        return rendered.translate(str.maketrans(",.", ".,"))

    def currency(self, value):
        symbol = "$" if self.language == "en" else "US$ "
        return symbol + self.number(value, ",.2f")
