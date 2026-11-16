func soma, 2:
t1 = a + b
return t1
endfunc

func multiplicacao, 2:
t1 = a * b
return t1
endfunc

func resultado, 2:
t1 = a - b
return t1
endfunc

a = 1 
b = 2 
c = 10 
d = 5 
param a 
param b 
t1 = call soma, 2 
x = t1 
param c 
param d 
t2 = call multiplicacao, 2 
y = t2 
param x 
param y 
t3 = call resultado, 2 
z = t3 
t4 = "Resultado: %d" 
print t4 
print z