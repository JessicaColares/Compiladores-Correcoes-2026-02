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
