# Trabalho 10 - Otimização (parte 2)

### Teste 1

Entrada:

```
a = 5
b = a
c = b
print a
print b
print c
```

Gabarito:

```
a = 5
b = 5
c = 5
print a
print b
print c
```

ponto:

### Teste 2

Entrada:

```
t1 = a + b
t2 = a + b
t3 = t1 * t2
return t3
```

Gabarito:

```
t1 = a + b
t2 = t1
t3 = t1 * t2
return t3
```

ponto:

### Teste 3

Entrada:

```
t1 = 3 * 4
t2 = 10 + 5
print t1
print t2
```

Gabarito:

```
t1 = 12
t2 = 15
print t1
print t2
```

ponto:

### Teste 4

Entrada:

```
t1 = 7 - 2
t2 = t1 * 3
t3 = 20 / 4
print t2
print t3
```

Gabarito:

```
t2 = 15
t3 = 5
print t2
print t3
```

ponto:

### Teste 5

Entrada:

```
a = 10
b = a * 1
c = b + 0
print a
print b
print c
```

Gabarito:

```
a = 10
b = 10
c = 10
print a
print b
print c
```

ponto:

### Teste 6

Entrada:

```
a = 5
b = 10
t1 = a + b
c = 20
print a
```

Gabarito:

```
a = 5
print a
```

ponto:

### Teste 7

Entrada:

```
a = 1
L1:
b = 2
L2:
c = 3
print a
```

Gabarito:

```
a = 1
print a
```

ponto:

### Teste 8

Entrada:

```
a = 1
d = 7
goto L2
L1:
b = 2
print d
L2:
c = 3
print a
```

Gabarito:

```
a = 1
d = 7
goto L2
print d
L2:
print a
```

ponto:

### Teste 9

Entrada:

```
t1 = a + b
t2 = a + b
t3 = t1 * t2
d = 999
print t3
```

Gabarito:

```
t1 = a + b
t2 = t1
t3 = t1 * t2
print t3
```

ponto:

### Teste 10

Entrada:

```
t1 = a + b
t2 = a + b
t3 = 2 * 3
c = t2 + t3
d = 999
print c
```

Gabarito:

```
t1 = a + b
t2 = t1
c = t2 + 6
print c
```

ponto:

### Teste 11 (extra)

Entrada:

```
t1 = a + b
t2 = a + b
a = t1 * t2
t3 = a + b
print t1
print t2
print t3
```

Gabarito:

```
t1 = a + b
t2 = t1
a = t1 * t2
t3 = a + b
print t1
print t2
print t3
```

ponto:

### Observação:

- O gabarito de cada teste está em `Gabaritos/testNN.expected` (versão conservadora, mostrada acima).
- A sequência dos 5 otimizadores é livre, desde que repetida até o ponto fixo.
- A "eliminação de código morto" deve remover instruções cujo resultado não é usado E rótulos que não são alvo de goto.
- Também são aceitas otimizações adicionais, em qualquer combinação: propagar constantes dentro de `print`/`return`, propagação de cópias (`t2 = t1`), remoção de código inalcançável após `goto`/`return` e remoção de saltos inúteis (`goto L` logo antes de `L:`). O corretor compara a saída com o gabarito conservador e com os alternativos (`testNN.altK.expected`) e vale a melhor nota.
- A comparação é exata (ordem das linhas e espaços normalizados): linhas faltando ou sobrando reduzem a nota. Textos de depuração impressos antes do código otimizado, em linhas iniciadas por `===` ou `---`, são ignorados.
- O teste 11 é extra; se não for aplicado, fica sem pontuação.
- **Critério de avaliação:** 1.0 se ≥90% das linhas corretas, 0.8 se ≥70%, 0.5 se ≥50%, 0.3 se parcial, 0.0 se nenhuma.

## Nota Final:
