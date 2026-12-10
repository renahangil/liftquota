# Operação do benchmark

O servidor do Streamlit lê uma versão dos agregados do Supabase com o papel `liftquota_reader`. A consulta serve os dados do banco quando versão, hash e conteúdo coincidem com o Parquet empacotado. A fonte indicada no benchmark muda para o Parquet se a consulta falhar ou divergir. O cache atualiza a consulta em até 30 segundos a partir da próxima interação elegível. [Manifesto da versão](../release/manifest.json)

## Migração e carga

1. Teste a [migração](../supabase/migrations/20261210224314_benchmark_aggregates.sql) em PostgreSQL 17 ou posterior. Aplique-a uma vez no projeto dedicado Supabase `liftquota`.
2. Na raiz, execute `python -m scripts.load_benchmark`. O módulo valida o hash do Parquet e gera SQL transacional e repetível. Execute a saída como operador do banco, com o projeto dedicado selecionado. Repita a carga e confirme **29 agregados** para a versão `0.2.0`. A carga aborta se o banco atingir 400 MB ou se a versão já tiver outro hash.
3. Habilite o login do papel `liftquota_reader` com uma senha exclusiva por um canal administrativo seguro, como `\password liftquota_reader` em uma sessão `psql`, seguido de `ALTER ROLE liftquota_reader LOGIN;`. O papel recebe somente leitura no esquema privado. Use o pooler de sessão para a conexão do app. [Conexões do Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres)
4. Configure `LIFTQUOTA_DATABASE_URL` nos segredos do Streamlit. Use o host e a porta do pooler do projeto, o usuário `liftquota_reader.<referência-do-projeto>` e a senha codificada para URL. A conexão usa `verify-full` com a [CA pública do Supabase incluída no pacote](../supabase/certs/prod-ca-2021.crt). Em caso de rotação da CA, baixe o certificado atualizado no painel do projeto, substitua o arquivo e valide a prévia. Para desenvolvimento, configure a chave em `.streamlit/secrets.toml`, que deve ficar fora do Git. [TLS no Supabase](https://supabase.com/docs/guides/platform/ssl-enforcement) · [Segredos do Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
5. Abra o app e confirme a fonte `Supabase`. Execute o [roteiro online](roteiro-teste-online.md) nas três cotas.

## Disponibilidade e armazenamento

Verifique a página e a fonte em cada pós-implantação. Consulte também o medidor do projeto no Supabase. Revise o crescimento ao atingir **350 MB**. Aos **400 MB**, a carga fica bloqueada e a leitura continua. Para medir a tabela e o banco, execute como operador:

```sql
SELECT pg_total_relation_size('liftquota.benchmark_aggregates') AS aggregate_bytes,
       pg_database_size(current_database()) AS database_bytes;
```

Cenários salvos exigem desenho próprio de escrita, isolamento por usuário, retenção e projeção de armazenamento de 90 dias.

## Recuperação e restauração

- Em uma prévia, use um segredo que aponte para um endpoint indisponível. Confira o aviso, a origem Parquet, os mesmos valores nas três cotas e a operação do simulador. Restaure a configuração e confira novamente a origem Supabase após a expiração do cache ou reinício.
- Para recuperar os agregados, use a versão do Parquet e do manifesto correspondentes e reaplique a carga. Ensaiar em uma instância isolada permite verificar os dados e o papel de leitura antes de atuar no projeto hospedado.
- Para reverter o app após uma publicação, reverta o PR de promoção na `main`, acompanhe o redeploy e valide o benchmark com o pacote **0.1.0**. A restauração desse app usa os agregados da versão empacotada. [Release recuperável](https://github.com/renahangil/liftquota/releases/tag/0.1.0)
