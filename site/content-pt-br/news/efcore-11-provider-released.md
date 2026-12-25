---
title: "O provedor do Entity Framework Core 11 para Firebird está pronto"
date: 2026-11-24
summary: "O FirebirdSql.EntityFrameworkCore.Firebird 14.0 suporta o Entity Framework Core 11."
---
A equipe do Firebird .NET lançou a versão **14.0** do pacote **FirebirdSql.EntityFrameworkCore.Firebird**.
Este é o provedor do Firebird para **Entity Framework Core 11**.
Observação: 14.0 é a versão do pacote do provedor, e o EF Core 11 é a versão do framework que ele suporta.

O provedor permite que aplicações .NET trabalhem com bancos de dados Firebird via EF Core: consultas LINQ, migrations e construção de modelos.

Baixe do [NuGet](https://www.nuget.org/packages/FirebirdSql.EntityFrameworkCore.Firebird).
O código-fonte está no [GitHub](https://github.com/FirebirdSQL/NETProvider).

## Novidades

- **Suporte ao Entity Framework Core 11** ([#1280](https://github.com/FirebirdSQL/NETProvider/issues/1280)).
- **Mapeamento de stored procedures:** agora você pode usar `InsertUsingStoredProcedure`, `UpdateUsingStoredProcedure` e `DeleteUsingStoredProcedure` no model builder ([#1158](https://github.com/FirebirdSQL/NETProvider/issues/1158), [PR #1185](https://github.com/FirebirdSQL/NETProvider/pull/1185)).
- **Correção:** funções (de tabela) queryable correlacionadas agora funcionam. A função passa a ser embrulhada em uma tabela derivada após `LATERAL` ([#1277](https://github.com/FirebirdSQL/NETProvider/issues/1277)).
- **Correção:** índices de expressão agora são excluídos no nível do banco de dados quando o provedor lê os índices durante o scaffolding ([#1188](https://github.com/FirebirdSQL/NETProvider/issues/1188), [PR #1262](https://github.com/FirebirdSQL/NETProvider/pull/1262)).
