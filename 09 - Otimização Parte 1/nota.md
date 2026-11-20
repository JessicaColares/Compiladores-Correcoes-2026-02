# Trabalho 09 - Otimização (parte 1)

### Teste 1

Entrada:

```
t1 = a * 1
t2 = b + 0
t3 = c - 0
t4 = d * 0
t5 = e / 1
t6 = 0 + f
return t5
```

Gabarito:

```
t1 = a
t2 = b
t3 = c
t4 = 0
t5 = e
t6 = f
return t5
```

ponto:


### Teste 2

Entrada:

```
a = 5
b = a
c = b
d = c
return d
```

Gabarito:

```
a = 5
b = 5
c = 5
d = 5
return d
```

ponto:


### Teste 3

Entrada:

```
a = 5
b = a
c = b
d = c + 1
return d
```

Gabarito:

```
a = 5
b = 5
c = 5
d = 5 + 1
return d
```

ponto:


### Teste 4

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


### Teste 5

Entrada:

```
a = 10
b = a * 1
c = b + 0
d = c * 1
return d
```

Gabarito:

```
a = 10
b = 10
c = 10
d = 10
return d
```

ponto:


### Teste 6

Entrada:

```
x = a
t1 = x + b
t2 = x + b
t3 = t1 * t2
return t3
```

Gabarito:

```
x = a
t1 = x + b
t2 = t1
t3 = t1 * t2
return t3
```

ponto:

### Teste 7

Entrada:

```
i = a
L1:
t1 = i + 0
t2 = t1 * 1
i = t2
t3 = i < 10
if t3 goto L1
return i
```

Gabarito:

```
i = a
L1:
t1 = i
t2 = t1
i = t2
t3 = i < 10
if t3 goto L1
return i
```

ponto:

### Teste 8

Entrada:

```
t1 = 2 + 3
t2 = 2 + 3
t3 = t1 * t2
return t3
```

Gabarito:

```
t1 = 2 + 3
t2 = t1
t3 = t1 * t2
return t3
```

ponto:

### Teste 9

Entrada:

```
a = 5
b = 3
c = a * b
return c
```

Gabarito:

```
a = 5
b = 3
c = 5 * 3
return c
```

ponto:

### Teste 10

Entrada:

```
func soma, 2:
t1 = a + 0
t2 = b * 1
t3 = t1 + t2
return t3
endfuncx = 5
y = 10
return x
```

Gabarito:

```
func soma, 2:
t1 = a
t2 = b
t3 = t1 + t2
return t3
endfuncx = 5
y = 10
return x
```

ponto:


### Observação:

## Nota Final:
