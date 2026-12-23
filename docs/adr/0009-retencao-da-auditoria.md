# ADR 0009: Retenção da auditoria

- **Situação:** Aceito em 22/12/2026 (PR #34)
- **Data:** 22/12/2026
- **Decisor:** operador responsável pelo projeto

## Contexto

A auditoria (seção 16.3, ADR 0005) grava, para cada ação no hotspot e no acesso, o usuário e o endereço IP de origem. A tabela é só de inserção: gatilhos da migração 0001 recusam alterar ou apagar. Com isso, os dados pessoais (usuário e IP) ficavam guardados para sempre. A LGPD pede que dados pessoais sejam mantidos só enquanto forem necessários para a finalidade (art. 6º, necessidade, e art. 15, término do tratamento). As sessões de login vencidas, que também guardam o IP, só eram apagadas quando alguém tentava usá-las.

A lei não fixa um prazo para esse tipo de registro numa estação de radioamador. O prazo abaixo é uma escolha do projeto, configurável. Não confirmamos se outras normas, como o Marco Civil da Internet, se aplicam a uma estação pessoal: quem tiver obrigação própria de guarda ajusta o prazo.

Pendência S5 de `docs/PENDENCIAS.md`.

## Decisão

1. **Prazo configurável** em `HAMSTATION_AUDITORIA_DIAS`, padrão **365 dias**. `0` guarda para sempre. Valores de 1 a 29 são recusados na partida, para que um erro de digitação não apague a auditoria.
2. **Limpeza ao iniciar e uma vez por dia**, numa tarefa do servidor. Apaga só as linhas mais antigas que o prazo. Quando apaga algo, a própria limpeza vira uma linha da auditoria, com a quantidade e o prazo, sem usuário nem IP.
3. **Fora da limpeza, a tabela continua só de inserção.** A limpeza retira o gatilho que impede apagar, apaga e recria o gatilho, tudo numa transação explícita (`BEGIN IMMEDIATE`) na conexão do SQLite. Se algo falhar no meio, o banco volta ao estado anterior, gatilho incluído. O teste confere que o gatilho recriado é igual ao da migração e que uma falha no meio não deixa a tabela sem proteção.
4. **Sessões de login vencidas** são apagadas na mesma rotina, sempre (com ou sem prazo da auditoria).
5. **Logs em arquivo** (`logs/hamstation.log`) já têm limite por tamanho e número de arquivos (rotação), então não crescem sem limite. Eles também registram usuário e IP das ações auditadas: o prazo de guarda deles é o da rotação.

## Consequências

- Uma instalação nova guarda a auditoria por um ano. Quem atualiza passa a ter as linhas com mais de um ano apagadas na primeira partida.
- O driver SQLite do Python executa DDL fora de transação se nenhuma estiver aberta. A limpeza usa a conexão direta, com transação explícita, para não depender desse comportamento. O teste de falha no meio pegou esse problema durante o desenvolvimento.
- Mostrar o prazo na tela da Auditoria fica para depois.

## Alternativas consideradas

- **Anonimizar em vez de apagar** (tirar usuário e IP das linhas antigas): recusada por ora. Exigiria permitir UPDATE na tabela, e uma linha sem usuário nem origem perde quase todo o valor.
- **Gatilho com condição de data** (permitir apagar só o que é antigo): recusada. O prazo é configurável, e um gatilho com prazo fixo exigiria uma migração a cada mudança.
- **Guardar para sempre:** recusada como padrão. Continua possível com `HAMSTATION_AUDITORIA_DIAS=0`.
