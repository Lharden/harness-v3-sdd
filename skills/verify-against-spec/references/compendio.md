# verify-against-spec — propor verbetes ao compêndio

> Abra no passo final, depois do `VERIFY_STATUS`, e só quando o vault AI-Brain
> existir. A condição, o comando de checagem e as duas invariantes (nada entra
> sozinho; o passo nunca altera o `VERIFY_STATUS`) estão no `SKILL.md`.

O que propor, e o que não propor:

- **Proponha** o que tem nome próprio e limite conhecido — técnica que você escolheu,
  métrica que mediu, padrão que aplicou. Especialmente **conceito multi-palavra**
  ("chunking semântico", "degradação graciosa", "banda de confiança"): a varredura de
  token do `compendium.py candidates` não os pega, ela acha sigla. É exatamente por isso
  que existem duas redes, e esta é a que cobre o buraco da outra.
- **Não proponha** nome de arquivo, identificador, produto ou sigla de infraestrutura.
  São vocabulário de ferramenta, e a fila de triagem já vive cheia deles.

Apresente cada proposta com os três campos que ninguém consegue reconstruir depois:
**intuição**, **onde apareceu no código desta tarefa** (`arquivo:símbolo` real, que o
`check` verifica) e **quando não usar**. Se você não consegue escrever o terceiro, o
conceito ainda não está entendido o bastante para virar verbete — diga isso em vez de
preencher.
