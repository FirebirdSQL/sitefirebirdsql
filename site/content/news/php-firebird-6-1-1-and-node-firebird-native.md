---
title: "Driver updates: PHP Firebird 6.1.1 and the native client in node-firebird"
date: 2026-12-16
summary: "PHP Firebird 6.1.1 supports the Firebird 4 and 5 data types. node-firebird for Node.js can now use the Firebird client library (fbclient)."
draft: true
---
Two Firebird drivers for web applications have new versions: the PHP extension and the Node.js driver.

## PHP Firebird 6.1.1

[PHP Firebird 6.1.1](https://github.com/FirebirdSQL/php-firebird/releases/tag/v6.1.1) is the first stable release
of the 6.1 series, after a series of release candidates. It is the `interbase` extension for PHP (the `ibase_*` functions).

Windows DLLs are available for **PHP 7.4, 8.0, 8.1, 8.2, 8.3, 8.4, 8.5 and 8.6**.
For each PHP version there are four builds: x64 and x86, thread-safe (TS) and non-thread-safe (NTS).
On Linux, build the extension from the source code (see the [README](https://github.com/FirebirdSQL/php-firebird#readme)).

### What is new

- Support for the Firebird 4 and 5 data types: `INT128`, `DECFLOAT`, `TIME WITH TIME ZONE` and `TIMESTAMP WITH TIME ZONE`
  ([#64](https://github.com/FirebirdSQL/php-firebird/issues/64), [#78](https://github.com/FirebirdSQL/php-firebird/issues/78)).
- Support for long metadata names (Firebird 4.0 and later, up to 63 characters)
  ([#79](https://github.com/FirebirdSQL/php-firebird/issues/79)).
- Fractional seconds in `TIME` and `TIMESTAMP` values.
- You can bind `DateTime` and `DateTimeImmutable` objects to date and time parameters.
  With the `IBASE_PHPDATE` flag, the driver returns date and time values as `DateTime` objects.
- New functions:
  - `ibase_get_client_version()`, `ibase_get_client_major_version()` and `ibase_get_client_minor_version()`
    give the version of the Firebird client library;
  - `ibase_query_affected_rows()` gets the number of affected rows from the server,
    for example for `UPDATE ... RETURNING` on Firebird 5 ([#116](https://github.com/FirebirdSQL/php-firebird/issues/116)).
- Lock timeout for transactions: the `IBASE_LOCK_TIMEOUT` option ([#52](https://github.com/FirebirdSQL/php-firebird/issues/52))
  and the INI settings `ibase.default_lock_timeout` and `ibase.default_trans_params`.
- The INI setting `ibase.reuse_connections` (default `1`). Set it to `0` to get a new connection
  for each `ibase_connect()` call ([#97](https://github.com/FirebirdSQL/php-firebird/issues/97)).
- Fewer memory allocations for each query ([#93](https://github.com/FirebirdSQL/php-firebird/issues/93)).
- Many fixes for memory leaks and crashes (segmentation faults). For example, a string longer than 32765 bytes
  for a non-BLOB parameter, or `NULL` for a `NOT NULL` column, now gives an error and not a crash.

### Breaking changes

**Test your application before you update the driver.**

- Date and time formats now use the format rules of the PHP `date()` function, not `strftime()`.
  The new defaults are `ibase.dateformat = "Y-m-d"`, `ibase.timeformat = "H:i:s"` and
  `ibase.timestampformat = "Y-m-d H:i:s"` ([#98](https://github.com/FirebirdSQL/php-firebird/issues/98)).
- `ibase_close()` closes the connection immediately ([#22](https://github.com/FirebirdSQL/php-firebird/issues/22)).
- There is no separate result resource now. `ibase_query()` and `ibase_execute()` return the statement,
  `ibase_free_result()` closes its cursor, and `ibase_free_query()` releases the statement
  ([#80](https://github.com/FirebirdSQL/php-firebird/issues/80), [#93](https://github.com/FirebirdSQL/php-firebird/issues/93)).
- Support for the `ARRAY` data type is removed ([#105](https://github.com/FirebirdSQL/php-firebird/issues/105)).
- The names of the resource types changed ([#92](https://github.com/FirebirdSQL/php-firebird/issues/92)).

The Firebird client library (`fbclient.dll` on Windows) must be in the `PATH`.
To use the Firebird 4 and 5 data types, use the client library of Firebird 4 or 5.

See the [release notes](https://github.com/FirebirdSQL/php-firebird/releases/tag/v6.1.1) for the full list of changes,
and the [PHP Driver](/en/php-driver/) page.

## node-firebird: optional native client

[node-firebird](https://github.com/hgourvest/node-firebird) is a Firebird driver for Node.js in pure JavaScript.
By default, it uses its own implementation of the Firebird wire protocol and does not need the Firebird client library.

Version [2.21.0](https://github.com/hgourvest/node-firebird/releases/tag/v2.21.0) adds an **optional native backend**.
With the option `native: true`, node-firebird uses the
[node-firebird-driver-native](https://www.npmjs.com/package/node-firebird-driver-native) package.
This package calls the Firebird client library (`fbclient`) through N-API.
The node-firebird API does not change: callbacks and Promises, `queryAsync`, `withTransaction`, `db.sql`,
pools and the statement cache work as before.

To use the native backend, install the package and the Firebird client library
(`libfbclient.so`, `fbclient.dll` or `libfbclient.dylib`):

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

You can also use the `Firebird.native` namespace (`Firebird.native.attachAsync()`, `Firebird.native.pool()`),
or add `?native=true` to a `firebird://` connection URI.

The native backend is different from the default backend:

- It reads `SMALLINT`, `INTEGER`, `BIGINT` and `NUMERIC` columns as `DOUBLE PRECISION`.
  Values larger than 2^53 lose precision.
- Errors contain the server message, but no `gdscode`.
- The `dateStrings` option is not supported.
- Binary BLOBs come as `Buffer` objects.

Other changes in version 2.21.0:

- Diagnostics events through `node:diagnostics_channel`: `firebird:query:start`, `firebird:query:end`,
  `firebird:query:error`, `firebird:pool:checkout` and `firebird:transaction`.
  If there is no subscriber, the events do not allocate memory.
- `npm run bench:compare` compares the speed of node-firebird (wire and native),
  node-firebird-driver-native and node-firebird-driver-wire.

The current version of node-firebird is 2.28.0. Since version 2.23.0 there is a second optional backend:
with `wasm: true`, the Firebird engine compiled to WebAssembly ([firebird-wasm](https://www.npmjs.com/package/firebird-wasm))
runs in the Node.js process, without a server.

See the [Optional backends](https://github.com/hgourvest/node-firebird#optional-backends) section of the README
and the [list of releases](https://github.com/hgourvest/node-firebird/releases).
