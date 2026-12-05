# Arquivo morto reversível para filas de agentes

## Problema
Agentes de IA geram tarefas mais rápido do que alguém fecha. A fila incha, o que é velho esconde o que é de hoje, e limpar à mão dá medo: apagar errado é perder trabalho.

## Ideia
Não apagar: **mover para um arquivo morto de um jeito que sempre volta**. Cinco passos:

1. **Seco**: mostra o que sairia da fila e não grava nada.
2. **Backup com hash**: copia a fila e guarda o SHA-256 da cópia num manifesto.
3. **Aplicar**: itens mais velhos que N dias vão para o arquivo; o resto fica.
4. **Conferir a soma**: fila + movidos tem de bater com o original em quantidade e em conteúdo. Se não bate, desfaz sozinho.
5. **Desfazer ou fechar**: desfazer restaura a fila a partir do backup, mas só se o hash do backup ainda for o do manifesto; fechar confere de novo e só então apaga backup e manifesto.

Item sem data válida fica na fila: na dúvida, não mexe.

## Como usar
```
python arquivo_morto.py seco     --fila fila.json --dias 7
python arquivo_morto.py aplicar  --fila fila.json --dias 7
python arquivo_morto.py conferir --manifesto fila.json.manifesto.json
python arquivo_morto.py desfazer --manifesto fila.json.manifesto.json
python arquivo_morto.py fechar   --manifesto fila.json.manifesto.json
python -m unittest -v
```
Formato da fila: `{"itens": [{"id": "t-001", "criado": "2026-11-01", ...}]}`. Só biblioteca padrão do Python 3.10+.

## Limites
- Um arquivo JSON local; não trata dois processos escrevendo ao mesmo tempo (use um lock se houver).
- Um aplicar por vez: com manifesto aberto, ele recusa até você fechar ou desfazer.
- O critério é só a idade. Prioridade, dono ou status ficam por sua conta.
- Exemplo didático com dados fictícios, não uma ferramenta de produção.
