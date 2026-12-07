# Trabalho 11 - Geração de Código Assembly do EduMIPS64


Este trabalho é a geração de código Assembly do EduMIPS  a partir do código intermediário (codificação de três endereços).

**O que deve ser feito:**

implementar a transformação do código intermediário da **linguagem miniC** para o assembly do EduMIPS.

***Integrar*** a transformação com os analisadores léxico, sintático, semântico e gerador do código intermediário. Ou seja, a entrada será o código do MiniC e deve gerar como saída o código Assembly do EduMIPS. Obviamente que só deve gerar os códigos intermediário e assembly se o código de entrada do MiniC não possuir nenhum erro léxico, sintático ou semântico. Se for o caso, gere um "script" que integre todas as chamadas de todos os programas.

**Exemplo de estudo de caso em C simplificado que antes precisa ser transformado em Código de Três Endereços.**

```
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
int main(void) {
  process_data(10, 20, 30, 5, 8);
  printf("%d\n", global_counter);
}
```

Para este caso específico, o código de três endereços equivalente (de acordo com os slides) é:

```
global_counter = 0
func main, 0:
    param 10
    param 20
    param 30
    param 5
    param 8
    call process_data, 5
    print global_counter
    return
end func


func process_data, 5:
    t1 = p0 + p1
    t2 = t1 + p2
    t3 = t2 + p3
    t4 = t3 + p4
    local_sum = t4
    t5 = local_sum >= 100
    if t5 goto L1
    goto L2
L1:
    t6 = global_counter + 1
    global_counter = t6
    goto L3
L2:
    t7 = global_counter - 1
    global_counter = t7
L3:
L4:
    t8 = global_counter < 5
    if t8 goto L5
    goto L6
L5:
    t9 = global_counter + 2
    global_counter = t9
    goto L4
L6:
    return
end func 
```

**OBSERVAÇÕES:**

(1) Considere que a gramática do MiniC inclui somente o tipo "int" e o tipo "char";

(2) Inclua na gramática do miniC a chamada da função "printf("%d\\n", arg);", onde arg pode ser IDENTIFIER, INT ou CHAR;

(3) Vamos considerar chamadas de função simples ou aninhadas, recursivas ou não, com a possibilidade de ter mais de quatro parâmetros;

(4) Você pode ajustar qualquer parte do compilador que se fizer necessário;

(5) Só será aceito o Assembly do MIPS que execute no simulador **EduMIPS64**, que é ligeiramente diferente de outros simuladores MIPS;

(6) Este trabalho é individual. Para não haver engano, inclua o seu nome como comentário em todos os arquivos; e

(7) Compacte todos os arquivos usando o ZIP. Coloque o seu nome como nome do arquivo ZIP.
