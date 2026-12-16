---
title: "Atualizações de drivers: PHP Firebird 6.1.1 e o cliente nativo no node-firebird"
date: 2026-12-16
summary: "O PHP Firebird 6.1.1 suporta os tipos de dados do Firebird 4 e 5. O node-firebird para Node.js agora pode usar a biblioteca cliente do Firebird (fbclient)."
draft: true
---
Dois drivers do Firebird para aplicações web têm novas versões: a extensão para PHP e o driver para Node.js.

## PHP Firebird 6.1.1

O [PHP Firebird 6.1.1](https://github.com/FirebirdSQL/php-firebird/releases/tag/v6.1.1) é a primeira versão estável
da série 6.1, depois de uma série de release candidates. É a extensão `interbase` para PHP (as funções `ibase_*`).

As DLLs para Windows estão disponíveis para **PHP 7.4, 8.0, 8.1, 8.2, 8.3, 8.4, 8.5 e 8.6**.
Para cada versão do PHP há quatro builds: x64 e x86, thread-safe (TS) e non-thread-safe (NTS).
No Linux, compile a extensão a partir do código-fonte (veja o [README](https://github.com/FirebirdSQL/php-firebird#readme)).

### Novidades

- Suporte aos tipos de dados do Firebird 4 e 5: `INT128`, `DECFLOAT`, `TIME WITH TIME ZONE` e `TIMESTAMP WITH TIME ZONE`
  ([#64](https://github.com/FirebirdSQL/php-firebird/issues/64), [#78](https://github.com/FirebirdSQL/php-firebird/issues/78)).
- Suporte a nomes longos de metadados (Firebird 4.0 e posteriores, até 63 caracteres)
  ([#79](https://github.com/FirebirdSQL/php-firebird/issues/79)).
- Frações de segundo nos valores `TIME` e `TIMESTAMP`.
- Você pode vincular objetos `DateTime` e `DateTimeImmutable` a parâmetros de data e hora.
  Com a flag `IBASE_PHPDATE`, o driver retorna os valores de data e hora como objetos `DateTime`.
- Novas funções:
  - `ibase_get_client_version()`, `ibase_get_client_major_version()` e `ibase_get_client_minor_version()`
    informam a versão da biblioteca cliente do Firebird;
  - `ibase_query_affected_rows()` obtém do servidor o número de linhas afetadas,
    por exemplo, para `UPDATE ... RETURNING` no Firebird 5 ([#116](https://github.com/FirebirdSQL/php-firebird/issues/116)).
- Tempo limite de bloqueio (lock timeout) para transações: a opção `IBASE_LOCK_TIMEOUT` ([#52](https://github.com/FirebirdSQL/php-firebird/issues/52))
  e as configurações INI `ibase.default_lock_timeout` e `ibase.default_trans_params`.
- A configuração INI `ibase.reuse_connections` (padrão: `1`). Defina-a como `0` para obter uma nova conexão
  a cada chamada de `ibase_connect()` ([#97](https://github.com/FirebirdSQL/php-firebird/issues/97)).
- Menos alocações de memória em cada consulta ([#93](https://github.com/FirebirdSQL/php-firebird/issues/93)).
- Muitas correções de vazamentos de memória e de falhas (segmentation faults). Por exemplo, uma string com mais de 32765 bytes
  para um parâmetro que não é BLOB, ou `NULL` para uma coluna `NOT NULL`, agora gera um erro em vez de derrubar o processo.

### Mudanças incompatíveis

**Teste a sua aplicação antes de atualizar o driver.**

- Os formatos de data e hora agora usam as regras de formato da função `date()` do PHP, e não as de `strftime()`.
  Os novos padrões são `ibase.dateformat = "Y-m-d"`, `ibase.timeformat = "H:i:s"` e
  `ibase.timestampformat = "Y-m-d H:i:s"` ([#98](https://github.com/FirebirdSQL/php-firebird/issues/98)).
- `ibase_close()` fecha a conexão imediatamente ([#22](https://github.com/FirebirdSQL/php-firebird/issues/22)).
- Não existe mais um recurso de resultado separado. `ibase_query()` e `ibase_execute()` retornam o statement,
  `ibase_free_result()` fecha o cursor dele, e `ibase_free_query()` libera o statement
  ([#80](https://github.com/FirebirdSQL/php-firebird/issues/80), [#93](https://github.com/FirebirdSQL/php-firebird/issues/93)).
- O suporte ao tipo de dados `ARRAY` foi removido ([#105](https://github.com/FirebirdSQL/php-firebird/issues/105)).
- Os nomes dos tipos de recurso mudaram ([#92](https://github.com/FirebirdSQL/php-firebird/issues/92)).

A biblioteca cliente do Firebird (`fbclient.dll` no Windows) deve estar no `PATH`.
Para usar os tipos de dados do Firebird 4 e 5, use a biblioteca cliente do Firebird 4 ou 5.

Veja as [notas de versão](https://github.com/FirebirdSQL/php-firebird/releases/tag/v6.1.1) para a lista completa de mudanças
e a página do [driver PHP](/pt-br/php-driver/).

## node-firebird: cliente nativo opcional

O [node-firebird](https://github.com/hgourvest/node-firebird) é um driver do Firebird para Node.js em JavaScript puro.
Por padrão, ele usa a sua própria implementação do protocolo de rede (wire protocol) do Firebird e não precisa da biblioteca cliente do Firebird.

A versão [2.21.0](https://github.com/hgourvest/node-firebird/releases/tag/v2.21.0) adiciona um **backend nativo opcional**.
Com a opção `native: true`, o node-firebird usa o pacote
[node-firebird-driver-native](https://www.npmjs.com/package/node-firebird-driver-native).
Esse pacote chama a biblioteca cliente do Firebird (`fbclient`) via N-API.
A API do node-firebird não muda: callbacks e Promises, `queryAsync`, `withTransaction`, `db.sql`,
os pools e o cache de statements funcionam como antes.

Para usar o backend nativo, instale o pacote e a biblioteca cliente do Firebird
(`libfbclient.so`, `fbclient.dll` ou `libfbclient.dylib`):

```bash
npm install node-firebird node-firebird-driver-native
```

```js
const Firebird = require('node-firebird');

if (Firebird.hasNativeDriver()) {
    const db = await Firebird.attachAsync({
        host: '127.0.0.1',
        port: 3050,
        database: '/path/to/database.fdb',
        user: 'SYSDBA',
        password: 'masterkey',
        native: true,    // use fbclient through node-firebird-driver-native
        embedded: false, // true: open a local database file without a server
    });

    const rows = await db.sql`SELECT * FROM USERS WHERE ACTIVE = ${1}`;
    await db.detachAsync();
}
```

Você também pode usar o namespace `Firebird.native` (`Firebird.native.attachAsync()`, `Firebird.native.pool()`)
ou acrescentar `?native=true` a uma URI de conexão `firebird://`.

O backend nativo é diferente do backend padrão:

- Ele lê as colunas `SMALLINT`, `INTEGER`, `BIGINT` e `NUMERIC` como `DOUBLE PRECISION`.
  Valores maiores que 2^53 perdem precisão.
- Os erros contêm a mensagem do servidor, mas não o `gdscode`.
- A opção `dateStrings` não é suportada.
- Os BLOBs binários são retornados como objetos `Buffer`.

Outras mudanças na versão 2.21.0:

- Eventos de diagnóstico via `node:diagnostics_channel`: `firebird:query:start`, `firebird:query:end`,
  `firebird:query:error`, `firebird:pool:checkout` e `firebird:transaction`.
  Se não houver nenhum assinante, os eventos não alocam memória.
- `npm run bench:compare` compara a velocidade do node-firebird (wire e nativo),
  do node-firebird-driver-native e do node-firebird-driver-wire.

A versão atual do node-firebird é a 2.28.0. Desde a versão 2.23.0 há um segundo backend opcional:
com `wasm: true`, o motor do Firebird compilado para WebAssembly ([firebird-wasm](https://www.npmjs.com/package/firebird-wasm))
é executado no processo do Node.js, sem servidor.

Veja a seção [Optional backends](https://github.com/hgourvest/node-firebird#optional-backends) do README
e a [lista de lançamentos](https://github.com/hgourvest/node-firebird/releases).
