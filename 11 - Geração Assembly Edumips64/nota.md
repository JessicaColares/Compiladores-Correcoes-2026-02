# Trabalho 11 - Geração de Código Assembly do EduMIPS64

### Teste 1 — Básico: printf com INT, IDENTIFIER e CHAR

Entrada (test1.c):

```c
int main() {
    int x;
    char c;
    x = 7;
    c = 'A';
    printf("%d\n", x);
    printf("%d\n", 100);
    printf("%d\n", c);
    printf("%d\n", 'z');
    return 0;
}
```

Saída esperada ao executar o Assembly no EduMIPS64:

```
7
100
65
122
```

Geração (0.7):

ponto geração:

Execução no EduMIPS64 (informativo, não pontua):

ponto execução:

### Teste 2 — Expressões aritméticas: + - * / % e parênteses

Entrada (test2.c):

```c
int main() {
    int a, b, r;
    a = 17;
    b = 5;
    r = a + b * 2;
    printf("%d\n", r);
    r = (a - b) * 3;
    printf("%d\n", r);
    r = a / b;
    printf("%d\n", r);
    r = a % b;
    printf("%d\n", r);
    return 0;
}
```

Saída esperada ao executar o Assembly no EduMIPS64:

```
27
36
3
2
```

Geração (0.7):

ponto geração:

Execução no EduMIPS64 (informativo, não pontua):

ponto execução:

### Teste 3 — Controle de fluxo: while, if/else e %

Entrada (test3.c):

```c
int main() {
    int i, pares, impares;
    i = 1;
    pares = 0;
    impares = 0;
    while (i <= 10) {
        if (i % 2 == 0) {
            pares = pares + i;
        } else {
            impares = impares + i;
        }
        i = i + 1;
    }
    printf("%d\n", pares);
    printf("%d\n", impares);
    return 0;
}
```

Saída esperada ao executar o Assembly no EduMIPS64:

```
30
25
```

Geração (0.7):

ponto geração:

Execução no EduMIPS64 (1.0):

ponto execução:

### Teste 4 — Chamada simples com parâmetros int e char

Entrada (test4.c):

```c
int multiplica(int a, int b) {
    int resultado;
    resultado = a * b;
    return resultado;
}

int soma_int(int a, int b) {
    return a + b;
}

int main() {
    int r;
    r = multiplica(10, 5);
    printf("%d\n", r);
    r = soma_int(1, 97);
    printf("%d\n", r);
    return 0;
}
```

Saída esperada ao executar o Assembly no EduMIPS64:

```
50
98
```

Geração (0.7):

ponto geração:

Execução no EduMIPS64 (informativo, não pontua):

ponto execução:

### Teste 5 — Chamadas aninhadas e função com 5 parâmetros

Entrada (test5.c):

```c
int dobro(int x) {
    return x * 2;
}

int soma(int a, int b) {
    return a + b;
}

int soma5(int a, int b, int c, int d, int e) {
    return a + b + c + d + e;
}

int main() {
    int r;
    r = dobro(dobro(3));
    printf("%d\n", r);
    r = soma(dobro(2), dobro(5));
    printf("%d\n", r);
    r = soma5(1, 2, soma(1, 2), dobro(2), 5);
    printf("%d\n", r);
    return 0;
}
```

Saída esperada ao executar o Assembly no EduMIPS64:

```
12
14
15
```

Geração (0.7):

ponto geração:

Execução no EduMIPS64 (1.0):

ponto execução:

### Teste 6 — Recursão: fatorial e Fibonacci

Entrada (test6.c):

```c
int fatorial(int n) {
    int r;
    if (n <= 1) {
        return 1;
    }
    r = fatorial(n - 1);
    return n * r;
}

int fib(int n) {
    int a, b;
    if (n < 2) {
        return n;
    }
    a = fib(n - 1);
    b = fib(n - 2);
    return a + b;
}

int main() {
    int r;
    r = fatorial(5);
    printf("%d\n", r);
    r = fib(7);
    printf("%d\n", r);
    return 0;
}
```

Saída esperada ao executar o Assembly no EduMIPS64:

```
120
13
```

Geração (0.7):

ponto geração:

Execução no EduMIPS64 (1.0):

ponto execução:

### Teste 7 — Estudo de caso da atividade (global, 5 parâmetros, if, while)

Entrada (test7.c):

```c
int global_counter = 0;
void process_data(int a, int b, int c, int d, int e) {
  int local_sum = a + b + c + d + e;
  if (local_sum >= 100) {
    global_counter = global_counter + 1;
  } else {
    global_counter = global_counter - 1;
  }
  while (global_counter < 5) {
    global_counter = global_counter + 2;
  }
}

int main() {
  process_data(10, 20, 30, 5, 8);
  printf("%d\n", global_counter);
}
```

Saída esperada ao executar o Assembly no EduMIPS64:

```
5
```

Geração (0.7):

ponto geração:

Execução no EduMIPS64 (informativo, não pontua):

ponto execução:

### Teste 8 — Erro léxico (caractere inválido)

Entrada (test8.c):

```c
int main() {
    int a;
    a = 5 @ 3;
    printf("%d\n", a);
    return 0;
}
```

O compilador deve rejeitar o programa: nenhum código intermediário nem Assembly deve ser gerado.

Geração (0.7):

ponto geração:

### Teste 9 — Erro sintático (falta de ponto e vírgula)

Entrada (test9.c):

```c
int main() {
    int a;
    a = 5
    printf("%d\n", a);
    return 0;
}
```

O compilador deve rejeitar o programa: nenhum código intermediário nem Assembly deve ser gerado.

Geração (0.7):

ponto geração:

### Teste 10 — Erro semântico (variável não declarada)

Entrada (test10.c):

```c
int main() {
    int a;
    a = b + 1;
    printf("%d\n", a);
    return 0;
}
```

O compilador deve rejeitar o programa: nenhum código intermediário nem Assembly deve ser gerado.

Geração (0.7):

ponto geração:

### Observação:

- A nota é geração (7 pontos) + execução no EduMIPS64 (3 pontos).
- Geração: 0.7 por teste. Nos testes válidos, o compilador deve gerar Assembly (com SYSCALL 5 para o printf); nos testes com erro, deve rejeitar o programa e não gerar Assembly.
- Execução: o Assembly gerado para test3, test5, test6 é executado no EduMIPS64 e a saída é comparada com a esperada (1.0 por teste).
- Os demais testes válidos também são executados e aparecem aqui só como informação.
- Só vale Assembly que execute no EduMIPS64 (o simulador não tem pseudo-instruções como li, la e move).

## Nota Final:
