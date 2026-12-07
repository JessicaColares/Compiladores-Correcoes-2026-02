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